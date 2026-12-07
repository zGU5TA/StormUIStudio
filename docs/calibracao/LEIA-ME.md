# Calibração do preview pixelado

O Storm UI Studio simula a tela do jogo com algumas convenções **assumidas**
(ver `storm_ui_studio/rasterizer.py` e `components.py`). Para deixá-las idênticas ao jogo:

1. Em um monitor 288x160 (9x5), cole `calibration.lua` em um bloco Lua e conecte o vídeo ao monitor.
2. Tire um print **de frente, sem zoom** e envie.
3. No Studio, importe/compare com `docs/calibracao/reference_preview.png` (gerado pelo próprio Studio com os mesmos comandos) e ajuste:
   - `RECT_OUTLINE_EXTRA` (drawRect ocupa w+1 ou w pixels?)
   - `CIRCLE_SEGMENTS_PER_RADIUS` / `CIRCLE_MIN_SEGMENTS` (lados dos círculos)
   - letras minúsculas e formato dos glifos (`pixelfont.py`)
