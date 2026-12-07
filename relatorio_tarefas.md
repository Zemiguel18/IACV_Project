# Notas para o relatório — Analytics de tráfego em rotundas (vídeos de drone)

> Documento de trabalho, organizado por tarefa: o que foi feito, os resultados obtidos e onde estão (ficheiros e comandos que os geram). O texto de cada tarefa já está escrito para passar para o relatório.
> Última atualização: 7 de dezembro de 2026.

## Estado das tarefas

| # | Tarefa | Estado |
|---|---|---|
| 1 | Análise dos vídeos e configuração da cena | ✅ Concluída |
| 2 | Deteção de veículos | ✅ Concluída (VisDrone opcional por treinar) |
| 3 | Tracking multi-objeto | ⏳ Por fazer |
| 4 | Análise de trajetórias e gates | ⏳ Por fazer |
| 5 | Analytics de tráfego | ⏳ Por fazer |
| 6 | Avaliação de desempenho | ⏳ Por fazer |
| 7 | Integração e demonstração | ⏳ Por fazer |

---

# Tarefa 1 — Análise dos vídeos e configuração da cena

**Estado:** ✅ concluída (7/12/2026).

## Resumo do que foi feito

1. **Inventário dos 14 vídeos:** resolução, FPS, número de frames e duração, mais uma folha de miniaturas.
2. **Configuração da cena de cada vídeo:**
   - ROI;
   - centro da rotunda;
   - para cada gate, a linha de entrada, a linha de saída e a zona de fila.
   No total são 53 gates.
3. **Verificação das configurações:** visual e com o movimento real dos veículos. O sentido de circulação foi confirmado vídeo a vídeo.
4. **Ajustes automáticos:**
   - ROI alargada onde as filas saíam dela (004, 008, 009, 011);
   - gates com nomes por direção (N, NE, E, …);
   - frame de referência guardado (`ref_frame`).
5. **Compensação do movimento do drone:**
   - uma homografia por frame para o frame de referência (ORB + RANSAC, com validação, consistência temporal e afinação);
   - deteção automática dos frames inválidos.
6. **Avaliação da estabilização:**
   - antes da correção, a câmara desloca-se até 319 px;
   - depois, o erro mediano fica abaixo de 0,5 px em 12 dos 14 vídeos.

## Onde estão os resultados

Comandos executados a partir da raiz do projeto, com o ambiente virtual ativo.

| Resultado | Ficheiro(s) | Comando que o gera |
|---|---|---|
| Inventário dos vídeos (tabela 1.2) | `reports/video_inventory.csv` | `python scripts/01_inspect_videos.py` |
| Folha de miniaturas (figura) | `reports/contact_sheet.jpg` | idem |
| Configuração de cada cena | `configs/video_XXX.json` | `python scripts/02_configure_scene.py data/videos/video_XXX.mp4 --gates ... [--frame 300]` |
| Figura da cena configurada | `outputs/scene_previews/video_XXX_check.png` | `python scripts/03_preview_scene.py configs/video_XXX.json` |
| Homografias por frame | `outputs/stabilization/video_XXX.npz` | `python scripts/stabilize.py --all` (~1h30 no total) |
| Figura antes/depois da estabilização | `outputs/stabilization/video_XXX_check.jpg` | idem |
| Tabela de resultados da estabilização (1.6.3) | `reports/stabilization_results.csv` | `python scripts/stabilization_report.py` (~5 min) |

Notas:

- O inventário (`video_inventory.csv`) também lista as versões `_crop` e `_flip` que estão em `data/videos/`. Essas versões não foram usadas e não têm configuração; o trabalho usa só os 14 vídeos originais `video_000`–`video_013`.
- Figuras recomendadas para o relatório:
  - `outputs/scene_previews/video_000_check.png` (rotunda de 4 ramos);
  - `outputs/scene_previews/video_013_check.png` (5 ramos);
  - `outputs/stabilization/video_000_check.jpg` (antes/depois da estabilização);
  - `reports/contact_sheet.jpg` (diversidade dos vídeos).

## Texto para o relatório

### 1.1 Objetivo

A Tarefa 1 define, para cada vídeo, uma **representação da cena** que as tarefas seguintes usam:

- a região de interesse (ROI) da rotunda;
- os acessos (*gates*), cada um com as suas linhas virtuais de entrada e de saída e uma zona de fila;
- o sistema de coordenadas;
- a escala temporal (FPS).

Como as filmagens são feitas por drone e a câmara não está fixa, a Tarefa 1 inclui também a **compensação do movimento da câmara**. Sem ela, as linhas e regiões desenhadas deixam de coincidir com a estrada ao longo do vídeo.

### 1.2 Inventário dos vídeos

O script `scripts/01_inspect_videos.py` percorre `data/videos/` e regista, para cada vídeo, a resolução, o FPS, o número de frames e a duração (`reports/video_inventory.csv`). Guarda também o primeiro frame de cada vídeo e uma folha de miniaturas (`reports/contact_sheet.jpg`), que permite ver rapidamente que rotundas e enquadramentos existem.

