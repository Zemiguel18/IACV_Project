"""Tarefa 2 - fine-tuning de um YOLO11 (pré-treinado em COCO) no VisDrone2019-DET.

Pré-requisito: python scripts/prepare_visdrone.py  (DET)  ou  python scripts/prepare_visdrone.py --vid  (VID)
Usa o DET se existir; senão o VID (ou escolhe com --data det|vid).

Uso:
    python scripts/train_detector.py                         # yolo11s, imgsz 1024, até 60 épocas
    python scripts/train_detector.py --hours 8               # pára ao fim de 8 h (guarda o melhor)
    python scripts/train_detector.py --resume                # retoma um treino interrompido
    python scripts/train_detector.py --model yolo11m.pt --name visdrone_m

Resultado:
    runs/detect/<name>/            curvas, matriz de confusão, métricas por época (results.csv)
    models/<name>.pt               melhores pesos (fora do git)
    reports/detector_<name>_val.txt  mAP no VisDrone-val por classe

Notas sobre as escolhas (para o relatório):
- Treinam-se as 10 classes do VisDrone (não só veículos), para os resultados serem comparáveis
  com a literatura (Zhu et al., TPAMI 2021). Na inferência ficam só os veículos.
- imgsz 1024: os objetos do VisDrone são muito pequenos e reduzir para 640 perde-os.
- Parte-se dos pesos COCO (transfer learning); o "car" do COCO é visto de lado, o do VisDrone de cima.
"""
import argparse
import shutil
from pathlib import Path

from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]
DATA_DET = ROOT / "data" / "visdrone" / "visdrone.yaml"        # VisDrone2019-DET
DATA_VID = ROOT / "data" / "visdrone" / "visdrone_vid.yaml"    # VisDrone2019-VID (1 em cada 5 frames)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="yolo11s.pt", help="pesos iniciais (COCO)")
    ap.add_argument("--name", default="visdrone_s")
    ap.add_argument("--imgsz", type=int, default=1024)
    ap.add_argument("--epochs", type=int, default=60)
    ap.add_argument("--hours", type=float, default=None, help="limite de tempo (sobrepõe-se a --epochs)")
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--device", default=None, help="mps (Mac), 0 (GPU CUDA) ou cpu; default: automático")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--fraction", type=float, default=1.0, help="fração do train a usar (testes rápidos)")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--data", choices=["det", "vid"], help="default: det se existir, senão vid")
    args = ap.parse_args()
    if args.device is None:
        import torch
        args.device = "0" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"
    DATA = {"det": DATA_DET, "vid": DATA_VID}[args.data] if args.data else (DATA_DET if DATA_DET.exists() else DATA_VID)
    print(f"dataset: {DATA.relative_to(ROOT)}")

    run_dir = ROOT / "runs" / "detect" / args.name
    if args.resume:
        model = YOLO(run_dir / "weights" / "last.pt")
        model.train(resume=True)
    else:
        model = YOLO(ROOT / "models" / args.model if (ROOT / "models" / args.model).exists() else args.model)
        kw = dict(time=args.hours) if args.hours else {}
        model.train(data=str(DATA), imgsz=args.imgsz, epochs=args.epochs, batch=args.batch,
                    device=args.device, workers=args.workers, fraction=args.fraction,
                    project=str(ROOT / "runs" / "detect"), name=args.name, exist_ok=True,
                    patience=15, cos_lr=True, close_mosaic=5, plots=True, seed=0, **kw)

    best = run_dir / "weights" / "best.pt"
    (ROOT / "models").mkdir(exist_ok=True)
    shutil.copy(best, ROOT / "models" / f"{args.name}.pt")
    print(f"Pesos: models/{args.name}.pt")

    # avaliação final no VisDrone-val (mAP por classe)
    m = YOLO(best).val(data=str(DATA), imgsz=args.imgsz, batch=args.batch, device=args.device,
                       project=str(ROOT / "runs" / "detect"), name=f"{args.name}_val", exist_ok=True)
    lines = [f"modelo: {args.name}  imgsz: {args.imgsz}  dataset: {DATA.name}",
             f"mAP50-95 (todas): {m.box.map:.4f}   mAP50: {m.box.map50:.4f}", "classe, AP50, AP50-95"]
    for i, c in enumerate(m.ap_class_index):
        lines.append(f"{m.names[int(c)]}, {m.box.ap50[i]:.4f}, {m.box.ap[i]:.4f}")
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / f"detector_{args.name}_val.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
