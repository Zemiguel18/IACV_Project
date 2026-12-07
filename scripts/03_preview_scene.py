#!/usr/bin/env python
"""Tarefa 1 - verificar uma configuração de cena desenhada sobre um frame do vídeo.

Uso:
    python scripts/03_preview_scene.py configs/VIDEO.json [--frame 300] [--show]
"""
#	Desenha a configuração guardada sobre um frame do vídeo, para confirmares que está certa.
#python scripts/03_preview_scene.py configs/video_000.json --frame 300
import argparse
import sys
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.scene_config import Scene  # noqa: E402
from src.viz import draw_scene  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("--frame", type=int, default=None, help="default: ref_frame guardado no JSON")
    ap.add_argument("--video", help="substitui o caminho do vídeo guardado no JSON")
    ap.add_argument("--show", action="store_true", help="abre uma janela")
    args = ap.parse_args()

    scene = Scene.load(args.config)
    video = Path(args.video or scene.video)
    if not video.exists():
        alt = ROOT / "data" / "videos" / video.name
        video = alt if alt.exists() else video
    cap = cv2.VideoCapture(str(video))
    if args.frame is None:
        args.frame = scene.ref_frame
    cap.set(cv2.CAP_PROP_POS_FRAMES, args.frame)
    ok, img = cap.read()
    cap.release()
    if not ok:
        sys.exit(f"Não consegui ler o frame {args.frame} de {video}")

    out = draw_scene(img, scene)
    out_dir = ROOT / "outputs" / "scene_previews"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{Path(args.config).stem}_check.png"
    cv2.imwrite(str(out_path), out)

    print(f"Vídeo: {video}  |  {scene.width}x{scene.height} @ {scene.fps:.2f} fps  |  {scene.n_frames} frames "
          f"({scene.n_frames / scene.fps:.1f} s)")
    print(f"Gates: {', '.join(g.name for g in scene.gates)}  |  frame mostrado: {args.frame} (ref_frame = {scene.ref_frame})")
    print(f"Preview guardado em {out_path}")

    if args.show:
        s = min(1400 / out.shape[1], 800 / out.shape[0], 1.0)
        cv2.imshow("preview", cv2.resize(out, None, fx=s, fy=s))
        cv2.waitKey(0)


if __name__ == "__main__":
    main()