| Vídeo | Resolução (L×A) | FPS | Frames | Duração | Gates | Frame de referência |
|---|---|---|---|---|---|---|
| 000 | 720×1280 | 29,97 | 905 | 30 s | 4 | 0 |
| 001 | 1080×1920 | 25 | 797 | 32 s | 4 | 0 |
| 002 | 1920×1080 | 29,97 | 21 571 | 12 min | 4 | 300 |
| 003 | 1920×1080 | 29,97 | 20 158 | 11 min | 4 | 300 |
| 004 | 1920×1080 | 29,97 | 1 174 | 39 s | 4 | 0 |
| 005 | 1280×720 | 29,97 | 519 | 17 s | 4 | 0 |
| 006 | 1920×1080 | 29,97 | 35 458 | 20 min | 4 | 0 |
| 007 | 1920×1080 | 50 | 2 550 | 51 s | 3 | 300 |
| 008 | 720×1280 | 29,97 | 450 | 15 s | 3 | 0 |
| 009 | 2160×3840 | 29,97 | 350 | 12 s | 4 | 0 |
| 010 | 720×1280 | 29,97 | 450 | 15 s | 4 | 0 |
| 011 | 1080×1920 | 29,93 | 449 | 15 s | 3 | 0 |
| 012 | 1920×1080 | 23,98 | 6 810 | 4 min 44 s | 3 | 0 |
| 013 | 1080×1920 | 30 | 1 797 | 60 s | 5 | 0 |

Observações do inventário:

- **Diversidade:** o conjunto inclui vídeos verticais e horizontais, resoluções de 720p a 4K, três frequências de imagem diferentes (24, 25/30 e 50 FPS), rotundas de 3 a 5 ramos, e tanto circulação pela esquerda (sentido horário, p.ex. vídeo 013) como pela direita (sentido anti-horário, p.ex. vídeos 007 e 009).
- **Início inútil:** os vídeos 002, 003 e 007 começam com frames pretos ou com um título. Nestes, a cena foi configurada no frame 300.
- **Câmara móvel:** em vários vídeos o drone deriva, roda ou faz zoom (ver secção 1.6).

### 1.3 Representação da cena

Cada vídeo tem um ficheiro `configs/video_XXX.json`. O ficheiro é lido e escrito pela classe `Scene` (`src/scene_config.py`) e contém:

| Campo | Significado |
|---|---|
| `video`, `width`, `height` | Caminho do vídeo e resolução |
| `fps`, `n_frames` | Escala temporal: `t [s] = frame / fps` |
| `ref_frame` | Frame sobre o qual a cena foi desenhada (referência geométrica) |
| `roi` | Polígono que delimita a rotunda e os seus acessos |
| `center` | Centro da ilha central |
| `gates[]` | Um elemento por ramo da rotunda (ver abaixo) |
| `coordinate_system` | Convenção de coordenadas |

Cada **gate** corresponde a um ramo (estrada) ligado à rotunda e contém:

- `entry_line`: segmento de 2 pontos que atravessa as faixas por onde os veículos **entram** na rotunda;
- `exit_line`: segmento de 2 pontos que atravessa as faixas por onde os veículos **saem**;
- `queue_zone`: polígono da zona de espera antes da linha de entrada (usado no cálculo do tempo de espera, Tarefa 5).

Um ramo pode ter só saída ou só entrada. Isto acontece quando a outra metade da estrada é de sentido único ou fica fora do enquadramento; nesse caso, a linha correspondente fica vazia (`[]`). Foi o que aconteceu nos vídeos 001 e 008, onde o ramo NW só tem a saída visível.

#### 1.3.1 Sistema de coordenadas e tempo

- **Espaço:** pixels da imagem no frame de referência, com origem no canto superior esquerdo, *x* para a direita e *y* para baixo. Não se usou calibração métrica, porque a altitude e os parâmetros da câmara do drone não são conhecidos e a análise pedida (contagens, gates, tempos) não precisa de distâncias em metros.
- **Tempo:** índice do frame. A conversão para segundos usa o FPS de cada vídeo (`Scene.frame_to_seconds`). Os FPS diferem entre vídeos (23,98 a 50), por isso nunca se compara durações em frames entre vídeos.

#### 1.3.2 Nomes dos gates

Os gates são nomeados pela sua **direção em relação ao centro** da rotunda, com o norte no topo da imagem: N, NE, E, SE, S, SW, W, NW. Para cada gate calcula-se o ângulo entre o centro e o ponto médio das suas linhas. Atribuem-se depois as 8 direções sem repetições, escolhendo a combinação com menor desvio angular total. Assim os nomes são consistentes entre vídeos e a matriz origem–destino da Tarefa 5 lê-se diretamente.

### 1.4 Deteção de entradas e saídas

Para decidir se um veículo cruzou uma linha, testa-se a interseção do segmento do seu movimento entre dois frames consecutivos ($p_{t-1} \to p_t$) com o segmento do gate (`segments_intersect`). O teste usa o sinal do produto vetorial:

$$\text{cross}(o, a, b) = (a_x - o_x)(b_y - o_y) - (a_y - o_y)(b_x - o_x)$$

Os dois segmentos intersetam-se quando os extremos de cada um ficam em lados opostos do outro.

O **sentido** do cruzamento (`crossing_direction`) obtém-se comparando o lado da linha onde fica $p_t$ com o lado onde fica o centro da rotunda:

- se estiverem do mesmo lado, o veículo está a **entrar** (`in`);
- caso contrário, está a **sair** (`out`).

Desta forma, o sentido não depende da ordem dos cliques nem do lado da estrada em que se circula.

### 1.5 Procedimento de configuração

A configuração foi feita de forma interativa com `scripts/02_configure_scene.py`, sobre o frame de referência, seguindo estes passos:

