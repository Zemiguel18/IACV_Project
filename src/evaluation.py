"""Avaliação de desempenho (Tarefa 2: deteção; Tarefa 6: tracking e analytics).

Deteção (Tarefa 2)
------------------
Anotações manuais (ground truth, GT) em data/annotations/detection/<video>.csv:
    frame, x1, y1, x2, y2, split          (split = dev | test)
Caixas alinhadas com os eixos, em píxeis do frame original, classe única "veículo".

Correspondência GT <-> deteções por frame: greedy por confiança decrescente, IoU >= iou_thr
(critério habitual do PASCAL VOC / VisDrone). Só conta o que está dentro da ROI da cena:
  - GT fora da ROI é ignorado;
  - deteções fora da ROI são ignoradas, e uma deteção que corresponde a um GT ignorado também
    (nem TP nem FP), para não penalizar casos de fronteira.
Métricas: precisão, recall, F1 (no limiar de confiança de operação) e AP50 (área sob a curva
precisão-recall, interpolação de todos os pontos, com todas as deteções acima de conf_min).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

ANN_COLUMNS = ["frame", "x1", "y1", "x2", "y2", "split"]


def iou_matrix(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """IoU entre caixas a [N,4] e b [M,4] (x1, y1, x2, y2). Devolve [N, M]."""
    if len(a) == 0 or len(b) == 0:
        return np.zeros((len(a), len(b)))
    x1 = np.maximum(a[:, None, 0], b[None, :, 0])
    y1 = np.maximum(a[:, None, 1], b[None, :, 1])
    x2 = np.minimum(a[:, None, 2], b[None, :, 2])
    y2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    area = lambda r: (r[:, 2] - r[:, 0]) * (r[:, 3] - r[:, 1])  # noqa: E731
    return inter / (area(a)[:, None] + area(b)[None, :] - inter + 1e-9)


def in_polygon(boxes: np.ndarray, poly) -> np.ndarray:
    """Máscara: centro de cada caixa dentro do polígono (coordenadas do mesmo frame)."""
    if len(boxes) == 0:
        return np.zeros(0, bool)
    p = np.asarray(poly, np.float32).reshape(-1, 1, 2)
    c = np.column_stack([(boxes[:, 0] + boxes[:, 2]) / 2, (boxes[:, 1] + boxes[:, 3]) / 2])
    return np.array([cv2.pointPolygonTest(p, (float(x), float(y)), False) >= 0 for x, y in c])


@dataclass
class FrameMatch:
    scores: np.ndarray   # confiança das deteções que contam (dentro da ROI e não ignoradas)
    tp: np.ndarray       # 1 se a deteção correspondente é TP
    n_gt: int            # n.º de GT que contam


def match_frame(gt: np.ndarray, det: np.ndarray, gt_valid: np.ndarray, det_valid: np.ndarray,
                iou_thr: float = 0.5) -> FrameMatch:
    """gt [G,4]; det [D,5] (x1,y1,x2,y2,conf); *_valid: máscaras 'dentro da ROI'."""
    order = np.argsort(-det[:, 4]) if len(det) else np.zeros(0, int)
    det = det[order]
    det_valid = det_valid[order] if len(det_valid) else det_valid
    ious = iou_matrix(det[:, :4], gt)
    used = np.zeros(len(gt), bool)
    scores, tps = [], []
    for i in range(len(det)):
        j = -1
        if len(gt):
            cand = np.where(~used & (ious[i] >= iou_thr))[0]
            if len(cand):
                j = cand[np.argmax(ious[i, cand])]
        if j >= 0:
            used[j] = True
            if gt_valid[j]:
                scores.append(det[i, 4]); tps.append(1)
            # deteção que corresponde a GT ignorado: não conta
        elif det_valid[i]:
            scores.append(det[i, 4]); tps.append(0)
    return FrameMatch(np.array(scores), np.array(tps), int(gt_valid.sum()))


def summarize(matches: list[FrameMatch], conf_thr: float) -> dict:
    """Precisão/recall/F1 em conf >= conf_thr e AP50 com todas as deteções."""
    n_gt = sum(m.n_gt for m in matches)
    s = np.concatenate([m.scores for m in matches]) if matches else np.zeros(0)
    t = np.concatenate([m.tp for m in matches]) if matches else np.zeros(0)
    keep = s >= conf_thr
    tp, fp = int(t[keep].sum()), int((1 - t[keep]).sum())
    fn = n_gt - tp
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / n_gt if n_gt else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    # AP (interpolação de todos os pontos)
    o = np.argsort(-s)
    ctp, cfp = np.cumsum(t[o]), np.cumsum(1 - t[o])
    rec = ctp / max(n_gt, 1)
    prec = ctp / np.maximum(ctp + cfp, 1e-9)
    mrec = np.concatenate([[0], rec, [1]])
    mpre = np.concatenate([[1], prec, [0]])
    mpre = np.maximum.accumulate(mpre[::-1])[::-1]
    idx = np.where(mrec[1:] != mrec[:-1])[0]
    ap = float(np.sum((mrec[idx + 1] - mrec[idx]) * mpre[idx + 1])) if len(s) and n_gt else 0.0
    return dict(n_gt=n_gt, tp=tp, fp=fp, fn=fn, precision=p, recall=r, f1=f1, ap50=ap)


# ---------- anotações ----------
def load_annotations(path) -> dict[int, dict]:
    """{frame: {"boxes": [G,4], "split": "dev"|"test"}}. Frames anotados sem veículos têm boxes vazio
    (linha com x1 = -1)."""
    out: dict[int, dict] = {}
    path = Path(path)
    if not path.exists():
        return out
    for ln in path.read_text().splitlines():
        if not ln.strip() or ln.startswith("#") or ln.startswith("frame"):
            continue
        f, x1, y1, x2, y2, split = ln.split(",")
        e = out.setdefault(int(f), {"boxes": [], "split": split.strip()})
        if float(x1) >= 0:
            e["boxes"].append([float(x1), float(y1), float(x2), float(y2)])
    for e in out.values():
        e["boxes"] = np.array(e["boxes"], np.float32).reshape(-1, 4)
    return out


def save_annotations(path, ann: dict[int, dict]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [",".join(ANN_COLUMNS)]
    for f in sorted(ann):
        e = ann[f]
        if len(e["boxes"]) == 0:
            lines.append(f"{f},-1,-1,-1,-1,{e['split']}")
        for b in e["boxes"]:
            lines.append(f"{f},{b[0]:.1f},{b[1]:.1f},{b[2]:.1f},{b[3]:.1f},{e['split']}")
    path.write_text("\n".join(lines) + "\n")
