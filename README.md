# Roundabout traffic analytics (drone footage)

Projeto final IAVC 2026/27 - deteção, tracking e analytics de tráfego numa rotunda.

O que foi feito em cada tarefa, os resultados e o texto para o relatório estão em
[relatorio_tarefas.md](relatorio_tarefas.md).

| Tarefa | Estado |
|---|---|
| 1 - Análise dos vídeos e configuração da cena (inclui estabilização) | ✅ concluída |
| 2 - Deteção de veículos | ⏳ por fazer |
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

## Convenções
- Coordenadas em pixels do frame de referência (`ref_frame`), origem no canto superior esquerdo,
  x para a direita, y para baixo. As posições de cada frame são convertidas para este referencial
  com as homografias de `outputs/stabilization/` (`src/stabilization.py: transform_points`).
- Frames marcados como inválidos no `.npz` (alinhamento falhado ou rotunda fora da imagem) devem ser ignorados.
- Tempo em segundos = frame / fps (o fps é guardado no JSON de cada cena).
