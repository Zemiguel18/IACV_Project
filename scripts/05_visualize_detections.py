"""Tarefa 2 - desenha as deteções guardadas por 04_detect.py, para inspeção e para o relatório.

Uso:
    python scripts/05_visualize_detections.py configs/video_002.json                 # mosaico de 6 frames
    python scripts/05_visualize_detections.py configs/video_002.json --model dota
    python scripts/05_visualize_detections.py configs/video_002.json --video --end 900  # vídeo anotado

Resultado:
    outputs/detections/<modelo>/<video>_samples.jpg   mosaico (frames espalhados pelo vídeo)
    outputs/videos/<video>_det_<modelo>.mp4            vídeo anotado (com --video)
A ROI/gates são desenhados no frame atual com a inversa da homografia da Tarefa 1.
Deteções fora da ROI aparecem a cinzento.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from src.detection import VEHICLE_CLASSES, by_frame, load_detections, read_meta  # noqa: E402
from src.scene_config import Scene  # noqa: E402
from src.stabilization import load_homographies  # noqa: E402
from src.viz import draw_detections, draw_scene, scene_in_frame  # noqa: E402


def render(frame, f, dets_f, scene, Hs):
    if Hs is not None and f < len(Hs["H"]) and Hs["valid"][f]:
        frame = draw_scene(frame, scene_in_frame(scene, Hs["H"][f]), alpha=0.15)
    frame = draw_detections(frame, dets_f.get(f, np.zeros((0, 7))), VEHICLE_CLASSES)
    n_roi = int((dets_f.get(f, np.zeros((0, 7)))[:, 6] == 1).sum()) if f in dets_f else 0
    cv2.putText(frame, f"frame {f}  deteccoes na ROI: {n_roi}", (15, 40), cv2.FONT_HERSHEY_SIMPLEX,
                max(0.8, frame.shape[1] / 1600), (255, 255, 255), 2, cv2.LINE_AA)
    return frame


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("config")
    ap.add_argument("--model", default="auto", help="pasta em outputs/detections/")
    ap.add_argument("--conf", type=float, default=0.25, help="só desenha deteções com conf >= este valor")
    ap.add_argument("--n", type=int, default=6, help="n.º de frames no mosaico")
    ap.add_argument("--video", action="store_true", help="gera vídeo anotado")
    ap.add_argument("--start", type=int)
    ap.add_argument("--end", type=int)
    args = ap.parse_args()

    scene = Scene.load(args.config)
    name = Path(scene.video).stem
    csv = ROOT / "outputs" / "detections" / args.model / f"{name}.csv"
    meta = read_meta(csv)
    dets = load_detections(csv)
    dets_f = by_frame(dets[dets[:, 5] >= args.conf])
    npz = ROOT / "outputs" / "stabilization" / f"{name}.npz"
    Hs = load_homographies(npz) if npz.exists() else None
    video = ROOT / scene.video
    cap = cv2.VideoCapture(str(video))
    start = args.start if args.start is not None else int(meta.get("start", 0))
    end = args.end if args.end is not None else int(meta.get("end", scene.n_frames))
    stride = int(meta.get("stride", 1))

    if args.video:
        out = ROOT / "outputs" / "videos" / f"{name}_det_{args.model}.mp4"
        out.parent.mkdir(parents=True, exist_ok=True)
        w = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"mp4v"), scene.fps / stride, (scene.width, scene.height))
        cap.set(cv2.CAP_PROP_POS_FRAMES, start)
        for f in range(start, end):
            ok, frame = cap.read()
            if not ok:
                break
            if (f - start) % stride == 0:
                w.write(render(frame, f, dets_f, scene, Hs))
        w.release()
        print(f"Vídeo: {out.relative_to(ROOT)}")
        return

    # mosaico: frames com deteções, espalhados pelo intervalo
    cand = [f for f in sorted(dets_f) if start <= f < end] or list(range(start, end, max(1, (end - start) // args.n)))
    pick = [cand[int(i)] for i in np.linspace(0, len(cand) - 1, min(args.n, len(cand)))]
    tiles = []
    for f in pick:
        cap.set(cv2.CAP_PROP_POS_FRAMES, f)
        ok, frame = cap.read()
        if ok:
            tiles.append(render(frame, f, dets_f, scene, Hs))
    cols = 3 if scene.width >= scene.height else 6
    rows = [np.hstack(tiles[i:i + cols] + [np.zeros_like(tiles[0])] * (cols - len(tiles[i:i + cols])))
            for i in range(0, len(tiles), cols)]
    grid = np.vstack(rows)
    s = min(1.0, 3000 / grid.shape[1])
    out = csv.with_name(f"{name}_samples.jpg")
    cv2.imwrite(str(out), cv2.resize(grid, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(f"Mosaico: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