1. **ROI:** polígono à volta da rotunda que inclui os troços dos acessos onde se formam filas;
2. **Centro:** um clique no centro da ilha central;
3. **Por gate:**
   - linha de entrada;
   - linha de saída;
   - polígono da fila (cada passo pode ser saltado com S quando não se aplica).

Critérios usados no desenho:

- **Linhas perpendiculares ao sentido de marcha**, a atravessar todas as faixas de um sentido, junto à entrada da rotunda mas antes do anel. Uma linha paralela à estrada raramente é cruzada e dá contagens erradas.
- **Lado da entrada:** olhando do centro para fora, a entrada fica na metade **direita** do ramo quando se circula pela esquerda (sentido horário) e na metade **esquerda** quando se circula pela direita (sentido anti-horário). O sentido de circulação de cada vídeo foi confirmado observando o movimento dos veículos em frames consecutivos e as marcas no pavimento (linhas de cedência de passagem).
- **Filas:** o polígono cobre as faixas de entrada a montante da linha de entrada, até onde a fila se pode formar dentro do enquadramento.

No fim, o script aplica automaticamente dois ajustes:

- **Expansão da ROI:** se alguma linha ou fila ficar fora da ROI, esta é alargada o mínimo necessário. A nova ROI é a união da ROI desenhada com as linhas e filas (dilatadas 10 px), seguida da simplificação do contorno (`expand_roi`). Isto aconteceu nos vídeos 004, 008, 009 e 011, com um aumento de área desprezável (≤ 0,2 %).
- **Nomes por direção** (secção 1.3.2).

Cada configuração foi verificada com `scripts/03_preview_scene.py`, que desenha a cena sobre o frame de referência (`outputs/scene_previews/video_XXX_check.png`), e por inspeção do movimento dos veículos em sequências de frames.

*Figuras sugeridas para o relatório: um ou dois `outputs/scene_previews/video_XXX_check.png`, por exemplo uma rotunda de 4 ramos (000) e a de 5 ramos (013).*

### 1.6 Compensação do movimento do drone

#### 1.6.1 Problema

As linhas e filas são desenhadas em pixels do frame de referência. Se o drone se mover, o mesmo ponto da estrada aparece noutro pixel e as linhas deixam de estar sobre as faixas certas. Medimos o deslocamento máximo dos pontos da cena ao longo de cada vídeo. No vídeo 000, por exemplo, o desvio chega a **93 px** por volta do frame 678 (num frame com 720 px de largura). Desvios desta ordem chegam para uma linha de entrada passar para a faixa vizinha.

#### 1.6.2 Método

Para cada frame *t* estima-se uma **homografia** $H_t$ que leva os pixels do frame *t* para os pixels do frame de referência:

$$\tilde{p}_{\text{ref}} \sim H_t\,\tilde{p}_t$$

Como a rotunda é aproximadamente plana, uma homografia modela bem a translação, a rotação, o zoom e a pequena mudança de perspetiva do drone. O algoritmo (`src/stabilization.py`) faz o seguinte:

1. **Features:** pontos ORB (6000 por frame) num frame reduzido a 960 px no lado maior, para manter o custo baixo mesmo nos vídeos 4K.
2. **Correspondências** com o frame de referência por força bruta (distância de Hamming, com *cross-check*).
3. **Homografia robusta por RANSAC**, com limiar de 3 px. Os veículos em movimento produzem correspondências inconsistentes com o movimento global e são rejeitados como *outliers*.
4. **Validação:** exigem-se pelo menos 40 *inliers* e uma homografia plausível. O determinante da parte afim tem de estar entre 0,25 e 4, e a perspetiva tem de ser fraca: $\max(|h_{31}|,|h_{32}|)\cdot L < 0{,}12$, com $L$ o lado maior da imagem. Este produto é a variação relativa de escala de um lado ao outro da imagem. Um drone a filmar de cima quase não a altera: nos frames bem alinhados fica abaixo de 0,06. No vídeo 002, homografias erradas com valores de 0,17–0,57 deformavam a imagem num trapézio e passavam a validação sem este limite.
5. **Afinação (2.ª passagem):** o frame é deformado com $H_t$ e volta a ser alinhado com a referência. A pequena correção residual $\Delta H$ é composta: $H_t \leftarrow \Delta H\, H_t$.
6. **Consistência temporal:** entre frames consecutivos o drone desloca-se poucos pixels. Uma estimativa **fraca** (menos de 150 *inliers*) é rejeitada quando os cantos do frame se afastam mais de 3 % do lado maior da imagem em relação ao frame anterior. Isto elimina homografias erradas que passariam na validação do ponto 4. Uma estimativa **forte** (≥ 150 *inliers*) é sempre aceite: se o encadeamento (ponto 7) tiver acumulado erro, o primeiro alinhamento fiável corrige-o, em vez de ser rejeitado por "saltar". A mesma regra aplica-se à correção da afinação (ponto 5).
7. **Recurso:** se o alinhamento direto falhar ou for rejeitado, encadeia-se com o frame anterior: $H_t = H_{t-1}\, H_{t \to t-1}$. O encadeamento só é aceite durante 2 s sem nenhum alinhamento direto, para limitar o erro acumulado.
8. **Frames inválidos:** um frame é marcado como **inválido**, e ignorado na análise de gates e nos tempos (Tarefas 4–5), em dois casos:
   - menos de 90 % dos extremos das linhas dos gates ficam dentro da imagem, porque o drone se afastou;
   - nenhum dos métodos de alinhamento funciona, por exemplo com frames pretos.

