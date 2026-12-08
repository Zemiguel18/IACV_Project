"""Tarefa 2 - deteção de veículos (YOLO / Ultralytics).

Três famílias de modelos, com a mesma interface e o mesmo formato de saída:
  - "visdrone": YOLO11 afinado no VisDrone-DET (scripts/train_detector.py)  -> modelo principal
  - "coco":     YOLO11 pré-treinado em COCO (car, motorcycle, bus, truck)   -> baseline
  - "dota":     YOLO11-OBB pré-treinado em DOTA (small/large vehicle)       -> baseline aéreo
As classes de cada modelo são mapeadas para um conjunto comum (VEHICLE_CLASSES). As caixas
orientadas do DOTA são convertidas para caixas alinhadas com os eixos (o tracker usa xyxy).

Formato das deteções (outputs/detections/<video>.csv), uma linha por deteção:
    frame, x1, y1, x2, y2, conf, cls, in_roi
  - frame: índice 0-based do vídeo; caixas em píxeis do frame ORIGINAL (não estabilizado);
  - cls: índice em VEHICLE_CLASSES;
  - in_roi: 1 se o centro da caixa, convertido para o ref_frame com a homografia da Tarefa 1,
    cai dentro da ROI; 0 se fora; -1 se o frame não tem homografia válida.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "models"

VEHICLE_CLASSES = ["car", "van", "truck", "bus", "motor"]
_C = {n: i for i, n in enumerate(VEHICLE_CLASSES)}

# classe do modelo -> classe comum (as que não aparecem são descartadas)
CLASS_MAPS = {
    "visdrone": {"car": _C["car"], "van": _C["van"], "truck": _C["truck"], "bus": _C["bus"], "motor": _C["motor"],
                 "tricycle": _C["motor"], "awning-tricycle": _C["motor"]},
    "coco": {"car": _C["car"], "truck": _C["truck"], "bus": _C["bus"], "motorcycle": _C["motor"]},
    "dota": {"small vehicle": _C["car"], "large vehicle": _C["truck"]},
}

COLUMNS = ["frame", "x1", "y1", "x2", "y2", "conf", "cls", "in_roi"]


def default_device() -> str:
    """GPU CUDA (Windows/Linux) -> "0"; Mac Apple Silicon -> "mps"; senão "cpu"."""
    import torch
    if torch.cuda.is_available():
        return "0"
    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"


@dataclass
class DetectorConfig:
    weights: str = "visdrone_s.pt"
    kind: str = "visdrone"        # visdrone | coco | dota
    imgsz: int = 1024
    conf: float = 0.25
    iou: float = 0.6              # NMS
    device: str = field(default_factory=default_device)

    @staticmethod
    def preset(name: str, **over) -> "DetectorConfig":
        p = {
            "visdrone": DetectorConfig("visdrone_s.pt", "visdrone", 1024),
            "coco": DetectorConfig("yolo11m.pt", "coco", 1280),
            "dota": DetectorConfig("yolo11m-obb.pt", "dota", 960),
        }[name]
        for k, v in over.items():
            if v is not None:
                setattr(p, k, v)
        return p


def resolve_weights(w: str) -> str:
    """Procura os pesos em models/; se não existirem, devolve o nome (o Ultralytics descarrega os oficiais)."""
    if Path(w).exists():
        return str(w)
    if (MODELS / w).exists():
        return str(MODELS / w)
    return w


class Detector:
    def __init__(self, cfg: DetectorConfig):
        from ultralytics import YOLO
        self.cfg = cfg
        self.model = YOLO(resolve_weights(cfg.weights))
        cmap = CLASS_MAPS[cfg.kind]
        self.map = {i: cmap[n] for i, n in self.model.names.items() if n in cmap}
        self.keep_ids = sorted(self.map)

    def __call__(self, frames: list[np.ndarray]) -> list[np.ndarray]:
        """Deteta veículos num lote de frames BGR. Devolve, por frame, um array [N, 6]:
        x1, y1, x2, y2, conf, cls (classe comum)."""
        c = self.cfg
        res = self.model.predict(frames, imgsz=c.imgsz, conf=c.conf, iou=c.iou, device=c.device,
                                 classes=self.keep_ids, verbose=False)
        out = []
        for r in res:
            b = r.obb if r.obb is not None else r.boxes  # DOTA: caixa orientada -> caixa alinhada que a contém
            xyxy = b.xyxy.cpu().numpy()
            conf, cls = b.conf.cpu().numpy(), b.cls.cpu().numpy()
            if len(cls):
                cls = np.array([self.map[int(k)] for k in cls], dtype=np.float32)
                out.append(np.column_stack([xyxy, conf, cls]).astype(np.float32))
            else:
                out.append(np.zeros((0, 6), np.float32))
        return out


def roi_flags(dets: np.ndarray, H: np.ndarray | None, valid: bool, roi) -> np.ndarray:
    """1/0 se o centro da caixa (convertido para o ref_frame) está dentro/fora da ROI; -1 sem homografia."""
    if len(dets) == 0:
        return np.zeros(0, np.float32)
    if H is None or not valid:
        return -np.ones(len(dets), np.float32)
    from .stabilization import transform_points
    ctr = np.column_stack([(dets[:, 0] + dets[:, 2]) / 2, (dets[:, 1] + dets[:, 3]) / 2])
    ref = transform_points(ctr, H)
    poly = np.asarray(roi, np.float32).reshape(-1, 1, 2)
    return np.array([cv2.pointPolygonTest(poly, (float(x), float(y)), False) >= 0 for x, y in ref], np.float32)


def detect_video(video, det: Detector, scene=None, homographies=None, batch: int = 8,
                 start: int = 0, end: int | None = None, stride: int = 1, progress=None) -> np.ndarray:
    """Corre o detetor nos frames [start, end) com passo `stride`. Devolve array [M, 8] (COLUMNS)."""
    cap = cv2.VideoCapture(str(video))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    end = n if end is None else min(end, n)
    cap.set(cv2.CAP_PROP_POS_FRAMES, start)
    rows, buf, idx = [], [], []

    def flush():
        for f, d in zip(idx, det(buf)):
            if homographies is not None and scene is not None and f < len(homographies["H"]):
                flags = roi_flags(d, homographies["H"][f], bool(homographies["valid"][f]), scene.roi)
            else:
                flags = -np.ones(len(d), np.float32)
            if len(d):
                rows.append(np.column_stack([np.full(len(d), f, np.float32), d, flags]))
        buf.clear()
        idx.clear()

    f = start
    while f < end and cap.grab():
        if (f - start) % stride == 0:
            ok, frame = cap.retrieve()
            if ok:
                buf.append(frame)
                idx.append(f)
            if len(buf) == batch:
                flush()
                if progress:
                    progress(f + 1 - start, end - start)
        f += 1
    if buf:
        flush()
    cap.release()
    return np.concatenate(rows) if rows else np.zeros((0, len(COLUMNS)), np.float32)


def save_detections(path, dets: np.ndarray, meta: dict | None = None) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as fh:
        if meta:
            fh.write("# " + " ".join(f"{k}={v}" for k, v in meta.items()) + "\n")
        fh.write(",".join(COLUMNS) + "\n")
        for r in dets:
            fh.write(f"{int(r[0])},{r[1]:.1f},{r[2]:.1f},{r[3]:.1f},{r[4]:.1f},{r[5]:.3f},{int(r[6])},{int(r[7])}\n")


def load_detections(path) -> np.ndarray:
    """Devolve array [M, 8] com as colunas COLUMNS (ignora o comentário e o cabeçalho)."""
    with open(path) as fh:
        rows = [ln for ln in fh if ln.strip() and not ln.startswith("#") and not ln.startswith("frame")]
    if not rows:
        return np.zeros((0, len(COLUMNS)), np.float32)
    return np.loadtxt(rows, delimiter=",", dtype=np.float32, ndmin=2)


def read_meta(path) -> dict:
    with open(path) as fh:
        first = fh.readline()
    if not first.startswith("#"):
        return {}
    return dict(kv.split("=", 1) for kv in first[1:].split())


def by_frame(dets: np.ndarray) -> dict[int, np.ndarray]:
    """Agrupa as deteções por frame: {frame: [N, 7] (x1, y1, x2, y2, conf, cls, in_roi)}."""
    out: dict[int, np.ndarray] = {}
    if len(dets) == 0:
        return out
    d = dets[np.argsort(dets[:, 0], kind="stable")]
    frames, starts = np.unique(d[:, 0].astype(int), return_index=True)
    ends = list(starts[1:]) + [len(d)]
    for f, s, e in zip(frames, starts, ends):
        out[int(f)] = d[s:e, 1:]
    return out
