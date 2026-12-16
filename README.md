# Storm UI Studio — v0.7.0

Editor visual desktop para criar interfaces dos monitores do **Stormworks: Build and Rescue** e
exportar o Lua correspondente, sem precisar escrever código.

## Requisitos
- Windows 10/11 64-bit
- Python 3.10 ou superior

## Executar
```powershell
py -m pip install -r requirements.txt
py storm_ui_studio/main.py
```
ou dê dois cliques em `run_windows.bat`.

## Gerar o executável (.exe)
Dê dois cliques em `build_windows.bat` (Python no PATH). O resultado fica em
`dist\Storm UI Studio\Storm UI Studio.exe`. A compilação precisa ser feita no Windows.

## O que já funciona
- Texto, valor de sensor, retângulo, círculo e linha.
- **Componentes inteligentes** (cada um com canal Composite, mínimo/máximo, cores, redimensionamento,
  camada própria e Lua funcional):
  - **Barra de progresso** — horizontal ou vertical; cores da barra, do fundo e da borda.
  - **Medidor circular** — arco de 270° (começa embaixo à esquerda, sentido horário); cores do arco e do
    trilho; espessura configurável.
  - "Pré-visualização" define o valor mostrado no editor (não vai para o Lua).
- **Texto fiel ao jogo:** fonte fixa (célula de 5×5 px por caractere), sem redimensionar e sem margem
  interna; a posição do objeto é exatamente o (x, y) do `screen.drawText`. "Valor de sensor" permite
  personalizar rótulo, separador (omitido quando o rótulo fica em branco), dígitos inteiros (zeros à
  esquerda), casas decimais, sufixo, pré-visualização no editor e alinhamento (esquerda, centralizado ou
  direita).
- Novos objetos nascem centralizados dentro da resolução atual do monitor (ajustando o tamanho padrão
  quando o monitor é menor que o objeto).
- Camadas: ordem, ocultar/mostrar, renomear.
- Redimensionamento por alças; cores independentes de borda e preenchimento.
- **Encaixe em grade de 8 px** (ligado por padrão; desligado = posição livre), na movimentação e no
  redimensionamento.
- **Resolução do monitor** (32×32 … 288×160): grade e área de desenho seguem a resolução; abrir projeto
  restaura a resolução salva.
- Zoom (roda do mouse; Ctrl+0 ajusta ao monitor), desfazer/refazer (Ctrl+Z / Ctrl+Y).
- Salvar/abrir projetos `.suis` (JSON; projetos antigos continuam abrindo).
- Exportação Lua (um único script) e guia de montagem básico.

## Limitações conhecidas
- A exportação ainda gera **um único bloco Lua** (aviso se passar do limite). O compilador multibloco
  (distribuição entre blocos por dependência/vídeo) é a próxima etapa grande.
- O guia de montagem lista canais Composite e quem os usa, mas ainda não tem pinagem física de sensores.
- Os **glifos** do texto no editor são uma aproximação (fonte monoespaçada do sistema); as **medidas**
  (5×5 px por caractere) são as do jogo.
- O medidor desenha o arco com triângulos (`drawTriangleF`); o jogo não tem primitiva de arco.
- Limite de 8.192 caracteres por bloco é o requisito do projeto, mas fontes públicas citam 4.096;
  precisa ser confirmado no jogo (veja `docs/STORMWORKS_NOTES.md`).
- Projetos com componentes (formato v4) abertos numa versão anterior ignoram os componentes.

## Testes
```powershell
py -m pip install -r requirements-dev.txt
py -m pytest tests -v
```
- `tests/test_geometry.py` — lógica pura (encaixe, redimensionamento, resolução).
- `tests/test_lua_gen.py` — o Lua gerado é **executado** (lupa) sob as regras do Stormworks:
  `screen.*` só em `onDraw`, `input.*` só em `onTick`, só as bibliotecas do jogo.
- `tests/test_gui.py` — interface em modo offscreen com mouse simulado, inclusive comparação
  pixel a pixel entre o editor e o Lua executado.
Rastros visuais e o `.exe` só se confirmam no Windows real.

## Estrutura
```
storm_ui_studio/main.py       interface (PySide6): itens, cena, canvas, inspetor, janela
storm_ui_studio/geometry.py   lógica pura: grade, resize, resolução, zoom
storm_ui_studio/components.py lógica pura: tipos de objeto, extras padrão, texto 5×5, fração min/max
storm_ui_studio/lua_gen.py    gerador de Lua (sem Qt)
storm_ui_studio/icons.py      ícones SVG (QIcon por estado); SVGs em storm_ui_studio/svg_icons/
tests/                        pytest
docs/STORMWORKS_NOTES.md      pesquisa sobre o Lua/API do Stormworks
```

## Nota sobre dividir o Lua entre blocos
`onTick()` lê Composite e `onDraw()` desenha; uma não enxerga a outra. A divisão **não** pode ser
feita cortando o texto: cada bloco precisa receber por Composite os dados de que seus desenhos
dependem, e os blocos se encadeiam pela **saída/entrada de vídeo**. Detalhes e fontes em
`docs/STORMWORKS_NOTES.md`.


## v0.5.1 — Preview pixelado e Delete
A tela do editor é desenhada em pixels duros como o monitor do Stormworks. Atalho **Delete** exclui a
seleção. Para calibrar o preview com o jogo veja `docs/calibracao/LEIA-ME.md`.


## v0.6.0 — Vários blocos Lua
Projetos grandes são divididos em blocos Lua encadeados por vídeo; "Guia de montagem" explica as ligações.
O limite por bloco (4096/8192) é configurável na barra de ferramentas.


## v0.7.0 — Colocação adaptada ao monitor e Valor de sensor completo
Novos objetos nascem centralizados e ajustados ao tamanho do monitor atual (evitando aparecer fora em
telas pequenas como 32×32). "Valor de sensor" ganhou separador configurável (sem `: ` sobrando com
rótulo vazio), dígitos mínimos com zeros à esquerda, valor de pré-visualização e alinhamento (esquerda,
centralizado ou direita).


## v0.13.0 — Barra de ferramentas com ícones
As 7 ferramentas são ícones SVG com tooltip e atalhos de letra: **T** texto, **N** valor de sensor,
**R** retângulo, **C** círculo, **L** linha, **B** barra de progresso, **M** medidor circular. Os atalhos
só valem com o foco na área de edição ou na barra de ferramentas (não interferem na digitação).