O resultado é guardado em `outputs/stabilization/video_XXX.npz`: as homografias $H_t$, uma por frame, o indicador de validade, o número de *inliers* e o método usado.

Opção de projeto: **as imagens não são reamostradas**. A deteção e o tracking (Tarefas 2–3) correm sobre o frame original, com a qualidade máxima. Só as posições dos veículos são convertidas para o referencial da cena, com $H_t$ (`transform_points`), antes dos testes de cruzamento de linhas e de pertença às filas (Tarefas 4–5).

#### 1.6.3 Resultados

Os valores vêm de `reports/stabilization_results.csv`, gerado por `scripts/stabilization_report.py`. Mediu-se o deslocamento dos pontos da cena (extremos das linhas, vértices das filas e da ROI) em todos os frames válidos, **antes** da estabilização. Mediu-se também o **erro residual depois** da estabilização: em ~200 frames por vídeo, distribuídos uniformemente, o frame já estabilizado é alinhado outra vez com a referência, e regista-se o deslocamento máximo que essa nova homografia ainda aplica aos pontos da cena.

| Vídeo | Largura (px) | Deslocamento antes: máx. / mediana (px) | Erro residual depois: mediana / P95 (px) | Frames inválidos |
|---|---|---|---|---|
| 000 | 720 | 93 / 20 | 0,2 / 1,8 | 0 % |
| 001 | 1080 | 35 / 22 | 0,3 / 0,6 | 0 % |
| 002 | 1920 | 125 / 29 | 0,4 / 14,6 | 0,7 % |
| 003 | 1920 | 171 / 29 | 0,2 / 0,6 | 0,8 % |
| 004 | 1920 | 15 / 5 | 0,1 / 0,2 | 0 % |
| 005 | 1280 | 5 / 4 | 0,2 / 0,5 | 0 % |
| 006 | 1920 | 109 / 35 | 0,2 / 0,6 | 0 % |
| 007 | 1920 | 319 / 54 | 0,2 / 0,5 | 1,6 % |
| 008 | 720 | 47 / 34 | 0,2 / 0,9 | 0 % |
| 009 | 2160 | 93 / 34 | 1,6 / 18,7 | 0 % |
| 010 | 720 | 66 / 51 | 0,1 / 0,3 | 0 % |
| 011 | 1080 | 16 / 9 | 0,1 / 0,3 | 0 % |
| 012 | 1920 | 169 / 77 | 2,9 / 33,1 | 1,1 % |
| 013 | 1080 | 47 / 28 | 0,2 / 0,4 | 0 % |

Leitura dos resultados:

- **Antes da estabilização**, em 9 dos 14 vídeos a câmara desloca-se mais de 40 px, até 319 px no 007. Isto confirma que a estabilização é necessária: sem ela, as linhas dos gates sairiam das faixas a que correspondem.
- **Depois da estabilização**, em 11 vídeos o erro mediano fica em 0,1–0,4 px e o percentil 95 abaixo de 2 px. Na prática, o alinhamento é perfeito.
- **002:** a mediana é de 0,4 px, mas há alguns frames encadeados com erros de 10–35 px, em troços com mudanças fortes de iluminação (sombras de nuvens).
- **009 e 012:** o erro residual é mais alto, sobretudo junto às bordas da imagem (percentil 95 de 19 e 33 px, ≈ 1–2 % da largura). A causa é a distorção da lente quando o drone se desloca muito (secção 1.7).
- **Frames inválidos:**
  - frames pretos ou de transição no fim de alguns vídeos (002, 003, 007, 012);
  - o troço em que o drone se afasta da rotunda (003, frames 16 524–16 583);
  - o zoom final do 007 (frames 2514–2549).

*Figura sugerida: `outputs/stabilization/video_000_check.jpg`. Em cima, o frame original com a cena sobreposta (desalinhada); em baixo, o mesmo frame estabilizado (alinhada).*

### 1.7 Limitações e decisões

- **Ramos parcialmente visíveis** (001 e 008, NW): só se configurou a saída. Os veículos que entram por esses ramos ficam com o gate de entrada indeterminado e tratam-se como trajetórias incompletas na Tarefa 4.
- **Bordas do enquadramento:** em alguns vídeos as filas ficam limitadas pelo limite da imagem (p.ex. 006). O tempo de espera medido é, por isso, um **limite inferior** quando a fila se estende para fora do enquadramento.
- **Início dos vídeos 002, 003 e 007:** frames pretos ou com título; a análise começa no frame de referência (300).
- **Troços sem rotunda visível:** em alguns vídeos longos o drone afasta-se temporariamente (p.ex. 003, por volta do frame 16 580). Esses frames ficam marcados como inválidos, e as trajetórias que os atravessam são tratadas como incompletas.
- **Fim do vídeo 007:** o drone faz zoom e roda. A estabilização acompanha-o até ao frame 2513; os últimos 36 frames (2514–2549) ficam inválidos e são excluídos da análise.
- **Acesso sem tráfego no vídeo 007:** em baixo, ao centro, há um troço com marcas de cedência de passagem que fica quase todo fora do enquadramento. Analisou-se o movimento nessa zona, nos frames 300–2300 já estabilizados, e nenhum veículo o usa. Por isso, a rotunda foi modelada com 3 gates.
- **Distorção da lente:** a câmara grande-angular do drone tem distorção radial. Quando o drone se desloca muito (vídeo 012, ~170 px), uma única homografia não alinha ao mesmo tempo o centro e as bordas da imagem, e sobram desvios de 20–30 px junto às bordas (≈ 1,5 % da largura). Corrigir isto exigiria calibrar a câmara, cujos parâmetros não são conhecidos.
- **Número de features:** com 3000 pontos ORB, as mudanças de iluminação ao longo dos vídeos longos (sombras de nuvens no 002) deixavam poucos *inliers* (40–100). Com 6000 pontos passam a 190–260, à custa de ~1,6× mais tempo de processamento.
- **Plano da estrada:** a homografia assume uma cena plana. Árvores, edifícios e postes violam esta hipótese, mas o RANSAC dá-lhes pouco peso, porque a maior parte das correspondências está no pavimento.
- **Coordenadas em pixels:** sem calibração métrica não se calculam velocidades em km/h. Os tempos (de travessia e de espera) são medidos em segundos, a partir do FPS.

