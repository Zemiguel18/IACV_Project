# Guia de Trabalho — Analytics de Tráfego numa Rotunda (filmagens de drone)

> Documento de apoio interno ao grupo. Estado do projeto a 7 de dezembro de 2026 (Tarefas 1 e 2 concluídas; próxima: Tarefa 3).
> Prazo de entrega: **10 de janeiro de 2027, 23h59**, via InforEstudante.

---

## 1. Resumo do Enunciado

### 1.1 Objetivo

Desenvolver um **protótipo** que, a partir de vídeos de drone de uma rotunda, **deteta e segue veículos** e produz três tipos de informação sobre o tráfego:

1. **Contagens**: número de veículos que **entram** e que **saem** por cada gate (acesso) da rotunda.
2. **Trajetórias**: o percurso de cada veículo dentro da rotunda, com o **gate de entrada**, o **gate de saída** e o **tempo de travessia**.
3. **Tempo médio de espera**: quanto tempo, em média, os veículos esperam para entrar em cada gate.

O trabalho serve também para consolidar o estudo de artigos sobre *tracking* (VOT/MOT). A figura do enunciado mostra o resultado esperado: ROI desenhada, caixas com ID por veículo, rasto da trajetória e uma **matriz origem–destino** (gates T, B, L, R, C) sobreposta ao vídeo.

### 1.2 Tarefas obrigatórias

| # | Tarefa | O que é pedido | Resultado esperado |
|---|--------|----------------|--------------------|
| 1 | Análise do vídeo e configuração da cena | Inspecionar os vídeos; definir a ROI da rotunda; identificar os gates de entrada/saída e definir linhas ou regiões virtuais; fixar o sistema de coordenadas e o FPS | Representação da cena configurada |
| 2 | Deteção de veículos | Implementar ou integrar um detetor adequado a imagens de drone; obter *bounding boxes* em cada frame; **avaliar o desempenho em diferentes cenários**; visualizar as deteções | Deteções por frame para o tracker |
| 3 | Tracking multi-objeto (MOT) | Associar deteções entre frames; IDs persistentes; tratar deteções falhadas, oclusões e trocas de identidade; visualizar caixas, IDs e histórico de trajetória | Tracks (ID + sequência temporal de posições) |
| 4 | Análise de trajetórias e gates | Detetar quando um veículo entra/sai pelos gates; associar a cada veículo o gate de entrada e de saída; estimar o tempo de travessia (frames ou segundos); **identificar trajetórias incompletas e gates indeterminados** | Representação estruturada das "viagens" |
| 5 | Analytics de tráfego | Contagens por gate; trajetórias com gates; tempo de travessia; tempo médio de espera por gate; **definir um critério operacional de tempo de espera** (ex.: do momento em que entra na fila até começar a entrar na rotunda) | Estatísticas pedidas no objetivo |
| 6 | Avaliação de desempenho | Definir um procedimento de avaliação; escolher sequências representativas e **anotar manualmente**; métricas quantitativas para deteção e tracking; avaliar contagens, atribuição de gates, tempos de travessia e de espera; discutir falhas e limitações | Avaliação quantitativa e qualitativa |
| 7 | Integração e demonstração | Juntar tudo num pipeline coerente; demonstrar nos vídeos fornecidos; gerar visualizações de deteções, trajetórias e analytics | Protótipo funcional |

### 1.3 Recursos indicados

- **Vídeos**: pasta SharePoint indicada no enunciado (cvprojlab, ISR-UC).
- **Artigo central**: *Detection and Tracking Meet Drones Challenge* (Zhu et al., TPAMI 2021, arXiv 2001.06303). O enunciado pede atenção especial à parte de MOT.
- **Dataset de referência**: VisDrone (podem ser usados outros datasets públicos).
- **Artigos de tracking sugeridos**: FairMOT, MOTR, **ByteTrack**, CenterTrack, DeepSORT e YOLO11-JDE. Convém citá-los e compará-los no relatório.

### 1.4 Entrega

Um ZIP chamado **`Apelidos_Assign#4.zip`** (apelidos dos membros do grupo) com:

1. **Relatório**: arquitetura do sistema, métodos adotados, detalhes de implementação, procedimentos de treino/teste (se aplicável), avaliação de desempenho e limitações.
2. **ZIP com o código-fonte** e os ficheiros de configuração necessários.
3. **Instruções de execução**: dependências e vídeos/sequências usados na avaliação.

---

## 2. O que está feito

