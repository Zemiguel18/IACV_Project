"""Tarefa 2 (e 6) - anotação manual de veículos em frames escolhidos, para avaliar a deteção.

1) Preparar (escolhe os frames e gera caixas candidatas, para só ser preciso corrigir):
       python scripts/annotate_frames.py --prepare --all
   - 4 frames por vídeo, espalhados pelo vídeo (15 %, 40 %, 65 %, 90 %), com estabilização válida;
     alternadamente "dev" (escolha da configuração do detetor) e "test" (avaliação final);
   - caixas candidatas = união (NMS) de DOTA-OBB e COCO, conf >= 0.3.
   Guarda em data/annotations/detection/_pre/<video>.csv

2) Rever/corrigir (interativo):
       python scripts/annotate_frames.py --all            # todos os frames ainda não revistos
       python scripts/annotate_frames.py configs/video_007.json --redo
   Rato:  arrastar = nova caixa | clique direito numa caixa = apagar
   Teclas: x = apagar caixa debaixo do rato | u = desfazer | Enter/n = guardar e seguinte
           b = frame anterior | + / - = zoom (no rato) | w a s d = mover | 0 = zoom inicial
           h = esconder caixas | q / Esc = guardar e sair
   Basta anotar os veículos DENTRO da ROI (amarelo); o que está fora é ignorado na avaliação.
   Incluir veículos parados, parcialmente visíveis ou tapados (se se vê pelo menos ~metade).
   Guarda em data/annotations/detection/<video>.csv (só frames revistos).
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from src.evaluation import load_annotations, save_annotations  # noqa: E402
from src.scene_config import Scene  # noqa: E402
from src.stabilization import load_homographies, transform_points  # noqa: E402

ANN_DIR = ROOT / "data" / "annotations" / "detection"
PRE_DIR = ANN_DIR / "_pre"
QUANTILES = [(0.15, "dev"), (0.40, "test"), (0.65, "dev"), (0.90, "test")]
WINDOW = "Anotar veiculos"


def read_frame(video, f):
    cap = cv2.VideoCapture(str(video))
    cap.set(cv2.CAP_PROP_POS_FRAMES, f)
    ok, fr = cap.read()
    cap.release()
    return fr if ok else None


def roi_in_frame(scene, Hs, f):
    if Hs is None or not Hs["valid"][f]:
        return np.asarray(scene.roi, np.float32)
    return transform_points(scene.roi, np.linalg.inv(Hs["H"][f])).astype(np.float32)


# ---------------------------------------------------------------- preparação
def prepare(cfgs):
    from src.detection import Detector, DetectorConfig
    dets = [Detector(DetectorConfig.preset("dota", imgsz=960, conf=0.3)),
            Detector(DetectorConfig.preset("dota", imgsz=480, conf=0.3)),
            Detector(DetectorConfig.preset("coco", imgsz=1280, conf=0.3))]
    for c in cfgs:
        scene = Scene.load(c)
        name = Path(scene.video).stem
        out = PRE_DIR / f"{name}.csv"
        if out.exists():
            print(f"{name}: já preparado")
            continue
        npz = ROOT / "outputs" / "stabilization" / f"{name}.npz"
        Hs = load_homographies(npz) if npz.exists() else None
        video = ROOT / scene.video
        ann = {}
        for q, split in QUANTILES:
            f = int(q * (scene.n_frames - 1))
            # procura à volta um frame com estabilização válida
            for df in [0] + [s * k for k in range(1, 200) for s in (1, -1)]:
                g = min(max(f + df, 0), scene.n_frames - 1)
                if Hs is None or Hs["valid"][g]:
                    f = g
                    break
            # se não houver candidatos, avança de meio em meio segundo (até ~10 % do vídeo) à procura de veículos
            step = max(1, int(scene.fps / 2))
            f0 = f
            for k in range(max(1, int(0.1 * scene.n_frames / step))):
                g = min(f0 + k * step, scene.n_frames - 1)
                if Hs is not None and not Hs["valid"][g]:
                    continue
                fr = read_frame(video, g)
                boxes = np.concatenate([d([fr])[0] for d in dets])
                if len(boxes):
                    f = g
                    break
            else:
                fr = read_frame(video, f)
                boxes = np.concatenate([d([fr])[0] for d in dets])
            if len(boxes):
                keep = cv2.dnn.NMSBoxes([[float(b[0]), float(b[1]), float(b[2] - b[0]), float(b[3] - b[1])] for b in boxes],
                                        boxes[:, 4].tolist(), 0.3, 0.5)
                boxes = boxes[np.array(keep).reshape(-1)][:, :4]
            ann[f] = {"boxes": boxes.reshape(-1, 4), "split": split}
            print(f"{name}: frame {f} ({split}) {len(boxes)} caixas candidatas")
        save_annotations(out, ann)


# ---------------------------------------------------------------- interface
class Annotator:
    def __init__(self, max_w=1400, max_h=860):
        self.max_w, self.max_h = max_w, max_h
        self.drag = None
        self.mouse = (0, 0)
        cv2.namedWindow(WINDOW, cv2.WINDOW_AUTOSIZE)
        cv2.setMouseCallback(WINDOW, self._on_mouse)

    # transformações ecrã <-> imagem
    def _setup_view(self, img):
        h, w = img.shape[:2]
        self.fit = min(self.max_w / w, self.max_h / h)
        self.zoom, self.cx, self.cy = 1.0, w / 2, h / 2

    def _scale(self):
        return self.fit * self.zoom

    def _view_size(self):
        h, w = self.img.shape[:2]
        return int(min(w * self.fit, self.max_w)), int(min(h * self.fit, self.max_h))

    def to_img(self, x, y):
        s = self._scale()
        vw, vh = self._view_size()
        return self.cx + (x - vw / 2) / s, self.cy + (y - vh / 2) / s

    def to_view(self, x, y):
        s = self._scale()
        vw, vh = self._view_size()
        return int((x - self.cx) * s + vw / 2), int((y - self.cy) * s + vh / 2)

    def _box_at(self, x, y):
        X, Y = self.to_img(x, y)
        hit = [i for i, b in enumerate(self.boxes) if b[0] <= X <= b[2] and b[1] <= Y <= b[3]]
        if not hit:
            return None
        return min(hit, key=lambda i: (self.boxes[i][2] - self.boxes[i][0]) * (self.boxes[i][3] - self.boxes[i][1]))

    def _on_mouse(self, event, x, y, flags, param):
        self.mouse = (x, y)
        if event == cv2.EVENT_LBUTTONDOWN:
            self.drag = (x, y, x, y)
        elif event == cv2.EVENT_MOUSEMOVE and self.drag:
            self.drag = (self.drag[0], self.drag[1], x, y)
        elif event == cv2.EVENT_LBUTTONUP and self.drag:
            x0, y0, x1, y1 = self.drag
            self.drag = None
            if abs(x1 - x0) > 3 and abs(y1 - y0) > 3:
                a, b = self.to_img(min(x0, x1), min(y0, y1)), self.to_img(max(x0, x1), max(y0, y1))
                self.history.append(self.boxes.copy())
                self.boxes.append([a[0], a[1], b[0], b[1]])
        elif event == cv2.EVENT_RBUTTONDOWN:
            self._delete_at(x, y)

    def _delete_at(self, x, y):
        i = self._box_at(x, y)
        if i is not None:
            self.history.append(self.boxes.copy())
            self.boxes.pop(i)

    def _render(self, header):
        s = self._scale()
        vw, vh = self._view_size()
        M = np.array([[s, 0, vw / 2 - self.cx * s], [0, s, vh / 2 - self.cy * s]], np.float32)
        view = cv2.warpAffine(self.img, M, (vw, vh), flags=cv2.INTER_LINEAR)
        roi = np.array([self.to_view(*p) for p in self.roi], np.int32).reshape(-1, 1, 2)
        cv2.polylines(view, [roi], True, (0, 255, 255), 2)
        if self.show_boxes:
            hover = self._box_at(*self.mouse)
            for i, b in enumerate(self.boxes):
                p, q = self.to_view(b[0], b[1]), self.to_view(b[2], b[3])
                cv2.rectangle(view, p, q, (0, 0, 255) if i == hover else (0, 255, 0), 2 if i == hover else 1)
        if self.drag:
            cv2.rectangle(view, self.drag[:2], self.drag[2:], (255, 0, 255), 1)
        cv2.rectangle(view, (0, 0), (vw, 46), (0, 0, 0), -1)
        cv2.putText(view, header, (8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        cv2.putText(view, "arrastar=caixa  dir./x=apagar  u=desfazer  Enter=seguinte  b=anterior  +/-=zoom  wasd=mover  "
                    "0=reset  h=esconder  q=sair", (8, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (190, 190, 190), 1, cv2.LINE_AA)
        cv2.imshow(WINDOW, view)

    def edit(self, img, boxes, roi, header):
        """Devolve (caixas, ação) com ação em {'next', 'prev', 'quit'}."""
        self.img, self.roi = img, roi
        self.boxes = [list(map(float, b)) for b in boxes]
        self.history, self.show_boxes, self.drag = [], True, None
        self._setup_view(img)
        while True:
            self._render(f"{header} | {len(self.boxes)} caixas | zoom {self.zoom:.1f}x")
            k = cv2.waitKey(20) & 0xFF
            if k == 255:
                if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                    return self.boxes, "quit"
                continue
            step = 80 / self._scale()
            if k in (13, 10, ord("n")):
                return self.boxes, "next"
            if k == ord("b"):
                return self.boxes, "prev"
            if k in (ord("q"), 27):
                return self.boxes, "quit"
            if k in (ord("x"), 8, 127):
                self._delete_at(*self.mouse)
            elif k == ord("u") and self.history:
                self.boxes = self.history.pop()
            elif k in (ord("+"), ord("=")):
                X, Y = self.to_img(*self.mouse)
                self.zoom = min(self.zoom * 1.5, 12)
                self.cx, self.cy = X, Y
            elif k == ord("-"):
                self.zoom = max(self.zoom / 1.5, 1.0)
                if self.zoom == 1.0:
                    self.cx, self.cy = img.shape[1] / 2, img.shape[0] / 2
            elif k == ord("0"):
                self._setup_view(img)
            elif k == ord("w"):
                self.cy -= step
            elif k == ord("s"):
                self.cy += step
            elif k == ord("a"):
                self.cx -= step
            elif k == ord("d"):
                self.cx += step
            elif k == ord("h"):
                self.show_boxes = not self.show_boxes


def annotate(cfgs, redo=False):
    items = []  # (scene, name, frame, split)
    for c in cfgs:
        scene = Scene.load(c)
        name = Path(scene.video).stem
        pre = load_annotations(PRE_DIR / f"{name}.csv")
        if not pre:
            print(f"{name}: sem frames preparados (corre --prepare primeiro)")
            continue
        done = load_annotations(ANN_DIR / f"{name}.csv")
        for f in sorted(pre):
            if redo or f not in done:
                items.append((scene, name, f, pre[f]["split"]))
    total = len(items)
    if not total:
        print("Nada por rever.")
        return
    ui = Annotator()
    i = 0
    while 0 <= i < total:
        scene, name, f, split = items[i]
        pre = load_annotations(PRE_DIR / f"{name}.csv")
        done = load_annotations(ANN_DIR / f"{name}.csv")
        boxes = done[f]["boxes"] if f in done else pre[f]["boxes"]
        npz = ROOT / "outputs" / "stabilization" / f"{name}.npz"
        Hs = load_homographies(npz) if npz.exists() else None
        img = read_frame(ROOT / scene.video, f)
        header = f"{name}  frame {f} ({split})  [{i + 1}/{total}]" + ("  (ja revisto)" if f in done else "")
        new, action = ui.edit(img, boxes, roi_in_frame(scene, Hs, f), header)
        if action in ("next", "prev") or (action == "quit" and f in done):
            done[f] = {"boxes": np.array(new, np.float32).reshape(-1, 4), "split": split}
            save_annotations(ANN_DIR / f"{name}.csv", done)
        if action == "quit":
            break
        i += 1 if action == "next" else -1
        i = max(i, 0)
    cv2.destroyAllWindows()
    print("Guardado em", ANN_DIR.relative_to(ROOT))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("configs", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--prepare", action="store_true", help="escolhe frames e gera caixas candidatas")
    ap.add_argument("--redo", action="store_true", help="volta a mostrar frames já revistos")
    args = ap.parse_args()
    cfgs = sorted((ROOT / "configs").glob("video_*.json")) if args.all else [Path(c) for c in args.configs]
    if not cfgs:
        ap.error("indica configs ou --all")
    if args.prepare:
        prepare(cfgs)
    else:
        annotate(cfgs, args.redo)


if __name__ == "__main__":
    main()
