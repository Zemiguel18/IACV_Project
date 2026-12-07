"""Desenho da configuração da cena sobre uma imagem."""
from __future__ import annotations

import cv2
import numpy as np

from .scene_config import Scene

YELLOW, GREEN, RED, CYAN, WHITE = (0, 255, 255), (0, 220, 0), (0, 0, 255), (255, 255, 0), (255, 255, 255)


def _poly(pts):
    return np.array(pts, dtype=np.int32).reshape(-1, 1, 2)


def draw_scene(img: np.ndarray, scene: Scene, alpha: float = 0.25) -> np.ndarray:
    out = img.copy()
    th = max(2, out.shape[1] // 600)
    fs = max(0.6, out.shape[1] / 1600)

    # zonas de fila (semi-transparentes)
    overlay = out.copy()
    for g in scene.gates:
        if len(g.queue_zone) >= 3:
            cv2.fillPoly(overlay, [_poly(g.queue_zone)], CYAN)
    out = cv2.addWeighted(overlay, alpha, out, 1 - alpha, 0)

    # ROI
    cv2.polylines(out, [_poly(scene.roi)], True, YELLOW, th)
    cx, cy = map(int, scene.center)
    cv2.circle(out, (cx, cy), th * 3, WHITE, -1)

    # gates
    for g in scene.gates:
        for line, color, tag in ((g.entry_line, GREEN, "IN"), (g.exit_line, RED, "OUT")):
            if len(line) < 2:  # ramo só de entrada ou só de saída
                continue
            a, b = (int(line[0][0]), int(line[0][1])), (int(line[1][0]), int(line[1][1]))
            cv2.line(out, a, b, color, th + 1)
            mid = ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2)
            cv2.putText(out, f"{g.name}-{tag}", (mid[0] + 8, mid[1] - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, fs, color, th, cv2.LINE_AA)
        if len(g.queue_zone) >= 3:
            cv2.polylines(out, [_poly(g.queue_zone)], True, CYAN, th)
    return out


# --- Tarefa 2: deteções -------------------------------------------------------------------
CLASS_COLORS = [(255, 180, 0), (0, 200, 255), (0, 120, 255), (255, 0, 200), (120, 255, 120)]  # car van truck bus motor


def draw_detections(img: np.ndarray, dets: np.ndarray, class_names=None, show_conf: bool = True,
                    dim_outside_roi: bool = True) -> np.ndarray:
    """Desenha deteções [N, >=6] (x1, y1, x2, y2, conf, cls[, in_roi]) sobre o frame (em píxeis do frame).
    Deteções fora da ROI (in_roi == 0) aparecem a cinzento."""
    out = img.copy()
    th = max(1, out.shape[1] // 900)
    fs = max(0.4, out.shape[1] / 3200)
    for d in dets:
        x1, y1, x2, y2, conf, cls = d[:6]
        outside = dim_outside_roi and len(d) > 6 and d[6] == 0
        color = (150, 150, 150) if outside else CLASS_COLORS[int(cls) % len(CLASS_COLORS)]
        cv2.rectangle(out, (int(x1), int(y1)), (int(x2), int(y2)), color, th)
        if show_conf:
            label = f"{class_names[int(cls)] if class_names else int(cls)} {conf:.2f}"
            cv2.putText(out, label, (int(x1), int(y1) - 3), cv2.FONT_HERSHEY_SIMPLEX, fs, color, max(1, th - 1), cv2.LINE_AA)
    return out


def scene_in_frame(scene: Scene, H_frame_to_ref: np.ndarray) -> Scene:
    """Cópia da cena com todos os pontos levados do ref_frame para o frame atual (inversa de H),
    para desenhar a ROI/gates no sítio certo num frame não estabilizado."""
    from dataclasses import replace
    from .scene_config import Gate
    from .stabilization import transform_points
    Hi = np.linalg.inv(H_frame_to_ref)

    def tp(pts):
        return [tuple(p) for p in transform_points(pts, Hi).tolist()] if len(pts) else []

    gates = [Gate(g.name, tp(g.entry_line), tp(g.exit_line), tp(g.queue_zone)) for g in scene.gates]
    return replace(scene, roi=tp(scene.roi), center=tp([scene.center])[0], gates=gates)