**Tarefas 1 e 2 concluídas.** O texto para o relatório, as tabelas de resultados e a origem de cada número estão em `relatorio_tarefas.md`.

### 2.1 Estrutura do projeto

```
IACV_Project/
├── MiniProj.pdf              # enunciado (excluído do git)
├── README.md                 # setup (macOS/Linux + Windows), estado das tarefas, comandos da Tarefa 1, convenções
├── relatorio_tarefas.md      # o que foi feito em cada tarefa + resultados + texto para o relatório
├── guia_trabalho.md          # este guia
├── requirements.txt
├── configs/                  # ✅ video_000.json … video_013.json (14 cenas) + detection.json (config. do detetor por cenário)
├── data/
│   ├── videos/               # ✅ 14 vídeos (+ versões _crop/_flip não usadas); excluído do git
│   ├── frames/               # ✅ 1.º frame de cada vídeo
│   ├── annotations/detection/ # ✅ GT manual: 56 frames (4 por vídeo, dev/test); _pre/ = candidatos auxiliares
│   └── visdrone/             # ✅ VisDrone2019-VID + conversão YOLO (vid_yolo/, visdrone_vid.yaml); excluído do git
├── outputs/
│   ├── scene_previews/       # ✅ <video>.png e <video>_check.png (fora do git)
│   ├── stabilization/        # ✅ <video>.npz (homografias, no git) + <video>_check.jpg (fora do git)
│   ├── detections/auto/      # ✅ deteções de todos os frames (CSV, fora do git) + mosaicos
│   └── tracks/  analytics/  videos/   (vazios)
├── models/                   # pesos YOLO: yolo11m.pt, yolo11m-obb.pt, visdrone_s.pt (o nosso); fora do git
├── runs/detect/visdrone_s/   # curvas e pesos do treino VisDrone (fora do git)
├── reports/                  # ✅ video_inventory.csv, contact_sheet.jpg, stabilization_results.csv, detection_eval_*.csv, detector_visdrone_s_val.txt
├── scripts/
│   ├── 01_inspect_videos.py      # ✅
│   ├── 02_configure_scene.py     # ✅
│   ├── 03_preview_scene.py       # ✅
│   ├── stabilize.py              # ✅
│   ├── stabilization_report.py   # ✅
│   ├── 04_detect.py              # ✅
│   ├── 05_visualize_detections.py # ✅
│   ├── annotate_frames.py        # ✅
│   ├── evaluate_detection.py     # ✅
│   ├── prepare_visdrone.py, train_detector.py   # ✅ (treino feito)
│   ├── 06_track.py … 11_run_pipeline.py   # ⛔ vazios
└── src/
    ├── scene_config.py       # ✅ cena, gates, geometria, nomes por direção, expansão da ROI
    ├── stabilization.py      # ✅ homografias frame → ref_frame
    ├── viz.py                # ✅ cena + deteções
    ├── detection.py          # ✅ detetor (COCO / DOTA-OBB / VisDrone), ROI, leitura/escrita
    ├── evaluation.py         # ✅ (deteção) matching IoU, P/R/F1/AP50, anotações
    └── tracking.py, gate_analysis.py, analytics.py, pipeline.py   # ⛔ vazios
```

### 2.2 Tarefa 1 (concluída)

**`scripts/01_inspect_videos.py`**: inventário dos vídeos
- Resolução, FPS, n.º de frames e duração de cada vídeo em `data/videos/`.
- Gera `data/frames/<video>_f0.jpg`, `reports/video_inventory.csv` e `reports/contact_sheet.jpg`.

**`scripts/02_configure_scene.py`**: configuração interativa da cena
- Cliques sobre o frame `--frame N`: ROI, centro da ilha, e para cada gate linha de entrada, linha de saída e zona de fila (opcional).
- Antes de gravar:
  - **alarga a ROI** para conter todas as linhas e filas (`expand_roi`);
  - **renomeia os gates pela direção** (N, NE, E, …, atribuição única pelo menor desvio angular; `--keep-names` desliga);
  - guarda o frame usado como **`ref_frame`** no JSON.
- Funciona no macOS (Backspace = 8 ou 127).

**`scripts/03_preview_scene.py`**: desenha a cena sobre o `ref_frame` (ou `--frame N`) → `outputs/scene_previews/<video>_check.png`.

