"""Compensação do movimento do drone - Tarefa 1 (fixa o sistema de coordenadas da cena).

A cena (ROI, gates, filas) foi desenhada sobre o frame de referência (`Scene.ref_frame`).
Como o drone deriva / roda / faz zoom, para cada frame t estima-se a homografia H_t que
leva pixels do frame t para pixels do frame de referência:

    p_ref ~ H_t @ p_t      (coordenadas homogéneas)

Assim, as deteções/tracks de qualquer frame podem ser convertidas para as coordenadas da
cena antes de testar cruzamentos de linhas e filas (Tarefas 4 e 5), sem reamostrar imagens.

Método: features ORB num frame reduzido (lado maior = `max_side`), correspondências por
força bruta (Hamming, cross-check) e homografia robusta por RANSAC. Os veículos em
movimento são outliers e o RANSAC rejeita-os. Se o alinhamento direto com a referência
falhar (p.ex. zoom grande), encadeia-se com o frame anterior: H_t = H_{t-1} @ H_{t->t-1}.
Estimativas que saltem demasiado em relação ao frame anterior são rejeitadas (consistência
temporal) e frames sem alinhamento possível (drone fora da rotunda, frames pretos) ficam
marcados como inválidos (valid = False) para serem ignorados nas Tarefas 4-5.
Depois faz-se uma 2.ª passagem (refine): deforma-se o frame com H_t, volta-se a alinhar com a
referência e compõe-se a pequena correção que sobra.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np


@dataclass
class Match:
    H: np.ndarray | None   # 3x3, frame -> alvo (em pixels do frame original), None se falhou
    inliers: int


class Stabilizer:
    def __init__(self, ref_bgr: np.ndarray, max_side: int = 960, n_features: int = 6000,
                 min_inliers: int = 40, ransac_px: float = 3.0):
        self.scale = min(1.0, max_side / max(ref_bgr.shape[:2]))
        self.S = np.diag([self.scale, self.scale, 1.0])
        self.S_inv = np.linalg.inv(self.S)
        self.orb = cv2.ORB_create(n_features)
        self.bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
        self.min_inliers, self.ransac_px = min_inliers, ransac_px
        self.small_side = self.scale * max(ref_bgr.shape[:2])
        self.ref = self._features(ref_bgr)

    def _gray(self, bgr):
        g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        if self.scale < 1:
            g = cv2.resize(g, None, fx=self.scale, fy=self.scale, interpolation=cv2.INTER_AREA)
        return g

    def _features(self, bgr=None, gray=None):
        return self.orb.detectAndCompute(self._gray(bgr) if gray is None else gray, None)

    def refine(self, gray_small, H) -> Match:
        """2.ª passagem: deforma o frame com H, volta a alinhar com a referência e corrige o resto.
        Devolve a homografia corrigida (ou None se o novo alinhamento falhar) e os inliers."""
        h, w = gray_small.shape[:2]
        warped = cv2.warpPerspective(gray_small, self.S @ H @ self.S_inv, (w, h))
        m = self.match(self._features(gray=warped), self.ref)
        if m.H is None:
            return Match(None, m.inliers)
        Hr = m.H @ H
        return Match(Hr / Hr[2, 2], m.inliers)

    def match(self, feats_src, feats_dst) -> Match:
        """Homografia src -> dst (pixels originais) a partir de features já calculadas."""
        (ks, ds), (kd, dd) = feats_src, feats_dst
        if ds is None or dd is None or len(ks) < 8 or len(kd) < 8:
            return Match(None, 0)
        m = self.bf.match(ds, dd)
        if len(m) < self.min_inliers:
            return Match(None, len(m))
        a = np.float32([ks[x.queryIdx].pt for x in m])
        b = np.float32([kd[x.trainIdx].pt for x in m])
        H, mask = cv2.findHomography(a, b, cv2.RANSAC, self.ransac_px)
        n_in = int(mask.sum()) if mask is not None else 0
        if H is None or n_in < self.min_inliers or not _plausible(H, self.small_side):
            return Match(None, n_in)
        return Match(self.S_inv @ H @ self.S, n_in)


def _plausible(H: np.ndarray, side: float, max_persp: float = 0.12) -> bool:
    """Rejeita homografias degeneradas: escala absurda, ou perspetiva forte. Um drone a filmar de cima
    quase não muda a perspetiva: |h31|,|h32| x lado da imagem = variação relativa de escala de um lado
    ao outro da imagem; nos frames bem alinhados fica abaixo de ~0,06, por isso aceita-se até 0,12."""
    if abs(H[2, 2]) < 1e-9:
        return False
    H = H / H[2, 2]
    det = np.linalg.det(H[:2, :2])
    return 0.25 < det < 4.0 and np.abs(H[2, :2]).max() * side < max_persp


def _jump(Ha: np.ndarray, Hb: np.ndarray, corners: np.ndarray) -> float:
    """Maior diferença (px, referencial da cena) entre aplicar Ha e Hb aos cantos do frame."""
    return float(np.linalg.norm(transform_points(corners, Ha) - transform_points(corners, Hb), axis=1).max())


def compute_homographies(video: str, ref_frame: int, max_frames: int | None = None, progress=None,
                         refine: bool = True, max_jump_frac: float = 0.03, max_chain_s: float = 2.0,
                         strong_inliers: int = 150):
    """Percorre o vídeo e devolve (H [N,3,3] frame->referência, valid [N], inliers [N], method [N]).

    method: 0 = alinhado diretamente com a referência; 1 = encadeado com o frame anterior;
            -1 = inválido (cena fora do enquadramento, frame preto, ...): H repete o último válido.

    Consistência temporal: entre frames consecutivos o drone mexe-se poucos pixels. Uma estimativa
    direta FRACA (< `strong_inliers` inliers) que salte mais de `max_jump_frac` x (lado maior da
    imagem) em relação ao frame anterior é rejeitada (provavelmente correspondências erradas) e usa-se
    o encadeamento. Uma estimativa FORTE é sempre aceite: assim, se o encadeamento tiver derivado,
    o primeiro alinhamento direto fiável corrige-o em vez de ser rejeitado. O encadeamento só é aceite durante
    `max_chain_s` segundos sem nenhum alinhamento direto (depois disso o erro acumulado seria grande).
    """
    cap = cv2.VideoCapture(str(video))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    if max_frames:
        n = min(n, max_frames)
    cap.set(cv2.CAP_PROP_POS_FRAMES, ref_frame)
    ok, ref = cap.read()
    if not ok:
        raise RuntimeError(f"Não consegui ler o frame de referência {ref_frame} de {video}")
    st = Stabilizer(ref)
    h, w = ref.shape[:2]
    corners = np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float64)
    tol = max_jump_frac * max(w, h)
    max_chain = int(max_chain_s * fps)
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

    Hs = np.tile(np.eye(3), (n, 1, 1))
    valid = np.zeros(n, bool)
    inl = np.zeros(n, np.int32)
    method = np.full(n, -1, np.int8)
    prev_feats, prev_H, prev_ok, last_direct = None, np.eye(3), False, -10**9
    for t in range(n):
        ok, img = cap.read()
        if not ok:
            Hs, valid, inl, method = Hs[:t], valid[:t], inl[:t], method[:t]
            break
        gray = st._gray(img)
        feats = st._features(gray=gray)
        H, how, n_in = None, -1, 0
        # 1) alinhamento direto com a referência (rejeitado se saltar demasiado)
        m = Match(np.eye(3), len(feats[0])) if t == ref_frame else st.match(feats, st.ref)
        if m.H is not None and (not prev_ok or t == ref_frame or m.inliers >= strong_inliers
                                or _jump(m.H, prev_H, corners) <= tol):
            H, how, n_in = m.H, 0, m.inliers
        # 2) encadeamento com o frame anterior
        elif prev_ok and prev_feats is not None and t - last_direct <= max_chain:
            step = st.match(feats, prev_feats)
            if step.H is not None:
                Hc = prev_H @ step.H
                if _jump(Hc, prev_H, corners) <= tol:
                    H, how, n_in = Hc, 1, step.inliers
        if H is not None:
            if refine and t != ref_frame:  # 2.ª passagem: aceite se for fiável ou se a correção for pequena
                r = st.refine(gray, H)
                if r.H is not None and (r.inliers >= strong_inliers or _jump(r.H, H, corners) <= tol):
                    H = r.H
            H = H / H[2, 2]
            Hs[t], valid[t], inl[t], method[t] = H, True, n_in, how
            prev_H, prev_ok = H, True
            if how == 0:
                last_direct = t
        else:
            Hs[t], prev_ok = prev_H, False      # inválido: mantém o último H só como valor de recurso
        prev_feats = feats
        if progress and t % 200 == 0:
            progress(t, n)
    cap.release()
    return Hs, valid, inl, method


def transform_points(points, H: np.ndarray) -> np.ndarray:
    """Aplica H a uma lista/array de pontos (x, y). Devolve array [K, 2]."""
    pts = np.asarray(points, dtype=np.float64).reshape(-1, 1, 2)
    if len(pts) == 0:
        return np.zeros((0, 2))
    return cv2.perspectiveTransform(pts, H).reshape(-1, 2)


def scene_visible(points_ref, H: np.ndarray, width: int, height: int, min_frac: float = 0.9) -> bool:
    """True se pelo menos `min_frac` dos pontos da cena (em coordenadas da referência) caem dentro do
    frame cuja homografia frame->referência é H. Serve para invalidar frames em que o drone se afastou."""
    p = transform_points(points_ref, np.linalg.inv(H))
    inside = (p[:, 0] >= 0) & (p[:, 0] < width) & (p[:, 1] >= 0) & (p[:, 1] < height)
    return inside.mean() >= min_frac


def save_homographies(path, Hs, valid, inliers, method, ref_frame: int, video: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, H=Hs.astype(np.float64), valid=valid, inliers=inliers, method=method,
                        ref_frame=ref_frame, video=str(video))


def load_homographies(path):
    """Devolve dict com H [N,3,3] (frame -> referência), valid, inliers, method, ref_frame."""
    d = np.load(path)
    return {k: d[k] for k in d.files}
