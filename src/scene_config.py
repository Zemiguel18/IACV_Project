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
    ref_frame: int = 0               # frame onde a cena foi desenhada (referência da estabilização)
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
            gates=gates, ref_frame=int(d.get("ref_frame", 0)),
            coordinate_system=d.get("coordinate_system", ""),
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


# ---------- arrumação da configuração ----------
_COMPASS8 = ["E", "NE", "N", "NW", "W", "SW", "S", "SE"]
_COMPASS16 = ["E", "ENE", "NE", "NNE", "N", "NNW", "NW", "WNW",
              "W", "WSW", "SW", "SSW", "S", "SSE", "SE", "ESE"]


def gate_anchor(gate: Gate) -> Point:
    """Ponto representativo do ramo: média dos pontos das linhas de entrada/saída."""
    pts = np.array(list(gate.entry_line) + list(gate.exit_line), dtype=float)
    return tuple(pts.mean(axis=0))


def compass_names(gates: list[Gate], center: Point) -> list[str]:
    """Nome de cada gate pela direção em que está em relação ao centro (N = topo da imagem).
    Atribui as 8 direções (N, NE, E, ...) sem repetir, escolhendo a combinação mais próxima
    dos ângulos reais; com mais de 8 ramos usa 16 direções."""
    from itertools import permutations
    angles = []
    for g in gates:
        x, y = gate_anchor(g)
        angles.append(np.degrees(np.arctan2(-(y - center[1]), x - center[0])) % 360)  # y da imagem cresce para baixo
    names = _COMPASS8 if len(gates) <= 8 else _COMPASS16
    step = 360 / len(names)
    if len(gates) > 6:  # muitas combinações: setor mais próximo de cada um
        return [names[int(((a + step / 2) % 360) // step)] for a in angles]

    def dist(a, k):
        d = abs(a - k * step) % 360
        return min(d, 360 - d)
    best = min(permutations(range(len(names)), len(gates)),
               key=lambda ks: sum(dist(a, k) for a, k in zip(angles, ks)))
    return [names[k] for k in best]


def expand_roi(roi: list[Point], gates: list[Gate], width: int, height: int, margin: int = 10) -> list[Point]:
    """Alarga a ROI o mínimo necessário para conter todas as linhas e filas dos gates
    (união da ROI com essas formas, com uma pequena margem). Se já as contém, devolve-a igual."""
    shapes = [p for g in gates for p in [*g.entry_line, *g.exit_line, *g.queue_zone]]
    if all(point_in_polygon(p, roi) for p in shapes):
        return roi
    mask = np.zeros((height, width), np.uint8)
    cv2.fillPoly(mask, [np.round(np.array(roi)).astype(np.int32)], 255)
    extra = np.zeros_like(mask)
    for g in gates:
        for line in (g.entry_line, g.exit_line):
            if len(line) == 2:
                a, b = (tuple(int(round(v)) for v in p) for p in line)
                cv2.line(extra, a, b, 255, 1)
        if len(g.queue_zone) >= 3:
            cv2.fillPoly(extra, [np.round(np.array(g.queue_zone)).astype(np.int32)], 255)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * margin + 1, 2 * margin + 1))
    mask |= cv2.dilate(extra, k)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cnt = max(contours, key=cv2.contourArea)
    if len(contours) > 1:  # alguma forma ficou separada da ROI -> envolvente convexa de tudo
        cnt = cv2.convexHull(np.vstack(contours))
    cnt = cv2.approxPolyDP(cnt, 2.0, True)
    return [(float(x), float(y)) for x, y in cnt.reshape(-1, 2)]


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