**`src/scene_config.py`**
- `Gate` (`name`, `entry_line`, `exit_line`, `queue_zone`) e `Scene` (`video`, `width`, `height`, `fps`, `n_frames`, `roi`, `center`, `gates`, `ref_frame`, `coordinate_system`), com `save()`/`load()`, `frame_to_seconds()`, `in_roi()`, `in_queue_zone()`.
- Geometria: `point_in_polygon()`, `segments_intersect()`, `crossing_direction(line, p_prev, p_curr, center)` → `'in'`/`'out'`/`None` (**peça-chave da Tarefa 4**).
- `compass_names()`, `expand_roi()`.

**Estabilização** (`src/stabilization.py`, `scripts/stabilize.py`, `scripts/stabilization_report.py`)
- O drone mexe-se em todos os vídeos (até 319 px no 007), por isso as linhas desenhadas no `ref_frame` não ficam no sítio certo nos outros frames.
- Para cada frame calcula-se a homografia **frame → `ref_frame`**: ORB (6000 features, imagem reduzida a 960 px) + RANSAC, afinação, verificação de plausibilidade e de consistência temporal, encadeamento com o frame anterior até 2 s.
- **As imagens não são reamostradas**: as deteções/tracks são feitos no frame original e só as **posições** são convertidas com `transform_points(pts, H)` antes da análise de gates.
- Frames **inválidos** (alinhamento falhado ou rotunda fora da imagem) ficam marcados no `.npz` e devem ser ignorados (troços curtos nos vídeos 002, 003, 006, 007 e 012).
- Resultado: erro residual mediano ≤ 3 px em todos os vídeos (≤ 0,4 px na maioria). Tabela completa em `reports/stabilization_results.csv` e na secção 1.6.3 do `relatorio_tarefas.md`.
- Limitações: distorção da lente nas bordas (002, 009, 012), 007 com zoom e um acesso sem tráfego.

**Como usar nas tarefas seguintes**
```python
from src.scene_config import Scene
from src.stabilization import load_homographies, transform_points
scene = Scene.load("configs/video_000.json")
st = load_homographies("outputs/stabilization/video_000.npz")   # H, valid, inliers, method, ref_frame
# para o frame f: se st["valid"][f], pontos_ref = transform_points(pontos_frame, st["H"][f])
```

**Convenções**
- Coordenadas em píxeis **do `ref_frame`**, origem no canto superior esquerdo, x para a direita, y para baixo.
- Tempo em segundos = frame / fps (FPS guardado no JSON).

### 2.5 Tarefa 2 (concluída)

**Detetor** (`src/detection.py`): interface comum para YOLO11m (COCO), YOLO11m-OBB (DOTA) e o nosso YOLO11s afinado no VisDrone. As classes são mapeadas para car/van/truck/bus/motor; as caixas OBB passam a caixas alinhadas. Cada deteção leva `in_roi` (centro levado ao `ref_frame` com a homografia da T1).

**Avaliação** (`scripts/annotate_frames.py`, `scripts/evaluate_detection.py`, `src/evaluation.py`)
- GT manual: 4 frames por vídeo (56 no total), metade *dev* e metade *test*; só contam os veículos dentro da ROI.
- Matching *greedy* com IoU ≥ 0,5; P/R/F1 com conf 0,25 e AP50 com conf ≥ 0,05.
- Cenários a partir do GT: noite (brilho < 60) e altitude pelo tamanho mediano das caixas (alto / médio / baixo).
- Escolhe-se a configuração com maior F1 no *dev* (desempate pelo AP50) → `configs/detection.json`.

**Fine-tuning no VisDrone** (`scripts/prepare_visdrone.py --vid`, `scripts/train_detector.py`)
- YOLO11s (pesos COCO) no VisDrone2019-VID, 1 frame em cada 5 (4868 treino / 571 val), 1024 px, batch 4, workers 2.
- Parou por paragem antecipada ao fim de 19 épocas (~4 h); melhor época a 4.ª (sobreajuste). mAP50 VisDrone-val 0,36 (10 classes), car 0,57.
- Com batch 8 e workers 6 esgotou a RAM (16 GB) e ficou encravado em swap → usar `--batch 4 --workers 2` e o `.venv/bin/python`.

**Resultado (frames test), configuração escolhida no dev:**

| Cenário | Configuração | F1 | AP50 | Antes (só DOTA) |
|---|---|---|---|---|
| alto | DOTA 960 | 0,96 | 0,99 | 0,96 |
| médio | VisDrone 1024 | 0,96 | 0,99 | 0,91 |
| baixo | VisDrone 1280 | 0,87 | 0,89 | 0,81 |
| noite | VisDrone 640 | 0,40 | 0,25 | 0,44 (só 4 carros no test) |
| **total** | | **0,95** | **0,97** | 0,93 |

