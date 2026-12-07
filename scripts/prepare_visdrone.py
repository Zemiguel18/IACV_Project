"""Tarefa 2 - descarrega o VisDrone2019-DET e converte-o para o formato YOLO.

Uso:
    python scripts/prepare_visdrone.py            # train + val + test-dev (~2 GB)
    python scripts/prepare_visdrone.py --no-test  # só train + val

Se os ficheiros já estiverem em data/visdrone/ (descarregados à mão do site do VisDrone), usa-os:
    data/visdrone/VisDrone2019-DET-train.zip   ou a pasta  data/visdrone/VisDrone2019-DET-train/
    (idem para -val e -test-dev). Só descarrega o que faltar.

Alternativa: VisDrone2019-VID (sequências de vídeo anotadas, já extraídas em data/visdrone/):
    python scripts/prepare_visdrone.py --vid --stride 5
    -> data/visdrone/vid_yolo/{images,labels}/{train,val} + data/visdrone/visdrone_vid.yaml

Resultado (data/visdrone/, fora do git):
    images/{train,val,test}/*.jpg
    labels/{train,val,test}/*.txt   (cls cx cy w h, normalizados)
    visdrone.yaml                   (ficheiro de dataset para o Ultralytics)

Formato original VisDrone (1 linha por objeto):
    x, y, w, h, score, categoria, truncation, occlusion
    score = 0 -> região ignorada; categoria 0 = "ignored", 11 = "others" (descartadas)
    categorias 1..10 -> classes YOLO 0..9 (ver NAMES).
"""
import argparse
import os
import shutil
import sys
import zipfile
from pathlib import Path
from urllib.request import urlretrieve

import cv2

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "visdrone"
BASE_URL = "https://github.com/ultralytics/assets/releases/download/v0.0.0"
SPLITS = {"train": "VisDrone2019-DET-train", "val": "VisDrone2019-DET-val", "test": "VisDrone2019-DET-test-dev"}
NAMES = ["pedestrian", "people", "bicycle", "car", "van", "truck", "tricycle", "awning-tricycle", "bus", "motor"]


def _progress(block, bsize, total):
    if total > 0:
        sys.stdout.write(f"\r  {min(block * bsize, total) / 1e6:7.1f} / {total / 1e6:.1f} MB")
        sys.stdout.flush()


def download(name):
    zpath = OUT / f"{name}.zip"
    if not zpath.exists():
        print(f"A descarregar {name}.zip")
        tmp = OUT / f"{name}.zip.part"
        urlretrieve(f"{BASE_URL}/{name}.zip", tmp, _progress)
        tmp.rename(zpath)
        print()
    return zpath


def convert(split, name):
    img_dir, lbl_dir = OUT / "images" / split, OUT / "labels" / split
    if lbl_dir.exists() and any(lbl_dir.iterdir()):
        print(f"{split}: já convertido")
        return
    src = OUT / name
    if not (src / "annotations").exists():  # aceita a pasta já extraída à mão
        zpath = download(name)
        print(f"{split}: a extrair")
        with zipfile.ZipFile(zpath) as z:
            z.extractall(OUT)
    img_dir.mkdir(parents=True, exist_ok=True)
    lbl_dir.mkdir(parents=True, exist_ok=True)
    for img in (src / "images").glob("*.jpg"):
        img.rename(img_dir / img.name)

    n_obj = 0
    for ann in sorted((src / "annotations").glob("*.txt")):
        h, w = cv2.imread(str(img_dir / ann.with_suffix(".jpg").name)).shape[:2]
        lines = []
        for row in ann.read_text().strip().splitlines():
            v = row.strip().rstrip(",").split(",")
            if len(v) < 6 or v[4] == "0":  # região ignorada
                continue
            cat = int(v[5])
            if not 1 <= cat <= 10:  # 0 = ignored, 11 = others
                continue
            x, y, bw, bh = map(int, v[:4])
            if bw <= 0 or bh <= 0:
                continue
            lines.append(f"{cat - 1} {(x + bw / 2) / w:.6f} {(y + bh / 2) / h:.6f} {bw / w:.6f} {bh / h:.6f}\n")
        (lbl_dir / ann.name).write_text("".join(lines))
        n_obj += len(lines)
    shutil.rmtree(src)
    print(f"{split}: {len(list(img_dir.glob('*.jpg')))} imagens, {n_obj} objetos")


