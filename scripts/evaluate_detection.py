"""Tarefa 2 - avaliação do detetor por cenário e escolha da configuração (modelo + tamanho de entrada).

Pré-requisito: frames anotados (scripts/annotate_frames.py).

Uso:
    python scripts/evaluate_detection.py              # avalia todas as configurações candidatas
    python scripts/evaluate_detection.py --pre        # SÓ para testar o script: usa as caixas candidatas
                                                      # não revistas como GT (resultados sem valor)

Procedimento:
1. Cenário de cada vídeo, medido nas anotações:
     - "noite"  se o brilho médio dos frames anotados < 60;
     - senão, pela altura do drone, dada pelo tamanho mediano dos veículos anotados (lado maior da
       caixa / lado menor da imagem): "alto" < 0.08 <= "medio" < 0.14 <= "baixo".
2. Para cada configuração candidata (COCO e DOTA-OBB com vários imgsz; VisDrone se existir
   models/visdrone_s.pt) corre-se o detetor nos frames anotados e calcula-se P, R, F1 (conf >= 0.25)
   e AP50 (todas as deteções com conf >= 0.05), só dentro da ROI.
3. Para cada cenário escolhe-se a configuração com maior F1 nos frames "dev" (todos os frames dev dos
   vídeos do cenário juntos; em caso de empate, maior AP50) -> configs/detection.json (usado por 04_detect.py --model auto).
4. Resultados finais = configuração escolhida nos frames "test" (não usados na escolha).

Resultados:
    reports/detection_eval_all.csv       vídeo x configuração x split (todas as métricas)
    reports/detection_eval_scenarios.csv cenário x configuração (test) -> tabela do relatório
    reports/detection_eval_final.csv     configuração escolhida, por vídeo e por cenário (test)
    configs/detection.json               configuração escolhida por cenário e por vídeo
"""
import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from src.detection import Detector, DetectorConfig, MODELS  # noqa: E402
from src.evaluation import in_polygon, load_annotations, match_frame, summarize  # noqa: E402
from src.scene_config import Scene  # noqa: E402
from src.stabilization import load_homographies, transform_points  # noqa: E402

ANN_DIR = ROOT / "data" / "annotations" / "detection"
CONF_OP, CONF_MIN = 0.25, 0.05
NIGHT_BRIGHTNESS = 60
SIZE_THRESHOLDS = (0.08, 0.14)


def candidates():
    c = [("coco", s) for s in (640, 960, 1280)] + [("dota", s) for s in (480, 640, 960, 1280)]
    if (MODELS / "visdrone_s.pt").exists():
        c += [("visdrone", s) for s in (640, 1024, 1280)]
    return c


