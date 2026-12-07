#!/usr/bin/env python
"""Tarefa 1 - inventário dos vídeos.

Para cada vídeo em data/videos/: FPS, resolução, nº de frames, duração.
Guarda o 1.º frame (data/frames/) e uma contact sheet (reports/contact_sheet.jpg)
para perceberes depressa quantas rotundas/ângulos diferentes existem.
"""
#Faz o inventário dos vídeos: resolução, FPS, n.º de frames e duração. Guarda o 1.º frame de cada vídeo e cria uma contact sheet.
#python scripts/01_inspect_videos.py
import argparse
import csv
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
VIDEO_EXT = {".mp4", ".mov", ".avi", ".mkv", ".m4v"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--videos", default=str(ROOT / "data" / "videos"))
    ap.add_argument("--thumb-width", type=int, default=360)
    ap.add_argument("--cols", type=int, default=4)
    args = ap.parse_args()

    videos = sorted(p for p in Path(args.videos).iterdir() if p.suffix.lower() in VIDEO_EXT)
    if not videos:
        print(f"Nenhum vídeo encontrado em {args.videos}")
        return

    frames_dir = ROOT / "data" / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    rows, thumbs = [], []

    print(f"{'video':45s} {'res':>11s} {'fps':>7s} {'frames':>8s} {'dur(s)':>8s}")
    for p in videos:
        cap = cv2.VideoCapture(str(p))
        if not cap.isOpened():
            print(f"{p.name:45s} NÃO ABRE")
            continue
        fps = cap.get(cv2.CAP_PROP_FPS)
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        dur = n / fps if fps else 0.0
        ok, frame = cap.read()
        cap.release()
        print(f"{p.name:45s} {w}x{h:<5d} {fps:7.2f} {n:8d} {dur:8.1f}")
        rows.append([p.name, w, h, round(fps, 3), n, round(dur, 2)])

        if ok:
            cv2.imwrite(str(frames_dir / f"{p.stem}_f0.jpg"), frame)
            tw = args.thumb_width
            th = int(h * tw / w)
            t = cv2.resize(frame, (tw, th))
            cv2.putText(t, p.stem[:30], (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 3, cv2.LINE_AA)
            cv2.putText(t, p.stem[:30], (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
            thumbs.append(t)

    # CSV
    (ROOT / "reports").mkdir(exist_ok=True)
    with open(ROOT / "reports" / "video_inventory.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["video", "width", "height", "fps", "n_frames", "duration_s"])
        wr.writerows(rows)

    # contact sheet
    if thumbs:
        cell_h = max(t.shape[0] for t in thumbs)
        cell_w = args.thumb_width
        cols = min(args.cols, len(thumbs))
        nrows = (len(thumbs) + cols - 1) // cols
        sheet = np.zeros((nrows * cell_h, cols * cell_w, 3), np.uint8)
        for i, t in enumerate(thumbs):
            r, c = divmod(i, cols)
            sheet[r * cell_h:r * cell_h + t.shape[0], c * cell_w:c * cell_w + t.shape[1]] = t
        cv2.imwrite(str(ROOT / "reports" / "contact_sheet.jpg"), sheet)
        print("\nContact sheet: reports/contact_sheet.jpg")
    print("Inventário: reports/video_inventory.csv")


if __name__ == "__main__":
    main()