### 1.8 Ficheiros produzidos

| Ficheiro | Conteúdo |
|---|---|
| `scripts/01_inspect_videos.py` | Inventário dos vídeos |
| `scripts/02_configure_scene.py` | Configuração interativa da cena |
| `scripts/03_preview_scene.py` | Verificação visual de uma configuração |
| `scripts/stabilize.py` | Cálculo e verificação das homografias por frame |
| `scripts/stabilization_report.py` | Tabela de resultados da estabilização |
| `src/scene_config.py` | Classes `Scene`/`Gate`, geometria (cruzamentos, polígonos), nomes por direção, expansão da ROI |
| `src/stabilization.py` | Estimação, gravação, leitura e aplicação das homografias |
| `src/viz.py` | Desenho da cena sobre um frame |
| `configs/video_XXX.json` | Configuração de cada vídeo |
| `reports/video_inventory.csv`, `reports/contact_sheet.jpg` | Inventário |
| `outputs/scene_previews/*.png` | Pré-visualizações das cenas |
| `outputs/stabilization/*.npz`, `*_check.jpg` | Homografias e verificação da estabilização |
| `reports/stabilization_results.csv` | Resultados da estabilização (secção 1.6.3) |

---

# Tarefa 2 — Deteção de veículos

**Estado:** ✅ concluída (7/12/2026). Opcional por fazer: treinar o modelo no VisDrone.

## Resumo do que foi feito

1. **Comparação inicial de detetores pré-treinados** (YOLO11m, Ultralytics):
   - COCO, com imagens tiradas ao nível do chão;
   - DOTA-OBB, com imagens aéreas e caixas orientadas.

   Concluiu-se que o desempenho depende sobretudo da **escala dos veículos**, que varia muito com a altura do drone.
2. **Detetor integrado** (`src/detection.py`):
   - a mesma interface para COCO, DOTA-OBB e um modelo treinado no VisDrone;
   - as classes de cada modelo são mapeadas para 5 classes comuns (car, van, truck, bus, motor);
   - as caixas orientadas são convertidas em caixas alinhadas com os eixos;
   - cada deteção fica marcada como dentro ou fora da ROI, usando as homografias da Tarefa 1.
3. **Anotação manual** de 56 frames (4 por vídeo): **506 veículos** dentro da ROI.
   - Os frames estão divididos em "dev", usados para escolher a configuração, e "test", usados para a avaliação final.
   - A anotação foi feita com uma ferramenta própria. As caixas partiram de candidatas automáticas e foram corrigidas à mão.
4. **Avaliação por cenário.** Os cenários foram definidos automaticamente:
   - pelo tamanho dos veículos, o que dá a altura do drone: alto, médio ou baixo;
   - pelo brilho, o que separa a noite.

   Foram comparadas 7 configurações (2 modelos × vários tamanhos de entrada). Mediram-se P, R, F1 e AP50 com IoU ≥ 0,5, só dentro da ROI.
5. **Configuração escolhida por cenário** com base nos frames dev (`configs/detection.json`). Fica sempre o DOTA-OBB, com 960 px nos vídeos altos e 480–640 px nos restantes.
   - Nos frames test: **P = R = 0,93, F1 = 0,93, AP50 = 0,96**.
   - O melhor COCO fica em F1 0,32–0,52.
6. **Deteção em todos os frames dos 14 vídeos**:
   - guarda todas as deteções com conf ≥ 0,1, porque o ByteTrack usa as de baixa confiança;
   - corre a ~18–20 fps num Apple M5.
7. **Visualização:** mosaicos de frames e vídeo anotado, com a ROI e os gates desenhados no sítio certo de cada frame.
8. **Opcional, preparado:** o fine-tuning no VisDrone. O VisDrone2019-VID já está convertido (4868 imagens de treino) e o script de treino está pronto. Se for treinado, entra automaticamente como mais um candidato na avaliação.

## Onde estão os resultados

