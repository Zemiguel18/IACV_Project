#!/usr/bin/env python
"""Tarefa 1 - tabela de resultados da estabilização (para o relatório).

Lê outputs/stabilization/video_XXX.npz (gerados por scripts/stabilize.py) e, para cada vídeo, mede:
  - deslocamento da câmara ANTES de estabilizar: quanto os pontos da cena (linhas, filas, ROI)
    se afastam da posição no frame de referência (máximo e mediana, nos frames válidos);
  - erro residual DEPOIS de estabilizar: em ~200 frames válidos distribuídos uniformemente,
    o frame já estabilizado é alinhado outra vez com a referência e mede-se o deslocamento máximo
    que essa nova homografia ainda aplica aos pontos da cena (mediana e percentil 95);
  - percentagem de frames inválidos (a partir do ref_frame).

Uso:
    python scripts/stabilization_report.py            # todos os vídeos com .npz
Saída:
    reports/stabilization_results.csv
"""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.scene_config import Scene  # noqa: E402
from src.stabilization import Stabilizer, load_homographies, transform_points  # noqa: E402

N_SAMPLES = 200


def evaluate(stem: str) -> dict:
    scene = Scene.load(ROOT / "configs" / f"{stem}.json")
    video = Path(scene.video)
    if not video.exists():
        video = ROOT / "data" / "videos" / video.name
    d = load_homographies(ROOT / "outputs" / "stabilization" / f"{stem}.npz")
    H, valid = d["H"], d["valid"].astype(bool)
    P = np.array([p for g in scene.gates for p in [*g.entry_line, *g.exit_line, *g.queue_zone]]
                 + list(scene.roi), np.float64)

    span = np.arange(scene.ref_frame, len(H))
    ok = span[valid[span]]
    drift = np.array([np.linalg.norm(transform_points(P, np.linalg.inv(H[t])) - P, axis=1).max() for t in ok])

    cap = cv2.VideoCapture(str(video))
    cap.set(cv2.CAP_PROP_POS_FRAMES, scene.ref_frame)
    _, ref = cap.read()
    st = Stabilizer(ref)
    res = []
    for t in ok[np.linspace(0, len(ok) - 1, min(N_SAMPLES, len(ok))).astype(int)]:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(t))
        ok_read, img = cap.read()
        if not ok_read:
            continue
        m = st.match(st._features(cv2.warpPerspective(img, H[t], (scene.width, scene.height))), st.ref)
        if m.H is not None:
            res.append(np.linalg.norm(transform_points(P, m.H) - P, axis=1).max())
    cap.release()
    res = np.array(res)
    return {
        "video": stem, "width": scene.width, "height": scene.height, "ref_frame": scene.ref_frame,
        "drift_max_px": round(float(drift.max()), 1), "drift_median_px": round(float(np.median(drift)), 1),
        "residual_median_px": round(float(np.median(res)), 2),
        "residual_p95_px": round(float(np.percentile(res, 95)), 2),
        "residual_samples": len(res),
        "invalid_pct": round(100 * float((~valid[span]).mean()), 2),
    }


def main():
    stems = sorted(p.stem for p in (ROOT / "outputs" / "stabilization").glob("*.npz"))
    if not stems:
        sys.exit("Sem resultados: corre primeiro python scripts/stabilize.py --all")
    with ProcessPoolExecutor() as ex:
        rows = list(ex.map(evaluate, stems))
    out = ROOT / "reports" / "stabilization_results.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{'vídeo':10s} {'antes máx/med':>14s} {'depois med/P95':>15s} {'inválidos':>9s}")
    for r in rows:
        print(f"{r['video']:10s} {r['drift_max_px']:6.0f} / {r['drift_median_px']:<5.0f} "
              f"{r['residual_median_px']:6.1f} / {r['residual_p95_px']:<6.1f} {r['invalid_pct']:7.1f}%")
    print(f"-> {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