COCO: F1 0,32–0,52.

**Deteção completa**: `python scripts/04_detect.py --all` → `outputs/detections/auto/<video>.csv` (`frame,x1,y1,x2,y2,conf,cls,in_roi`, com conf ≥ 0,1 para o ByteTrack), 92 608 frames. Só refaz os vídeos cuja configuração mudou (usar `--force` para refazer tudo).

**Como usar na Tarefa 3**
```python
from src.detection import load_detections, by_frame
dets = load_detections("outputs/detections/auto/video_000.csv")   # array N×8
frames = by_frame(dets)   # {frame: array de deteções}
```

### 2.3 Decisões técnicas já tomadas

- **Detetor**: por cenário, em `configs/detection.json` — YOLO11m-OBB (DOTA) a 960 px nos vídeos altos; o nosso YOLO11s afinado no VisDrone nos médios (1024), baixos (1280) e na noite (640). O YOLO11m COCO ficou como baseline (muito pior).
- **Tracker**: ByteTrack (integrado no Ultralytics), um dos artigos sugeridos.
- **Métricas de tracking**: `motmetrics` (MOTA, IDF1).
- **Eventos de gate**: cruzamento de **linhas virtuais**, com direção definida em relação ao centro da rotunda, aplicado às posições já convertidas para o `ref_frame`.
- **Espera**: **zonas de fila** poligonais por gate, já previstas na configuração.
- **Movimento da câmara**: compensado por homografias sobre as posições (não sobre as imagens).

### 2.4 O que ainda não existe

- Os módulos e scripts das Tarefas 3 a 7 estão **vazios**.
- Ainda não há anotações de tracking nem de eventos (Tarefa 6).
- Não há testes nem o relatório final (só o rascunho em `relatorio_tarefas.md`).

---

## 3. O que falta fazer

A lista segue a ordem lógica de implementação: cada passo depende dos anteriores.

### Fase 0 — Preparação (pendente)

1. ✅ Instruções macOS no README; ✅ Backspace no macOS; ✅ `.venv/`, `__pycache__/`, `data/videos` e `data/visdrone` no `.gitignore`.
2. ✅ `.gitignore` final: vídeos, frames, imagens de `outputs/` e pesos (`*.pt`) ficam fora do git; configs, `.npz` e CSV vão para o git. O README explica ao colega o que tem de descarregar/gerar depois de clonar.
3. **Completar o `requirements.txt`** quando chegar a altura: `matplotlib`, `lap` (ByteTrack do Ultralytics), `tqdm`; opcionalmente fixar versões.

### Fase 1 — Tarefa 1 ✅ concluída

Ver secção 2.2 e `relatorio_tarefas.md`. Se for preciso refazer um vídeo:
```
python scripts/02_configure_scene.py data/videos/VIDEO.mp4 --gates T B L R --frame N
python scripts/03_preview_scene.py configs/VIDEO.json
python scripts/stabilize.py configs/VIDEO.json
python scripts/stabilization_report.py
```

### Fase 2 — Tarefa 2 ✅ concluída

Ver secção 2.5 e `relatorio_tarefas.md` (Tarefa 2). O plano original fica abaixo como referência.


10. Escolher o modelo:
    - *baseline*: YOLO pré-treinado em COCO (classes car, truck, bus, motorcycle);
    - melhor opção: pesos **treinados em VisDrone** (vista aérea, objetos pequenos) ou *fine-tuning* em VisDrone-DET. Documentar a escolha e, se houver treino, o procedimento (pedido explícito no relatório).
11. Implementar `detect_video(video, model, conf, imgsz, classes)`, que devolve as deteções por frame e as guarda em `outputs/detections/<video>.txt` no **formato MOT** (`frame,id=-1,x,y,w,h,conf,cls`).
    - usar `imgsz` grande (ex.: 1280) ou inferência por *tiles* (SAHI), porque os veículos vistos do drone são pequenos;
    - opcional: filtrar as deteções pela ROI.
12. Visualização: acrescentar a `viz.py` uma `draw_detections()` e gerar frames/vídeo de exemplo.
13. Comparar 2–3 configurações (modelo COCO vs. VisDrone, limiares de confiança, `imgsz`) em **cenários diferentes** (vídeos/condições distintas). Isto é pedido explicitamente na Tarefa 2; as métricas finais ficam para a Fase 7.

