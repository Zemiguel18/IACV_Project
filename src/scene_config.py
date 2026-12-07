"""Representação da cena (ROI, gates, FPS) e utilitários geométricos - Tarefa 1.

Usado mais tarde pelas Tarefas 4 e 5 (análise de gates e analytics).
Convenção: pixels, origem no canto superior esquerdo, x -> direita, y -> baixo.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import cv2
import numpy as np

Point = tuple[float, float]


@dataclass
class Gate:
    name: str
    entry_line: list[Point]          # 2 pontos: linha que o veículo cruza ao ENTRAR ([] se o ramo só tem saída)
    exit_line: list[Point]           # 2 pontos: linha que o veículo cruza ao SAIR ([] se o ramo só tem entrada)
    queue_zone: list[Point] = field(default_factory=list)  # polígono da fila de espera (opcional)


@dataclass
class Scene:
    video: str
    width: int
    height: int
    fps: float
    n_frames: int
    roi: list[Point]                 # polígono da rotunda
    center: Point                    # centro da ilha central
    gates: list[Gate]
    coordinate_system: str = "pixels; origin top-left; x right; y down"

    # ---------- I/O ----------
    def save(self, path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path) -> "Scene":
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        pts = lambda lst: [tuple(p) for p in lst]
        gates = [
            Gate(g["name"], pts(g["entry_line"]), pts(g["exit_line"]), pts(g.get("queue_zone", [])))
            for g in d["gates"]
        ]
        return cls(
            video=d["video"], width=d["width"], height=d["height"], fps=d["fps"],
            n_frames=d["n_frames"], roi=pts(d["roi"]), center=tuple(d["center"]),
            gates=gates, coordinate_system=d.get("coordinate_system", ""),
        )

    # ---------- tempo ----------
    def frame_to_seconds(self, frame: int) -> float:
        return frame / self.fps

    def seconds_to_frame(self, seconds: float) -> int:
        return int(round(seconds * self.fps))

    # ---------- consultas ----------
    def in_roi(self, pt: Point) -> bool:
        return point_in_polygon(pt, self.roi)

    def in_queue_zone(self, gate: Gate, pt: Point) -> bool:
        return point_in_polygon(pt, gate.queue_zone)


# ---------- geometria ----------
def point_in_polygon(pt: Point, polygon: list[Point]) -> bool:
    if len(polygon) < 3:
        return False
    cnt = np.array(polygon, dtype=np.float32).reshape(-1, 1, 2)
    return cv2.pointPolygonTest(cnt, (float(pt[0]), float(pt[1])), False) >= 0


def _cross(o: Point, a: Point, b: Point) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def segments_intersect(p1: Point, p2: Point, q1: Point, q2: Point) -> bool:
    """True se o segmento p1-p2 (movimento) cruza o segmento q1-q2 (linha do gate)."""
    d1, d2 = _cross(q1, q2, p1), _cross(q1, q2, p2)
    d3, d4 = _cross(p1, p2, q1), _cross(p1, p2, q2)
    return d1 * d2 < 0 and d3 * d4 < 0


def crossing_direction(line: list[Point], p_prev: Point, p_curr: Point, center: Point):
    """Devolve 'in' se o movimento p_prev->p_curr cruza a linha em direção ao centro
    da rotunda, 'out' se se afasta do centro, ou None se não cruza a linha."""
    a, b = line
    if not segments_intersect(p_prev, p_curr, a, b):
        return None
    same_side_as_center = _cross(a, b, center) * _cross(a, b, p_curr) > 0
    return "in" if same_side_as_center else "out"
