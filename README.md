# Roundabout traffic analytics (drone footage)

Projeto final IAVC 2026/27 - deteção, tracking e analytics de tráfego numa rotunda.

## Setup (Windows / PowerShell)
```
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Tarefa 1 - configuração da cena
1. Colocar os vídeos em `data/videos/`
2. Inventário dos vídeos (FPS, resolução, 1.º frame, contact sheet):
   `python scripts/01_inspect_videos.py`
3. Definir ROI + gates (interativo), um por rotunda/vídeo:
   `python scripts/02_configure_scene.py data/videos/VIDEO.mp4 --gates T B L R`
4. Verificar o resultado:
   `python scripts/03_preview_scene.py configs/VIDEO.json`

## Convenções
- Coordenadas em pixels, origem no canto superior esquerdo, x para a direita, y para baixo.
- Tempo em segundos = frame / fps (o fps é guardado no JSON de cada cena).