### Fase 3 — Tarefa 3: tracking multi-objeto (`src/tracking.py`)

14. Integrar o **ByteTrack** (via `model.track(..., tracker="bytetrack.yaml", persist=True)` ou com uma implementação própria a partir das deteções guardadas). Criar um `configs/bytetrack.yaml` próprio para afinar `track_buffer` (aguentar oclusões, por exemplo atrás de árvores ou de veículos grandes), `match_thresh` e os limiares *high/low*.
15. Guardar os tracks em `outputs/tracks/<video>.txt` (formato MOT: `frame,id,x,y,w,h,conf,cls`) e também numa estrutura `{track_id: [(frame, cx, cy), ...]}`.
    - usar como ponto de referência o **centro da caixa** (ou o centro inferior). Documentar a escolha;
16. Pós-processamento dos tracks:
    - **interpolar falhas curtas** (deteções falhadas), para não perder cruzamentos de linha;
    - suavizar as trajetórias (média móvel) para reduzir *jitter* nas linhas;
    - remover tracks muito curtos (falsos positivos);
    - opcional: juntar tracks partidos (mesmo veículo com dois IDs) por proximidade espacial e temporal. Isto ajuda nas trocas de identidade.
17. Visualização: `draw_tracks()` em `viz.py`, com caixa, ID com cor fixa por ID e **rasto da trajetória** (como na figura do enunciado).
18. Opcional, mas valoriza o trabalho: comparar o ByteTrack com outro tracker (ex.: BoT-SORT, também no Ultralytics, ou DeepSORT) e relacionar com os artigos sugeridos.

### Fase 4 — Tarefa 4: análise de trajetórias e gates (`src/gate_analysis.py`)

19. Converter primeiro as posições de cada track para o `ref_frame` (`transform_points` com a homografia do frame; descartar frames inválidos). Depois, para cada track, percorrer os pares de pontos consecutivos e aplicar `crossing_direction()` a todas as `entry_line` e `exit_line`, registando os **eventos** `(track_id, frame, gate, 'in'/'out')`.
    - um cruzamento da `entry_line` com direção `'in'` conta como **entrada** pelo gate;
    - um cruzamento da `exit_line` com direção `'out'` conta como **saída** pelo gate;
    - ignorar cruzamentos repetidos causados por *jitter* (histerese ou intervalo mínimo entre eventos).
20. Construir a estrutura de "viagem" (`Journey`) por veículo: `track_id`, `entry_gate`, `entry_frame`, `exit_gate`, `exit_frame`, `travel_time_frames`, `travel_time_s`, `status`.
21. Classificar os casos problemáticos, que o enunciado pede explicitamente:
    - `complete`: tem entrada e saída;
    - `no_entry` / `no_exit`: o veículo já estava na rotunda no início do vídeo, ainda lá está no fim, ou o track perdeu-se;
    - `ambiguous`: vários eventos contraditórios;
    - *fallback* opcional: estimar o gate pelo **ponto mais próximo** do início/fim da trajetória em relação às linhas, marcando-o como "estimado".
22. Exportar `outputs/analytics/<video>_journeys.csv`.

### Fase 5 — Tarefa 5: analytics de tráfego (`src/analytics.py`)

23. **Contagens**: entradas e saídas por gate (tabela) e **matriz origem–destino** (entrada × saída), como a da figura do enunciado.
24. **Tempos de travessia**: por veículo e estatísticas por par origem–destino (média, mediana, desvio-padrão).
25. **Tempo de espera**: definir e documentar o **critério operacional**. Proposta:
    - início da espera: o primeiro frame em que o veículo está dentro da `queue_zone` do gate (e, opcionalmente, com velocidade abaixo de um limiar);
    - fim da espera: o frame em que cruza a `entry_line` desse gate;
    - espera = (fim − início) / fps;
    - incluir apenas veículos que acabam por entrar por esse gate; os que já estavam na fila no início do vídeo são marcados como incompletos.
    - Alternativa a discutir no relatório: contar só o tempo **parado** (velocidade < limiar) dentro da fila.
    - calcular a **média por gate** (e também a mediana e o n.º de veículos).
26. ~~Estabilização~~: já feita na Tarefa 1. Na Tarefa 4/5 basta converter as posições com `transform_points` e ignorar os frames inválidos.
27. Exportar CSV/JSON com todas as estatísticas e gráficos (barras de contagens por gate, *heatmap* O–D, histogramas de tempos de travessia e de espera).
28. Opcional: converter píxeis em metros (escala a partir da largura conhecida de uma faixa) para apresentar velocidades.

