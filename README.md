# Roundabout traffic analytics (drone footage)

Projeto final IAVC 2026/27 - deteção, tracking e analytics de tráfego numa rotunda.

O que foi feito em cada tarefa, os resultados e o texto para o relatório estão em
[relatorio_tarefas.md](relatorio_tarefas.md).

| Tarefa | Estado |
|---|---|
| 1 - Análise dos vídeos e configuração da cena (inclui estabilização) | ✅ concluída |
| 2 - Deteção de veículos | ✅ concluída |
| 3 - Tracking multi-objeto (MOT) | ⏳ por fazer |
| 4 - Análise de trajetórias e gates | ⏳ por fazer |
| 5 - Analytics de tráfego | ⏳ por fazer |
| 6 - Avaliação de desempenho | ⏳ por fazer |
| 7 - Integração e demonstração | ⏳ por fazer |

## Setup
macOS / Linux:
```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```
Windows (PowerShell):
```
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Depois de clonar / fazer pull (o que não está no git)
O git só guarda código, configs (`configs/*.json`), relatórios (`reports/`) e as homografias da
estabilização (`outputs/stabilization/*.npz`). Vídeos, frames e imagens de verificação ficam de fora
(ver `.gitignore`) e cada um tem de os obter/gerar localmente:

1. **Vídeos** (obrigatório): descarregar da pasta SharePoint do enunciado para `data/videos/`, com os nomes
   `video_000.mp4` … `video_013.mp4` (os nomes têm de bater com o campo `"video"` de cada `configs/*.json`).
2. **Ambiente**: criar o `.venv` e instalar o `requirements.txt` (ver Setup).
3. **Frames + inventário** (opcional, para ver os vídeos): `python scripts/01_inspect_videos.py`
   → `data/frames/`, `reports/video_inventory.csv`, `reports/contact_sheet.jpg`.
4. **Imagens da cena** (opcional, para ver as configs): para cada vídeo
   `python scripts/03_preview_scene.py configs/video_XXX.json` → `outputs/scene_previews/video_XXX_check.png`.
5. **Estabilização**: **não é preciso correr** — os `.npz` já vêm no git. Só se uma config mudar
   (ou para gerar as imagens `outputs/stabilization/*_check.jpg`) é que se corre
   `python scripts/stabilize.py configs/video_XXX.json` (demora vários minutos por vídeo).
6. **Modelo VisDrone** (`models/visdrone_s.pt`, ~19 MB): **é preciso para a deteção** e não está no git.
   Pedir o ficheiro ao grupo e pô-lo em `models/` (ou treiná-lo de novo, ~4 h: ver Tarefa 2).
7. **Deteções** (Tarefa 2): não estão no git; correr `python scripts/04_detect.py --all` (~1h30).
8. **VisDrone** (só para treinar de novo): descarregar o VisDrone2019-VID para `data/visdrone/`.
9. **Pesos de modelos** (`*.pt`): não vão para o git; o Ultralytics descarrega os pré-treinados
   (COCO e DOTA) automaticamente, e o treinado por nós (`visdrone_s.pt`) é partilhado à parte.

**Resumo — comandos a correr depois de clonar** (com os vídeos em `data/videos/` e o
`visdrone_s.pt` em `models/`):
```
source .venv/bin/activate                 # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/04_detect.py --all         # deteções da Tarefa 2 (~1h30 num Mac M5)
python scripts/05_visualize_detections.py configs/video_000.json   # (opcional) mosaico para verificar
```
A GPU é escolhida automaticamente (CUDA → `0`, Mac → `mps`, senão `cpu`; em CPU a deteção é muito
mais lenta). Para forçar: `--device cpu`. Não é preciso correr a estabilização nem a avaliação: os resultados
(`.npz`, `configs/detection.json`, `reports/`) já vêm no git.

Regra para o que se commita: tudo o que for pequeno e caro de gerar (configs, `.npz`, CSV de resultados) vai para
o git; vídeos, imagens e pesos não.

## Tarefa 1 - configuração da cena e estabilização
1. Colocar os vídeos em `data/videos/`.
2. Inventário dos vídeos (FPS, resolução, 1.º frame, contact sheet):
   `python scripts/01_inspect_videos.py`
3. Definir ROI + gates (interativo), um por vídeo, sobre o frame de referência escolhido:
   `python scripts/02_configure_scene.py data/videos/VIDEO.mp4 --gates T B L R --frame N`
   - os gates são renomeados automaticamente pela direção (N, NE, E, ...); `--keep-names` mantém os nomes dados;
   - a ROI é alargada para conter todas as linhas e filas;
   - o frame usado fica guardado no JSON como `ref_frame`.
4. Verificar o resultado (por omissão mostra o `ref_frame`):
   `python scripts/03_preview_scene.py configs/VIDEO.json`
5. Estabilização (homografia de cada frame para o `ref_frame`):
   `python scripts/stabilize.py --all` (ou `python scripts/stabilize.py configs/VIDEO.json`)
   → `outputs/stabilization/VIDEO.npz` (+ `VIDEO_check.jpg` para verificação visual)
6. Métricas da estabilização (deslocamento antes, erro residual depois, % frames inválidos):
   `python scripts/stabilization_report.py` → `reports/stabilization_results.csv`

## Tarefa 2 - deteção de veículos
Detetor escolhido por cenário (altura do drone) em `configs/detection.json`:
- vídeos filmados do alto: YOLO11m-OBB pré-treinado em DOTA, a 960 px (descarregado automaticamente para `models/`);
- restantes (médio, baixo, noite): o nosso YOLO11s afinado no VisDrone, `models/visdrone_s.pt` (partilhado à parte).
1. Deteção em todos os frames (~1h30; não vai para o git):
   `python scripts/04_detect.py --all` → `outputs/detections/auto/VIDEO.csv` (`frame,x1,y1,x2,y2,conf,cls,in_roi`)
2. Figuras: `python scripts/05_visualize_detections.py configs/VIDEO.json` (mosaico) ou `... --video --end 900` (vídeo)
3. Avaliação (usa as anotações em `data/annotations/detection/`, que estão no git):
   `python scripts/evaluate_detection.py` → `reports/detection_eval_*.csv` + `configs/detection.json`
   (para anotar mais frames: `python scripts/annotate_frames.py --prepare --all` e depois `python scripts/annotate_frames.py --all`)
4. Treino no VisDrone (só se for preciso refazer `models/visdrone_s.pt`; VID extraído em `data/visdrone/`):
   `python scripts/prepare_visdrone.py --vid` e depois
   `caffeinate -ims python scripts/train_detector.py --hours 8 --batch 4 --workers 2` (~4 h num Mac M5 de 16 GB;
   com batch 8 a memória esgota-se) → `models/visdrone_s.pt` + `reports/detector_visdrone_s_val.txt`.
   Depois correr de novo a avaliação (3.) e a deteção (1.).

## Convenções
- Coordenadas em pixels do frame de referência (`ref_frame`), origem no canto superior esquerdo,
  x para a direita, y para baixo. As posições de cada frame são convertidas para este referencial
  com as homografias de `outputs/stabilization/` (`src/stabilization.py: transform_points`).
- Frames marcados como inválidos no `.npz` (alinhamento falhado ou rotunda fora da imagem) devem ser ignorados.
- Tempo em segundos = frame / fps (o fps é guardado no JSON de cada cena).
