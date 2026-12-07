#!/usr/bin/env python
"""Tarefa 1 - configuração interativa da cena (ROI + gates).

Uso:
    python scripts/02_configure_scene.py data/videos/VIDEO.mp4 --gates T B L R

Passos (clicas com o botão esquerdo no frame):
  1. ROI        - polígono à volta da rotunda (>= 3 pontos)
  2. Centro     - 1 clique no meio da ilha central
  3. Por gate (um gate = um ramo/estrada ligado à rotunda):
       ENTRADA  - 2 cliques a atravessar a(s) faixa(s) de entrada, de lado a lado (S se o ramo só tem saída)
       SAÍDA    - 2 cliques a atravessar a(s) faixa(s) de saída (S se o ramo só tem entrada)
       FILA     - polígono da zona de espera antes da entrada (só se houver entrada; S para saltar)

No fim, automaticamente: a ROI é alargada para conter todas as linhas/filas, os gates são
renomeados pela posição (N, NE, E, ... ; usa --keep-names para manter os teus) e o frame
usado (--frame) é guardado como ref_frame (referência para a estabilização).

Teclas: Enter = confirmar | Backspace = desfazer ponto | S = saltar | Esc = sair
"""
#Configuração interativa: clicas para definir a ROI, o centro da rotunda e, para cada gate, a linha de entrada, a linha de saída e a zona de fila. Guarda o resultado em configs/<video>.json.
#python scripts/02_configure_scene.py data/videos/video_000.mp4 --gates T B L R
import argparse
import sys
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.scene_config import Gate, Scene, compass_names, expand_roi  # noqa: E402
from src.viz import draw_scene  # noqa: E402

WINDOW = "Configurar cena"
YELLOW, GREEN, RED, CYAN = (0, 255, 255), (0, 220, 0), (0, 0, 255), (255, 255, 0)