### Fase 6 — Tarefa 7: pipeline integrado e demonstração (`src/pipeline.py`)

29. Criar `src/pipeline.py` e o script `scripts/11_run_pipeline.py` que, a partir de `vídeo + config`, faça **deteção → tracking → pós-processamento → estabilização das posições → gates → analytics → visualização**, com opções para reutilizar resultados intermédios já gravados (evita repetir a deteção).
30. Gerar o **vídeo de demonstração** em `outputs/videos/`, com a ROI, as linhas, as caixas com ID, os rastos, os contadores por gate em tempo real e a matriz O–D sobreposta (como na figura do enunciado).
31. Correr em **todos** os vídeos fornecidos e guardar os resultados.

### Fase 7 — Tarefa 6: avaliação de desempenho (`src/evaluation.py`)

32. **Anotação manual** (`data/annotations/`), em 2–3 sequências representativas (densidades/condições diferentes):
    - *ground truth* de **tracking** em formato MOT (caixas + IDs) num excerto curto (ex.: 30–60 s), com CVAT ou Label Studio, por exemplo;
    - *ground truth* de **eventos**: para cada veículo, gate de entrada, gate de saída, frame de entrada/saída e início da espera. Isto é feito vendo o vídeo, sem desenhar caixas, e é mais barato.
33. Métricas de **deteção**: precisão, *recall*, F1 e mAP@0.5 contra o GT (pode reaproveitar-se o VisDrone-val para uma avaliação extra).
34. Métricas de **tracking** com `motmetrics`: MOTA, IDF1, ID switches, fragmentações, MT/ML (opcional: HOTA com `TrackEval`).
35. Métricas das **analytics**:
    - erro das contagens por gate (absoluto e relativo);
    - exatidão da atribuição de gates (entrada, saída e par O–D);
    - MAE dos tempos de travessia e de espera (em segundos).
36. **Análise qualitativa**: recolher exemplos de falhas (oclusões, veículos pequenos ou longe, trocas de ID, camiões, sombras, veículos parados a ser perdidos, gates mal atribuídos) com imagens para o relatório.
37. Opcional: análise de sensibilidade (ex.: contagens em função do limiar de confiança ou do `track_buffer`).

### Fase 8 — Qualidade e testes

38. Testes unitários simples (`tests/`) para `segments_intersect`, `crossing_direction`, `point_in_polygon` e para a lógica de journeys/espera com trajetórias sintéticas.
39. Teste completo do pipeline num vídeo curto, a partir de um ambiente limpo (`pip install -r requirements.txt`), para garantir que as instruções funcionam.

### Fase 9 — Entrega (até 10/01/2027)

40. **Relatório** (partir do `relatorio_tarefas.md`): introdução e estado da arte (artigo VisDrone e artigos de MOT sugeridos), arquitetura (diagrama do pipeline), métodos (detetor, tracker, gates, critério de espera), implementação, treino/teste (se houve *fine-tuning*), resultados (tabelas e figuras), avaliação, limitações e trabalho futuro.
41. **README final** (já tem setup, estado e comandos da Tarefa 1; ir acrescentando) com as instruções de execução: dependências, como obter os vídeos e os pesos, comandos por tarefa, **lista dos vídeos/sequências usados na avaliação** e onde ficam os resultados.
42. Preparar o ZIP `Apelidos_Assign#4.zip` com o relatório, o ZIP do código + `configs/` e as instruções (sem vídeos nem outputs pesados). Verificar que o código corre a partir do ZIP.
43. Submeter no InforEstudante.

---

### Checklist rápida dos requisitos do enunciado

- [x] T1 — Cena configurada (ROI, gates, linhas/zonas, coordenadas, FPS) para os 14 vídeos + estabilização
- [x] T2 — Detetor integrado, deteções por frame, avaliação por cenário, visualização
- [ ] T3 — Tracker MOT com IDs persistentes, tratamento de oclusões/falhas, visualização com rastos
- [ ] T4 — Gates de entrada/saída por veículo, tempo de travessia, casos incompletos/indeterminados
- [ ] T5 — Contagens por gate, trajetórias com gates, tempos de travessia, **tempo médio de espera por gate** com critério definido
- [ ] T6 — Anotações manuais, métricas de deteção/tracking/analytics, discussão de falhas
- [ ] T7 — Pipeline integrado, demonstração nos vídeos, visualizações
- [ ] Entrega — Relatório + ZIP do código + instruções de execução