| Resultado | Ficheiro(s) | Comando que o gera |
|---|---|---|
| Anotações manuais (GT) | `data/annotations/detection/video_XXX.csv` | `python scripts/annotate_frames.py --prepare --all` e depois `python scripts/annotate_frames.py --all` |
| Comparação de todas as configurações, por vídeo | `reports/detection_eval_all.csv` | `python scripts/evaluate_detection.py` (~10 min) |
| **Tabela 2.2** (cenário × configuração, frames test) | `reports/detection_eval_scenarios.csv` | idem |
| **Tabela 2.3** (configuração escolhida, por vídeo e por cenário) | `reports/detection_eval_final.csv` | idem |
| Configuração escolhida | `configs/detection.json` | idem |
| Deteções de todos os frames (fora do git, ~57 MB) | `outputs/detections/auto/video_XXX.csv` | `python scripts/04_detect.py --all` (~1h30 no total) |
| Tabela 2.4 (estatísticas da deteção completa) | saída do comando anterior | idem |
| Figuras com deteções (mosaico) | `outputs/detections/auto/video_XXX_samples.jpg` | `python scripts/05_visualize_detections.py configs/video_XXX.json` |
| Vídeo anotado | `outputs/videos/video_XXX_det_auto.mp4` | `python scripts/05_visualize_detections.py configs/video_XXX.json --video --end 900` |
| (Opcional) Dataset VisDrone em formato YOLO | `data/visdrone/vid_yolo/`, `data/visdrone/visdrone_vid.yaml` | `python scripts/prepare_visdrone.py --vid` |
| (Opcional) Modelo VisDrone e mAP no VisDrone-val | `models/visdrone_s.pt`, `reports/detector_visdrone_s_val.txt` | `python scripts/train_detector.py` |

Figuras recomendadas para o relatório:
- o mosaico de um vídeo de cada cenário: `outputs/detections/auto/video_013_samples.jpg` (alto), `video_010_samples.jpg` (médio), `video_009_samples.jpg` (baixo) e `video_007_samples.jpg` (noite). O do 007 mostra a falha típica: os carros escuros na fila da entrada W não são detetados, os que têm faróis acesos são;
- a comparação COCO vs DOTA no mesmo frame do 002, onde o COCO perde metade dos carros.

## Texto para o relatório

### 2.1 Escolha do detetor

Os vídeos são de drone, a altitudes muito diferentes: num vídeo um carro tem ~40 px, noutro ~400 px. Há também um vídeo noturno. Testámos dois detetores YOLO11m (Ultralytics) já treinados:

- **COCO:** classes car, motorcycle, bus e truck. O COCO tem sobretudo fotografias tiradas ao nível do chão, em que os carros aparecem de lado.
- **DOTA-OBB:** treinado no DOTA v1, um dataset de imagens aéreas e de satélite com 15 classes, entre elas *small vehicle* e *large vehicle*. Devolve caixas orientadas.

Os dois partilham a mesma interface (`src/detection.py`) e as suas classes são mapeadas para um conjunto comum (car, van, truck, bus, motor). O DOTA não distingue carrinhas de carros, e as suas caixas orientadas são convertidas na caixa alinhada com os eixos que as contém, porque é esse o formato que o tracker usa. Cada deteção é marcada como dentro ou fora da ROI. Para isso, o centro da caixa é levado para o frame de referência com a homografia da Tarefa 1, porque a ROI foi desenhada nesse frame.

Num primeiro teste qualitativo, o DOTA foi muito superior nos vídeos filmados do alto. O COCO perde a maioria dos carros vistos de cima. Também se viu que o resultado depende muito do **tamanho de entrada da rede** (`imgsz`). O DOTA foi treinado com veículos pequenos, por isso falha quando os carros são grandes, a não ser que a imagem seja reduzida. Num vídeo 4K filmado muito baixo (009), o número de veículos detetados em dois frames de teste passa de 2 para 18 quando o `imgsz` baixa de 1280 para 480. Por isso, a configuração do detetor (modelo e `imgsz`) é escolhida **por cenário**.

### 2.2 Protocolo de avaliação

**Anotação.**
- Em cada vídeo escolheram-se 4 frames, a 15 %, 40 %, 65 % e 90 % da duração, sempre com estabilização válida e com veículos presentes. São 56 frames ao todo.
- Os frames alternam entre *dev* e *test*.
- Em cada frame anotou-se uma caixa por veículo dentro da ROI, incluindo os parados e os parcialmente tapados (com pelo menos metade visível). No total são 506 veículos.
- Para acelerar, a anotação partiu das caixas candidatas da união DOTA + COCO, que foram depois corrigidas à mão: caixas acrescentadas, apagadas ou redesenhadas. Este pré-preenchimento pode favorecer os modelos avaliados. Mitigou-se revendo cada frame e acrescentando os veículos em falta (ver limitações).

**Cenários.** São definidos automaticamente a partir das anotações:
- **noite**, se o brilho médio dos frames anotados for < 60;
- caso contrário, pelo tamanho mediano dos veículos (o lado maior da caixa a dividir pelo lado menor da imagem), que reflete a altura do drone:
  - **alto** (< 0,08): 000, 002, 003, 004, 006, 013;
  - **médio** (0,08–0,14): 001, 005, 008, 010, 011;
  - **baixo** (> 0,14): 009, 012.
- **Noite:** 007.

**Métricas.**
- As deteções são associadas ao GT por frame, de forma *greedy* por confiança decrescente, com IoU ≥ 0,5 (critério PASCAL VOC / VisDrone).
- Só conta o que está dentro da ROI. Uma deteção associada a um GT fora da ROI não conta como TP nem como FP.
- Reportamos a precisão, o recall e o F1 no limiar de operação conf = 0,25, e o AP50 (área sob a curva precisão–recall, com todas as deteções de conf ≥ 0,05).