class Clicker:
    def __init__(self, image, max_w=1400, max_h=800):
        h, w = image.shape[:2]
        self.scale = min(max_w / w, max_h / h, 1.0)
        size = (int(w * self.scale), int(h * self.scale))
        self.base = cv2.resize(image, size) if self.scale < 1 else image.copy()
        self.canvas = self.base.copy()      # desenhos já confirmados
        self.pts, self.limit = [], None
        cv2.namedWindow(WINDOW, cv2.WINDOW_AUTOSIZE)
        cv2.setMouseCallback(WINDOW, self._mouse)

    def _mouse(self, event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN and (self.limit is None or len(self.pts) < self.limit):
            self.pts.append((x, y))

    @staticmethod
    def _header(img, lines, scales=(0.6, 0.5), colors=((255, 255, 255), (180, 180, 180))):
        """Escreve texto no topo da imagem, partindo as linhas que não cabem na largura."""
        font, pad, gap = cv2.FONT_HERSHEY_SIMPLEX, 8, 6
        max_w = img.shape[1] - 2 * pad
        rows = []  # (texto, escala, cor)
        for text, scale, color in zip(lines, scales, colors):
            cur = ""
            for word in text.split():
                cand = f"{cur} {word}".strip()
                if cur and cv2.getTextSize(cand, font, scale, 1)[0][0] > max_w:
                    rows.append((cur, scale, color))
                    cur = word
                else:
                    cur = cand
            if cur:
                rows.append((cur, scale, color))
        heights = [cv2.getTextSize("Ag", font, s, 1)[0][1] for _, s, _ in rows]
        total = pad + sum(h + gap for h in heights) + pad
        cv2.rectangle(img, (0, 0), (img.shape[1], total), (0, 0, 0), -1)
        y = pad
        for (text, scale, color), h in zip(rows, heights):
            y += h
            cv2.putText(img, text, (pad, y), font, scale, color, 1, cv2.LINE_AA)
            y += gap

    @staticmethod
    def _draw(img, pts, color, closed):
        for p in pts:
            cv2.circle(img, p, 4, color, -1)
        for a, b in zip(pts, pts[1:]):
            cv2.line(img, a, b, color, 2)
        if closed and len(pts) >= 3:
            cv2.line(img, pts[-1], pts[0], color, 2)

    def collect(self, prompt, n=None, min_pts=1, color=YELLOW, closed=False, optional=False):
        """Devolve pontos em coordenadas do frame original (ou None se saltado)."""
        self.pts, self.limit = [], n
        keys = "Enter=confirmar  Backspace=desfazer  Esc=sair" + ("  S=saltar" if optional else "")
        print(prompt)
        while True:
            if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                sys.exit("Janela fechada.")
            frame = self.canvas.copy()
            self._draw(frame, self.pts, color, closed)
            self._header(frame, [prompt, keys])
            cv2.imshow(WINDOW, frame)
            k = cv2.waitKey(20) & 0xFF
            need = n if n is not None else min_pts
            if k == 27:
                sys.exit("Cancelado.")
            elif k in (8, 127) and self.pts:  # 127 = Backspace/Delete no macOS
                self.pts.pop()
            elif k in (ord("s"), ord("S")) and optional:
                return None
            elif k in (13, 10) and len(self.pts) >= need:
                self._draw(self.canvas, self.pts, color, closed)
                return [(round(x / self.scale, 1), round(y / self.scale, 1)) for x, y in self.pts]

    def show(self, image, text):
        h, w = image.shape[:2]
        img = cv2.resize(image, (int(w * self.scale), int(h * self.scale))) if self.scale < 1 else image.copy()
        self._header(img, [text])
        print(text)
        cv2.imshow(WINDOW, img)
        while True:
            k = cv2.waitKey(50) & 0xFF
            if k in (ord("y"), ord("Y"), 13):
                return True
            if k in (ord("n"), ord("N"), 27):
                return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--gates", nargs="+", default=["T", "B", "L", "R"],
                    help="nomes dos gates (default: T B L R = Top, Bottom, Left, Right)")
    ap.add_argument("--frame", type=int, default=0, help="índice do frame a usar como base")
    ap.add_argument("--out", default=str(ROOT / "configs"))
    ap.add_argument("--keep-names", action="store_true", help="não renomear os gates pela posição")
    args = ap.parse_args()

    cap = cv2.VideoCapture(args.video)
    if not cap.isOpened():
        sys.exit(f"Não consegui abrir {args.video}")
    fps = cap.get(cv2.CAP_PROP_FPS)
    n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.set(cv2.CAP_PROP_POS_FRAMES, args.frame)
    ok, img = cap.read()
    cap.release()
    if not ok:
        sys.exit("Não consegui ler o frame pedido.")

    c = Clicker(img)
    roi = c.collect("1) ROI: clica nos vértices do polígono da rotunda (min. 3)", min_pts=3, color=YELLOW, closed=True)
    center = c.collect("2) CENTRO: 1 clique no meio da ilha central", n=1, color=(255, 255, 255))[0]

    gates = []
    for name in args.gates:
        # Um gate (ramo da rotunda) pode ser só de entrada ou só de saída (vias de sentido único).
        while True:
            entry = c.collect(f"3) Gate {name} - ENTRADA: 2 cliques a atravessar a faixa de entrada "
                              f"(S se este ramo nao tem entrada)", n=2, color=GREEN, optional=True)
            exit_ = c.collect(f"3) Gate {name} - SAIDA: 2 cliques a atravessar a faixa de saida "
                              f"(S se este ramo nao tem saida)", n=2, color=RED, optional=True)
            if entry or exit_:
                break
            print(f"Gate {name}: tem de ter pelo menos uma linha (entrada ou saida). Repete.")
        queue = None
        if entry:
            queue = c.collect(f"3) Gate {name} - FILA: poligono da zona de espera (S para saltar)",
                              min_pts=3, color=CYAN, closed=True, optional=True)
        gates.append(Gate(name, entry or [], exit_ or [], queue or []))

    new_roi = expand_roi(roi, gates, w, h)
    if new_roi is not roi:
        print("ROI alargada para conter todas as linhas e filas dos gates.")
    if not args.keep_names:
        for g, new in zip(gates, compass_names(gates, center)):
            print(f"Gate {g.name} -> {new}")
            g.name = new
    scene = Scene(video=Path(args.video).as_posix(), width=w, height=h, fps=fps, n_frames=n_frames,
                  roi=new_roi, center=center, gates=gates, ref_frame=args.frame)
    preview = draw_scene(img, scene)

    if c.show(preview, "Guardar? Y/Enter = sim, N/Esc = nao"):
        stem = Path(args.video).stem
        json_path = Path(args.out) / f"{stem}.json"
        scene.save(json_path)
        prev_dir = ROOT / "outputs" / "scene_previews"
        prev_dir.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(prev_dir / f"{stem}.png"), preview)
        print(f"Guardado: {json_path}")
    else:
        print("Descartado.")
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