# ---------------------------------------------------------------- VisDrone-VID (sequências)
VID_SPLITS = {"train": "VisDrone2019-VID-train", "val": "VisDrone2019-VID-val"}


def convert_vid(split, name, stride):
    """VID -> YOLO, 1 frame em cada `stride` (frames seguidos são quase iguais).
    Anotação VID (MOT): frame, id, x, y, w, h, score, categoria, truncation, occlusion.
    As imagens são ligadas por hardlink (não ocupam espaço extra)."""
    src = OUT / name
    img_dir, lbl_dir = OUT / "vid_yolo" / "images" / split, OUT / "vid_yolo" / "labels" / split
    if lbl_dir.exists() and any(lbl_dir.iterdir()):
        print(f"VID {split}: já convertido")
        return
    img_dir.mkdir(parents=True, exist_ok=True)
    lbl_dir.mkdir(parents=True, exist_ok=True)
    n_img = n_obj = 0
    for ann in sorted((src / "annotations").glob("*.txt")):
        seq = ann.stem
        frames = sorted((src / "sequences" / seq).glob("*.jpg"))
        if not frames:
            continue
        h, w = cv2.imread(str(frames[0])).shape[:2]
        per_frame = {}
        for row in ann.read_text().strip().splitlines():
            v = row.strip().rstrip(",").split(",")
            if len(v) < 8 or v[6] == "0":
                continue
            cat = int(v[7])
            if not 1 <= cat <= 10:
                continue
            x, y, bw, bh = map(int, v[2:6])
            if bw > 0 and bh > 0:
                per_frame.setdefault(int(v[0]), []).append(
                    f"{cat - 1} {(x + bw / 2) / w:.6f} {(y + bh / 2) / h:.6f} {bw / w:.6f} {bh / h:.6f}\n")
        for img in frames[::stride]:
            fi = int(img.stem)
            dst = img_dir / f"{seq}_{img.name}"
            if not dst.exists():
                try:
                    os.link(img, dst)
                except OSError:
                    shutil.copy(img, dst)
            lines = per_frame.get(fi, [])
            (lbl_dir / f"{seq}_{img.stem}.txt").write_text("".join(lines))
            n_img += 1
            n_obj += len(lines)
    print(f"VID {split}: {n_img} imagens, {n_obj} objetos (1 em cada {stride} frames)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-test", action="store_true", help="não descarrega o test-dev")
    ap.add_argument("--delete-zips", action="store_true", help="apaga os .zip depois de convertidos")
    ap.add_argument("--vid", action="store_true",
                    help="usa o VisDrone2019-VID (sequências já extraídas em data/visdrone/) em vez do DET")
    ap.add_argument("--stride", type=int, default=5, help="VID: 1 frame em cada N (default 5)")
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    if args.vid:
        for split, name in VID_SPLITS.items():
            convert_vid(split, name, args.stride if split == "train" else max(args.stride, 5))
        root = OUT / "vid_yolo"
        yaml = [f'path: "{root}"', "train: images/train", "val: images/val", "names:"]
        yaml += [f"  {i}: {n}" for i, n in enumerate(NAMES)]
        (OUT / "visdrone_vid.yaml").write_text("\n".join(yaml) + "\n")
        print(f"Dataset pronto: {OUT / 'visdrone_vid.yaml'}")
        return
    splits = {k: v for k, v in SPLITS.items() if not (args.no_test and k == "test")}
    for split, name in splits.items():
        convert(split, name)
        if args.delete_zips:
            (OUT / f"{name}.zip").unlink(missing_ok=True)

    yaml = [f'path: "{OUT}"', "train: images/train", "val: images/val"]
    if "test" in splits:
        yaml.append("test: images/test")
    yaml.append("names:")
    yaml += [f"  {i}: {n}" for i, n in enumerate(NAMES)]
    (OUT / "visdrone.yaml").write_text("\n".join(yaml) + "\n")
    print(f"Dataset pronto: {OUT / 'visdrone.yaml'}")


if __name__ == "__main__":
    main()
