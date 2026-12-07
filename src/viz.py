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