**Escolha da configuração.**
- Para cada cenário, testaram-se 7 configurações: COCO com `imgsz` 640/960/1280 e DOTA com `imgsz` 480/640/960/1280.
- Ficou a de maior F1 nos frames *dev*; em caso de empate, a de maior AP50.
- Os resultados finais são medidos só nos frames *test*, que não foram usados na escolha.

### 2.3 Resultados

**Tabela 2.2 — F1 por cenário e configuração (frames test).** A **negrito** está a configuração escolhida no dev.

| Cenário (vídeos) | COCO 640 | COCO 960 | COCO 1280 | DOTA 480 | DOTA 640 | DOTA 960 | DOTA 1280 |
|---|---|---|---|---|---|---|---|
| Alto (000, 002, 003, 004, 006, 013) | 0,05 | 0,15 | 0,32 | 0,90 | 0,89 | **0,96** | 0,95 |
| Médio (001, 005, 008, 010, 011) | 0,03 | 0,42 | 0,52 | **0,91** | 0,93 | 0,88 | 0,80 |
| Baixo (009, 012) | 0,35 | 0,00 | 0,35 | **0,81** | 0,69 | 0,73 | 0,35 |
| Noite (007) | 0,00 | 0,00 | 0,00 | 0,00 | **0,44** | 0,75 | 0,67 |

**Tabela 2.3 — Configuração escolhida, frames test** (GT = veículos anotados na ROI).

| Vídeo | Cenário | Configuração | GT | P | R | F1 | AP50 |
|---|---|---|---|---|---|---|---|
| 000 | alto | DOTA 960 | 21 | 1,00 | 1,00 | 1,00 | 1,00 |
| 002 | alto | DOTA 960 | 24 | 0,87 | 0,83 | 0,85 | 0,97 |
| 003 | alto | DOTA 960 | 18 | 1,00 | 0,89 | 0,94 | 1,00 |
| 004 | alto | DOTA 960 | 9 | 0,89 | 0,89 | 0,89 | 0,89 |
| 006 | alto | DOTA 960 | 33 | 1,00 | 1,00 | 1,00 | 1,00 |
| 013 | alto | DOTA 960 | 58 | 0,97 | 1,00 | 0,98 | 1,00 |
| 001 | médio | DOTA 480 | 16 | 0,88 | 0,94 | 0,91 | 0,93 |
| 005 | médio | DOTA 480 | 18 | 0,83 | 0,83 | 0,83 | 0,96 |
| 008 | médio | DOTA 480 | 11 | 1,00 | 0,82 | 0,90 | 0,82 |
| 010 | médio | DOTA 480 | 20 | 1,00 | 1,00 | 1,00 | 1,00 |
| 011 | médio | DOTA 480 | 9 | 0,82 | 1,00 | 0,90 | 1,00 |
| 009 | baixo | DOTA 480 | 16 | 0,82 | 0,88 | 0,85 | 0,86 |
| 012 | baixo | DOTA 480 | 3 | 1,00 | 0,33 | 0,50 | 0,33 |
| 007 | noite | DOTA 640 | 4 | 0,40 | 0,50 | 0,44 | 0,54 |
| **Alto** | | | 163 | 0,96 | 0,96 | **0,96** | 0,99 |
| **Médio** | | | 74 | 0,91 | 0,92 | **0,91** | 0,94 |
| **Baixo** | | | 19 | 0,83 | 0,79 | **0,81** | 0,78 |
| **Noite** | | | 4 | 0,40 | 0,50 | **0,44** | 0,54 |
| **Todos** | | | 260 | 0,93 | 0,93 | **0,93** | 0,96 |

**Tabela 2.4 — Deteção em todos os frames** (configuração escolhida; tempos num Apple M5, GPU via MPS).

| Vídeo | Cenário | Configuração | Frames | Deteções/frame (conf ≥ 0,1) | Na ROI com conf ≥ 0,25 | Tempo |
|---|---|---|---|---|---|---|
| 000 | alto | DOTA 960 | 905 | 12,8 | 8,6 | 45 s |
| 002 | alto | DOTA 960 | 21 571 | 23,3 | 13,5 | 18 min |
| 003 | alto | DOTA 960 | 20 158 | 10,1 | 6,9 | 19 min |
| 004 | alto | DOTA 960 | 1 174 | 11,2 | 4,3 | 57 s |
| 006 | alto | DOTA 960 | 35 458 | 18,2 | 11,3 | 29 min |
| 013 | alto | DOTA 960 | 1 797 | 35,4 | 27,7 | 2 min |
| 001 | médio | DOTA 480 | 797 | 9,1 | 6,7 | 30 s |
| 005 | médio | DOTA 480 | 519 | 11,8 | 8,8 | 17 s |
| 008 | médio | DOTA 480 | 450 | 8,2 | 5,8 | 15 s |
| 010 | médio | DOTA 480 | 450 | 10,6 | 8,8 | 15 s |
| 011 | médio | DOTA 480 | 449 | 7,4 | 5,0 | 15 s |
| 009 | baixo | DOTA 480 | 350 | 10,3 | 8,0 | 13 s |
| 012 | baixo | DOTA 480 | 6 810 | 0,7 | 0,4 | 3 min |
| 007 | noite | DOTA 640 | 2 550 | 0,6 | 0,3 | 2 min |

