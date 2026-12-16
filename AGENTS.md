# AGENTS.md — guia para outras IAs (e pessoas) que trabalham no Storm UI Studio

Leia isto antes de mexer no código. Idioma do projeto e do usuário: **português do Brasil**.

## O que é
Editor visual (estilo Photoshop/Figma) em Python + PySide6 para montar telas de monitor do jogo
*Stormworks: Build and Rescue* sem escrever Lua. Salva projetos `.suis` (JSON) e exporta Lua para blocos do jogo.
Versão atual: ver `APP_VERSION` em `storm_ui_studio/main.py` e `CHANGELOG.md`.

## Mapa do código
| Arquivo | Papel | Qt? |
|---|---|---|
| `storm_ui_studio/main.py` | Janela, cena, view, inspetor, camadas, undo, import/export | sim |
| `geometry.py` | Grade 8 px, encaixe, redimensionar, resolução, zoom | não |
| `components.py` | Constantes e extras dos objetos (barra, medidor, valor) | não |
| `lua_gen.py` | Gera Lua: `block_code`, `compile_lua` (1 bloco), `compile_blocks` (vários) | não |
| `preview.py` | `draw_calls()`: as MESMAS chamadas `screen.*` do Lua, em Python | não |
| `rasterizer.py` + `pixelfont.py` | Rasteriza as chamadas em pixels duros (tela pixelada do jogo) | não |
| `edit_ops.py` | Copiar/colar/duplicar, inverter, área de transferência (puro) | não |
| `guide.py` | Texto do Guia de Montagem | não |
| `icons.py` + `svg_icons/` | Ícones SVG da barra de ferramentas (cor/estado via `currentColor`) | sim |
| `tests/` | pytest; `lua_harness.py` executa o Lua com `lupa` sob regras do jogo | — |
| `docs/STORMWORKS_NOTES.md`, `docs/calibracao/` | Pesquisa do jogo e script de calibração | — |

## Como rodar
```
pip install -r requirements-dev.txt
QT_QPA_PLATFORM=offscreen python -m pytest tests -q     # Linux/CI
py -m pytest tests -q                                   # Windows
python storm_ui_studio/main.py                          # abrir o app
build_windows.bat                                       # gera o .exe (PyInstaller)
```

## Princípios que NÃO podem ser quebrados
1. **Fonte única da verdade da tela:** o preview é `preview.draw_calls()` -> `rasterizer.render()`; deve gerar
   as mesmas chamadas que o Lua gerado por `lua_gen.py`. Ao mudar um, mude o outro; os testes
   (`test_preview.py`, `test_gui.py` parity) executam o Lua e exigem igualdade chamada a chamada / pixel a pixel.
2. **Regras do Stormworks:** `input.*` só em `onTick`; `screen.*` só em `onDraw`; valores passam por `values`;
   só `math/string/table/pairs/ipairs/next/tostring/tonumber`; Lua 5.3; texto fixo 4×5 px (avanço 5 px).
   Um erro aqui só aparece dentro do jogo — o harness em `tests/lua_harness.py` existe para pegá-lo antes.
3. **Blocos Lua:** limite por bloco configurável (4096/8192 — fontes divergem). Divisão **por objeto**, nunca por
   contagem de caracteres; só o 1º bloco chama `drawClear`; blocos ligados por vídeo; Composite vai a todos.
4. **Geometria:** grade de 8 px (mover e redimensionar); encaixe desligado = livre. Retângulos ficam em (0,0)
   com `pos` guardando a posição (normalizado). Não reintroduza rastros ao redimensionar.
5. **Compatibilidade de projeto:** `.suis` v2/v3/v4 devem continuar abrindo (`PROJECT_FORMAT_VERSION`).
6. **Windows:** o app é empacotado com PyInstaller (`build_windows.bat`, `--paths storm_ui_studio`); mantenha o
   fallback de import `try: from storm_ui_studio... except ImportError: from ...` em `main.py`.
7. Lógica sem Qt fica nos módulos puros (testáveis); `main.py` só liga a interface.

## Convenções ASSUMIDAS (a calibrar no jogo — não trate como verdade)
`RECT_OUTLINE_EXTRA = 1` (drawRect ocupa w+1), polígono de círculo `max(8, round(r*0.6))` lados, minúsculas como
maiúsculas, glifos próprios. Use `docs/calibracao/calibration.lua` (ver LEIA-ME) e ajuste as constantes em
`components.py` / `rasterizer.py` / `pixelfont.py`.

## Fluxo de trabalho esperado
- Etapas incrementais; uma entrega por vez; **não avance de etapa sem aprovação do usuário**.
- Valide: `py_compile`, pytest completo, e rode o app quando possível. **Nunca diga que um teste passou se não o rodou.**
- Seja honesto sobre o que não foi verificado (GUI real no Windows, .exe, comportamento no jogo).
- Atualize `README.md` e `CHANGELOG.md` a cada versão; incremente `APP_VERSION`.
- Não apague recursos existentes nem o script de build.

## Pendências conhecidas
- Calibrar preview com prints do jogo (calibration.lua).
- Confirmar limite real de caracteres por bloco (4096 vs 8192) e a ligação vídeo-entrada -> vídeo-saída no jogo.
- Reordenar objetos para agrupar canais (hoje blocos são faixas contíguas de camadas).
- Entradas bool, mais componentes, executável em Releases (ainda não solicitado).
