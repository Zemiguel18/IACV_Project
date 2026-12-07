#!/usr/bin/env python
"""Tarefa 1 - compensa o movimento do drone, alinhando cada frame com o frame de referência
onde a cena foi desenhada (ref_frame no JSON).

Uso:
    python scripts/stabilize.py configs/video_000.json
    python scripts/stabilize.py --all                     # todas as configs em configs/
    python scripts/stabilize.py configs/video_006.json --max-frames 3000   # teste rápido

Gera, por vídeo:
    outputs/stabilization/video_XXX.npz        H[t] (frame t -> referência), valid, inliers, method
    outputs/stabilization/video_XXX_check.jpg  alguns momentos do vídeo: em cima o frame original com a
                                               cena por cima (desalinha quando o drone se mexe);
                                               em baixo o frame estabilizado (deve bater certo)
e imprime o deslocamento da câmara (antes) e o erro que sobra depois de estabilizar.
"""
import argparse
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.scene_config import Scene  # noqa: E402
from src.stabilization import (Stabilizer, compute_homographies, save_homographies,  # noqa: E402
                               scene_visible, transform_points)
from src.viz import draw_scene  # noqa: E402

OUT = ROOT / "outputs" / "stabilization"


def scene_points(scene):
    pts = [p for g in scene.gates for p in [*g.entry_line, *g.exit_line, *g.queue_zone]]
    return np.array(pts + list(scene.roi), dtype=np.float64)


def read(cap, f):
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(f))
    ok, img = cap.read()
    return img if ok else None


def run(config, max_frames=None):
    scene = Scene.load(config)
    video = Path(scene.video)
    if not video.exists():
        video = ROOT / "data" / "videos" / video.name
    stem = Path(config).stem
    t0 = time.time()
    print(f"\n== {stem}  (ref_frame = {scene.ref_frame}, {scene.n_frames} frames)")
    Hs, valid, inl, method = compute_homographies(
        video, scene.ref_frame, max_frames,
        progress=lambda t, n: print(f"   {t}/{n}", end="\r", flush=True))
    n = len(Hs)
    # frames alinhados mas em que as linhas dos gates saem do enquadramento também são inválidos
    gate_pts = np.array([p for g in scene.gates for p in [*g.entry_line, *g.exit_line]], np.float64)
    for t in np.where(valid)[0]:
        if not scene_visible(gate_pts, Hs[t], scene.width, scene.height):
            valid[t], method[t] = False, -1
    save_homographies(OUT / f"{stem}.npz", Hs, valid, inl, method, scene.ref_frame, video)

    # deslocamento da câmara: onde estão os pontos da cena em cada frame vs. na referência
    P = scene_points(scene)
    drift = np.array([np.linalg.norm(transform_points(P, np.linalg.inv(H)) - P, axis=1).max() for H in Hs])
    span = np.arange(scene.ref_frame, n)          # frames antes da referência podem ser título/preto
    ok = span[valid[span]]
    direct, chained, failed = ((method[span] == k).mean() for k in (0, 1, -1))
    print(f"   {n} frames em {time.time() - t0:.0f}s | diretos {direct:.1%}, encadeados {chained:.1%}, "
          f"inválidos {failed:.1%} (a partir do ref_frame)")
    bad = span[~valid[span]]
    if len(bad):
        runs = np.split(bad, np.where(np.diff(bad) > 1)[0] + 1)
        desc = ", ".join(f"{r[0]}-{r[-1]}" for r in runs[:6]) + (" ..." if len(runs) > 6 else "")
        print(f"   frames inválidos (ignorar nas Tarefas 4-5): {desc}")
    worst = int(ok[drift[ok].argmax()])
    print(f"   movimento da câmara (antes): máx {drift[ok].max():.0f}px no frame {worst}, "
          f"mediana {np.median(drift[ok]):.0f}px")

    # verificação: alguns momentos, original vs. estabilizado, e erro residual medido de novo
    cap = cv2.VideoCapture(str(video))
    st = Stabilizer(read(cap, scene.ref_frame))
    frames = sorted({int(ok[int((len(ok) - 1) * f)]) for f in (0.33, 0.66, 0.98)} | {worst})
    top, bottom, resid = [], [], []
    for f in frames:
        img = read(cap, f)
        if img is None:
            continue
        warped = cv2.warpPerspective(img, Hs[f], (scene.width, scene.height))
        m = st.match(st._features(warped), st.ref)
        r = np.linalg.norm(transform_points(P, m.H) - P, axis=1).max() if m.H is not None else np.nan
        resid.append(r)
        for lst, im, txt in ((top, img, f"f{f} original: {drift[f]:.0f}px"),
                             (bottom, warped, f"f{f} estabilizado: {r:.0f}px")):
            im = draw_scene(im, scene)
            s = 420 / im.shape[0]
            im = cv2.resize(im, None, fx=s, fy=s)
            cv2.rectangle(im, (0, 0), (im.shape[1], 30), (0, 0, 0), -1)
            cv2.putText(im, txt, (6, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
            lst.append(im)
    cap.release()
    cv2.imwrite(str(OUT / f"{stem}_check.jpg"), np.vstack([np.hstack(top), np.hstack(bottom)]))
    print(f"   erro depois de estabilizar (frames de verificação): máx {np.nanmax(resid):.1f}px")
    print(f"   -> outputs/stabilization/{stem}.npz  e  {stem}_check.jpg")
    return drift[ok].max(), np.nanmax(resid), failed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("configs", nargs="*")
    ap.add_argument("--all", action="store_true", help="processa todas as configs em configs/")
    ap.add_argument("--max-frames", type=int, help="processa só os primeiros N frames (teste)")
    args = ap.parse_args()
    configs = sorted((ROOT / "configs").glob("*.json")) if args.all else args.configs
    if not configs:
        ap.error("indica uma config ou usa --all")
    rows = [(Path(c).stem, *run(c, args.max_frames)) for c in configs]
    if len(rows) > 1:
        print("\nvídeo       antes(px)  depois(px)  inválidos")
        for stem, before, after, failed in rows:
            print(f"{stem:10s} {before:9.0f} {after:11.1f} {failed:9.1%}")


if __name__ == "__main__":
    main()