def scenario(frames, gts, short_side):
    if np.mean([f.mean() for f in frames]) < NIGHT_BRIGHTNESS:
        return "noite"
    boxes = np.concatenate([g for g in gts if len(g)]) if any(len(g) for g in gts) else np.zeros((0, 4))
    if not len(boxes):
        return "alto"
    rel = np.median(np.maximum(boxes[:, 2] - boxes[:, 0], boxes[:, 3] - boxes[:, 1])) / short_side
    return "alto" if rel < SIZE_THRESHOLDS[0] else "medio" if rel < SIZE_THRESHOLDS[1] else "baixo"


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.3f}" if isinstance(v, float) else v) for k, v in r.items()})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pre", action="store_true", help="usa as caixas candidatas como GT (só para testar)")
    ap.add_argument("--device")
    args = ap.parse_args()
    ann_dir = ANN_DIR / "_pre" if args.pre else ANN_DIR

    # ---- dados: frames anotados, GT, ROI no frame, cenário
    videos = {}
    for c in sorted((ROOT / "configs").glob("video_*.json")):
        scene = Scene.load(c)
        name = Path(scene.video).stem
        ann = load_annotations(ann_dir / f"{name}.csv")
        if not ann:
            continue
        npz = ROOT / "outputs" / "stabilization" / f"{name}.npz"
        Hs = load_homographies(npz) if npz.exists() else None
        cap = cv2.VideoCapture(str(ROOT / scene.video))
        items = []
        for f in sorted(ann):
            cap.set(cv2.CAP_PROP_POS_FRAMES, f)
            ok, img = cap.read()
            if not ok:
                continue
            roi = scene.roi if Hs is None or not Hs["valid"][f] else transform_points(scene.roi, np.linalg.inv(Hs["H"][f]))
            gt = ann[f]["boxes"]
            items.append(dict(frame=f, img=img, gt=gt, split=ann[f]["split"], roi=roi, gt_in=in_polygon(gt, roi)))
        cap.release()
        sc = scenario([it["img"] for it in items], [it["gt"][it["gt_in"]] for it in items], min(scene.width, scene.height))
        videos[name] = dict(items=items, scenario=sc)
        n_gt = sum(int(it["gt_in"].sum()) for it in items)
        print(f"{name}: {len(items)} frames anotados, {n_gt} veículos na ROI, cenário = {sc}")
    if not videos:
        sys.exit("Sem anotações revistas em data/annotations/detection/ (corre scripts/annotate_frames.py).")

    # ---- corre cada configuração
    matches = defaultdict(list)  # (video, model, imgsz, split) -> [FrameMatch]
    for kind, imgsz in candidates():
        det = Detector(DetectorConfig.preset(kind, imgsz=imgsz, conf=CONF_MIN, device=args.device))
        for name, v in videos.items():
            for it in v["items"]:
                d = det([it["img"]])[0]
                m = match_frame(it["gt"], d[:, :5], it["gt_in"], in_polygon(d[:, :4], it["roi"]))
                matches[(name, kind, imgsz, it["split"])].append(m)
        print(f"  {kind}@{imgsz}: feito")

    rows = []
    for (name, kind, imgsz, split), ms in sorted(matches.items()):
        s = summarize(ms, CONF_OP)
        rows.append(dict(video=name, scenario=videos[name]["scenario"], model=kind, imgsz=imgsz, split=split, **s))
    write_csv(ROOT / "reports" / "detection_eval_all.csv", rows)

    # ---- por cenário: agrega frames dos vídeos do cenário
    scen_rows, best = [], {}
    for sc in sorted({v["scenario"] for v in videos.values()}):
        names = [n for n, v in videos.items() if v["scenario"] == sc]
        dev_f1 = {}
        for kind, imgsz in candidates():
            dev = summarize([m for n in names for m in matches[(n, kind, imgsz, "dev")]], CONF_OP)
            test = summarize([m for n in names for m in matches[(n, kind, imgsz, "test")]], CONF_OP)
            dev_f1[(kind, imgsz)] = (dev["f1"], dev["ap50"])  # empate no F1 -> maior AP50
            scen_rows.append(dict(scenario=sc, videos=" ".join(n[-3:] for n in names), model=kind, imgsz=imgsz,
                                  dev_f1=dev["f1"], dev_ap50=dev["ap50"], **{f"test_{k}": v for k, v in test.items()}))
        best[sc] = max(dev_f1, key=dev_f1.get)
    write_csv(ROOT / "reports" / "detection_eval_scenarios.csv", scen_rows)

    # ---- configuração escolhida
    final = []
    for name, v in videos.items():
        kind, imgsz = best[v["scenario"]]
        s = summarize(matches[(name, kind, imgsz, "test")], CONF_OP)
        final.append(dict(level="video", name=name, scenario=v["scenario"], model=kind, imgsz=imgsz, **s))
    for sc, (kind, imgsz) in best.items():
        names = [n for n, v in videos.items() if v["scenario"] == sc]
        s = summarize([m for n in names for m in matches[(n, kind, imgsz, "test")]], CONF_OP)
        final.append(dict(level="scenario", name=sc, scenario=sc, model=kind, imgsz=imgsz, **s))
    allm = [m for n, v in videos.items() for m in matches[(n, *best[v["scenario"]], "test")]]
    final.append(dict(level="all", name="todos", scenario="-", model="-", imgsz="-", **summarize(allm, CONF_OP)))
    write_csv(ROOT / "reports" / "detection_eval_final.csv", final)

    cfg = {"criterio": "maior F1 (conf 0.25, IoU 0.5, dentro da ROI) nos frames dev (empate: maior AP50); avaliado nos frames test",
           "cenarios": {sc: {"model": k, "imgsz": s} for sc, (k, s) in best.items()},
           "videos": {n: {"scenario": v["scenario"], "model": best[v["scenario"]][0], "imgsz": best[v["scenario"]][1]}
                      for n, v in videos.items()}}
    if not args.pre:
        (ROOT / "configs" / "detection.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")

    print("\nConfiguração escolhida (dev) e resultado nos frames test:")
    for r in final:
        print(f"  {r['level']:8s} {r['name']:10s} {r['scenario']:6s} {r['model']}@{r['imgsz']}  "
              f"P={r['precision']:.2f} R={r['recall']:.2f} F1={r['f1']:.2f} AP50={r['ap50']:.2f} (GT={r['n_gt']})")
    if args.pre:
        print("\n(--pre: GT não revisto, resultados só para testar o script; configs/detection.json não foi escrito)")


if __name__ == "__main__":
    main()