São 92 608 frames, processados a ~18–20 fps, ou seja, cerca de 1h20 no total. Os tempos incluem a leitura do vídeo e duas deteções a correr em paralelo. Guardam-se as deteções com conf ≥ 0,1 porque o ByteTrack (Tarefa 3) usa as de baixa confiança para recuperar veículos parcialmente tapados. Na contagem e na avaliação usa-se conf ≥ 0,25.

### 2.4 Discussão

- **O modelo aéreo é essencial.** Com a mesma arquitetura (YOLO11m), o modelo treinado em imagens aéreas (DOTA) tem F1 0,81–0,96 nos cenários diurnos. O modelo COCO fica entre 0,32 e 0,52: tem precisão alta mas recall muito baixo, porque não reconhece carros vistos de cima. Isto confirma a observação do artigo VisDrone (Zhu et al., TPAMI 2021): os detetores treinados em imagens de chão generalizam mal para a vista de drone.
- **A escala é o fator principal.** O melhor `imgsz` baixa à medida que o drone desce: 960 px no cenário alto, 480 px no médio e no baixo. Reduzir a imagem nos vídeos baixos põe os veículos no intervalo de tamanhos visto no treino do DOTA. Usar sempre 1280 faria o F1 cair para 0,35 no cenário baixo.
- **A noite (007) é o pior caso.** Muitos carros só se veem pelos faróis e o COCO não deteta nenhum. O DOTA encontra alguns, mas com falsos positivos (postes, reflexos). Com só 4 veículos nos frames test, este resultado tem grande incerteza: o DOTA 960 teve F1 0,75 no test, mas empatou com o 640 no dev e o critério de desempate (AP50 no dev) escolheu o 640.
- **No 012, filmado muito baixo,** os carros ocupam ~400 px e aparecem parcialmente cortados nas bordas da imagem, o que explica o recall baixo. Há poucos veículos neste vídeo (3 nos frames test).
- **Erros frequentes no cenário alto:**
  - veículos muito juntos nas filas, que se fundem numa só caixa ou têm IoU < 0,5 (é o caso do 002);
  - veículos tapados por árvores;
  - a classe *large vehicle* do DOTA atribuída a alguns carros. Isto não afeta a contagem, porque a avaliação não distingue classes.

### 2.5 Limitações

- **Poucos dados de avaliação:** 56 frames e 260 veículos no test, e muito poucos nos cenários baixo e noite. Os valores por vídeo são indicativos.
- **Viés do pré-preenchimento:** o GT foi corrigido a partir de caixas do DOTA e do COCO. Veículos que nenhum dos modelos detetou só entram no GT se tiverem sido vistos durante a revisão.
- **Configuração por cenário:** a escolha depende de saber a que cenário pertence cada vídeo. Aqui isso foi medido nas anotações; num vídeo novo seria um parâmetro de configuração (como a ROI na Tarefa 1).
- **Sem treino específico:** o DOTA nunca viu imagens noturnas nem veículos muito grandes. O fine-tuning no VisDrone, que tem imagens de noite e a várias altitudes, ficou preparado para melhorar estes casos.

### 2.6 Ficheiros produzidos

| Ficheiro | Conteúdo |
|---|---|
| `src/detection.py` | Detetor (interface comum, mapeamento de classes, ROI), leitura e escrita das deteções |
| `src/evaluation.py` | Associação GT–deteção, P/R/F1/AP50, leitura e escrita das anotações |
| `scripts/04_detect.py` | Deteção em vídeos (configuração por cenário) |
| `scripts/05_visualize_detections.py` | Mosaicos e vídeos anotados |
| `scripts/annotate_frames.py` | Escolha dos frames, caixas candidatas e ferramenta de anotação |
| `scripts/evaluate_detection.py` | Avaliação por cenário e escolha da configuração |
| `scripts/prepare_visdrone.py`, `scripts/train_detector.py` | (Opcional) preparação do VisDrone e fine-tuning |
| `configs/detection.json` | Configuração escolhida por cenário e por vídeo |
| `data/annotations/detection/*.csv` | Anotações manuais (GT) |
| `reports/detection_eval_*.csv` | Resultados da avaliação |
| `outputs/detections/auto/*.csv` | Deteções de todos os frames (formato: `frame,x1,y1,x2,y2,conf,cls,in_roi`) |

---

# Tarefa 3 — Tracking multi-objeto (MOT)

**Estado:** ⏳ por fazer.

## Resumo do que foi feito
## Onde estão os resultados
## Texto para o relatório

---

# Tarefa 4 — Análise de trajetórias e gates

**Estado:** ⏳ por fazer. Vai usar `src/scene_config.py` (cruzamento de linhas e pertença às filas) e `outputs/stabilization/*.npz` (converter as posições para as coordenadas da cena, ignorando os frames inválidos).

## Resumo do que foi feito
## Onde estão os resultados
## Texto para o relatório

---

# Tarefa 5 — Analytics de tráfego

**Estado:** ⏳ por fazer.

## Resumo do que foi feito
## Onde estão os resultados
## Texto para o relatório

---

# Tarefa 6 — Avaliação de desempenho

**Estado:** ⏳ por fazer.

## Resumo do que foi feito
## Onde estão os resultados
## Texto para o relatório

---

# Tarefa 7 — Integração e demonstração

**Estado:** ⏳ por fazer.

## Resumo do que foi feito
## Onde estão os resultados
## Texto para o relatório
