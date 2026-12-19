# Calibração do preview pixelado

O Storm UI Studio simula a tela do jogo com algumas convenções **assumidas**
(ver `storm_ui_studio/rasterizer.py` e `components.py`). Para deixá-las idênticas ao jogo:

1. Em um monitor 288x160 (9x5), cole `calibration.lua` em um bloco Lua e conecte o vídeo ao monitor.
2. Tire um print **de frente, sem zoom** e envie.
3. No Studio, importe/compare com `docs/calibracao/reference_preview.png` (gerado pelo próprio Studio com os mesmos comandos) e ajuste:
   - `RECT_OUTLINE_EXTRA` (drawRect ocupa w+1 ou w pixels?)
   - `CIRCLE_SEGMENTS_PER_RADIUS` / `CIRCLE_MIN_SEGMENTS` (lados dos círculos)
   - letras minúsculas e formato dos glifos (`pixelfont.py`)


## Versão 2 (`calibration_v2.lua`) — use esta
A v1 não tem réguas nem os dígitos 4–9, o alfabeto completo, círculos pequenos nem `drawCircleF` r=20, então
não permite medir pixels com segurança. A v2 acrescenta:
- réguas cinza a cada 8 px (marcas longas a cada 32 px) no topo e à esquerda;
- `drawRect`/`drawRectF` de 1, 2, 3, 4, 6 e 9×5 px (mostra se o contorno ocupa w ou w+1);
- círculos de contorno r = 1, 2, 3, 5, 10, 20, 30 e preenchidos r = 1, 2, 3, 5, 10, 20;
- alfabeto maiúsculo e minúsculo, dígitos 0–9 e símbolos; régua de 5 px sob o texto e barra vermelha em x=201
  para ver o alinhamento vertical (a letra começa na linha `y` informada?);
- `drawRect(0, 0, 287, 159)` ao redor da tela (se o contorno ocupar w+1, ele cabe exatamente).

Como enviar: print de frente e em tela cheia; se possível dois (monitor inteiro e um zoom do canto
superior esquerdo). `reference_preview_v2.png` é o que o Studio desenha hoje (3×), **não** é uma imagem do jogo.
Para comparar: o rasterizador do Studio (`rasterizer.render`) aplicado a este script produz essa imagem.


## Versão 3 (círculos e cores)
- `calibration_v3_circulos.lua`: contornos e preenchidos de r = 1 a 16, mais r = 18, 19, 20 e 24.
- `calibration_v3_cores.lua`: rampas de cinza, vermelho, verde e azul (0 a 255 de 16 em 16) e 5 cores comuns.
Mesmo procedimento: print de frente, tela cheia, sem zoom. `reference_preview_circulos.png` e
`reference_preview_cores.png` são o que o Studio desenha hoje, não imagens do jogo.
