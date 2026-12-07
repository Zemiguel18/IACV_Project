"""Tarefa 2 - corre o detetor de veículos nos vídeos e guarda as deteções.

Uso:
    python scripts/04_detect.py --all                                  # configuração escolhida por vídeo
    python scripts/04_detect.py configs/video_000.json                 #   (configs/detection.json, ver
                                                                       #    scripts/evaluate_detection.py)
    python scripts/04_detect.py --all --model dota --imgsz 960         # forçar um modelo
    python scripts/04_detect.py --all --model coco                     # baseline COCO
    python scripts/04_detect.py configs/video_002.json --start 0 --end 900 --stride 5   # teste rápido
    python scripts/04_detect.py configs/video_009.json --imgsz 640     # substitui o tamanho de entrada

Com --model auto (default), cada vídeo usa o modelo/imgsz do seu cenário em configs/detection.json
(se o ficheiro ou o vídeo não existir lá: DOTA-OBB, imgsz 960).
Guarda-se tudo com conf >= 0.1 (o ByteTrack da Tarefa 3 usa as deteções de baixa confiança);
para a contagem/avaliação usa-se conf >= 0.25.

Resultado: outputs/detections/<modelo>/<video>.csv (formato em src/detection.py); com auto, a pasta é "auto".
A 1.ª linha guarda os parâmetros usados (modelo, pesos, imgsz, conf, frames).
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from src.detection import Detector, DetectorConfig, detect_video, read_meta, save_detections  # noqa: E402
from src.scene_config import Scene  # noqa: E402
from src.stabilization import load_homographies  # noqa: E402


def find_video(scene):
    v = ROOT / scene.video
    if not v.exists():
        alt = ROOT / "data" / "videos" / Path(scene.video).name
        v = alt if alt.exists() else v
    return v


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("configs", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--model", default="auto", choices=["auto", "visdrone", "coco", "dota"])
    ap.add_argument("--weights", help="substitui os pesos do preset (procura em models/)")
    ap.add_argument("--imgsz", type=int)
    ap.add_argument("--conf", type=float, default=0.1, help="limiar de confiança mínimo guardado (default 0.1)")
    ap.add_argument("--device")
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int)
    ap.add_argument("--stride", type=int, default=1, help="processa 1 em cada N frames")
    ap.add_argument("--tag", help="nome da pasta de saída (default: nome do modelo)")
    ap.add_argument("--force", action="store_true", help="repete vídeos já feitos com a mesma configuração")
    args = ap.parse_args()

    cfgs = sorted((ROOT / "configs").glob("video_*.json")) if args.all else [Path(c) for c in args.configs]
    if not cfgs:
        ap.error("indica configs ou --all")

    auto = {}
    if args.model == "auto" and (ROOT / "configs" / "detection.json").exists():
        auto = json.loads((ROOT / "configs" / "detection.json").read_text())["videos"]
    out_dir = ROOT / "outputs" / "detections" / (args.tag or args.model)
    detectors = {}

    def get_detector(name):
        kind, imgsz = (auto.get(name, {}).get("model", "dota"), auto.get(name, {}).get("imgsz", 960)) \
            if args.model == "auto" else (args.model, None)
        cfg = DetectorConfig.preset(kind, weights=args.weights, imgsz=args.imgsz or imgsz, conf=args.conf,
                                    device=args.device)
        key = (cfg.kind, cfg.weights, cfg.imgsz)
        if key not in detectors:
            detectors[key] = Detector(cfg)
        return detectors[key]

    for c in cfgs:
        scene = Scene.load(c)
        name = Path(scene.video).stem
        npz = ROOT / "outputs" / "stabilization" / f"{name}.npz"
        Hs = load_homographies(npz) if npz.exists() else None
        if Hs is None:
            print(f"  aviso: {npz.name} não existe -> in_roi = -1")
        det = get_detector(name)
        cfg = det.cfg
        old = read_meta(out_dir / f"{name}.csv") if (out_dir / f"{name}.csv").exists() else {}
        same = old and old.get("model") == cfg.kind and old.get("weights") == cfg.weights and \
            old.get("imgsz") == str(cfg.imgsz) and float(old.get("conf", -1)) == cfg.conf and \
            old.get("start") == str(args.start) and old.get("end") == str(args.end or scene.n_frames) and \
            old.get("stride") == str(args.stride)
        if same and not args.force:
            print(f"{name}: já feito com a mesma configuração (usa --force para repetir)")
            continue
        print(f"{name}: modelo={cfg.kind} pesos={cfg.weights} imgsz={cfg.imgsz} conf>={cfg.conf} -> {out_dir.relative_to(ROOT)}")
        t0 = time.time()

        def progress(done, total):
            el = time.time() - t0
            sys.stdout.write(f"\r  {name}: {done}/{total} frames  {done / max(el, 1e-6):5.1f} fr/s  "
                             f"faltam ~{(total - done) / max(done / max(el, 1e-6), 1e-6) / 60:4.1f} min ")
            sys.stdout.flush()

        dets = detect_video(find_video(scene), det, scene, Hs, batch=args.batch, start=args.start,
                            end=args.end, stride=args.stride, progress=progress)
        n_frames = len(range(args.start, args.end or scene.n_frames, args.stride))
        meta = dict(model=cfg.kind, weights=cfg.weights, imgsz=cfg.imgsz, conf=cfg.conf, start=args.start,
                    end=args.end or scene.n_frames, stride=args.stride)
        save_detections(out_dir / f"{name}.csv", dets, meta)
        in_roi = dets[(dets[:, 7] == 1) & (dets[:, 5] >= 0.25)] if len(dets) else dets
        print(f"\r  {name}: {len(dets)} deteções em {n_frames} frames "
              f"({len(dets) / max(n_frames, 1):.1f}/frame, {len(in_roi) / max(n_frames, 1):.1f}/frame na ROI com conf>=0.25, "
              f"conf média {dets[:, 5].mean() if len(dets) else 0:.2f})  {time.time() - t0:.0f}s" + " " * 20)


if __name__ == "__main__":
    main()
