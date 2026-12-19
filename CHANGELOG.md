# Changelog

## 0.13.2 — Calibração com o jogo real (v1.15.33)
- Comparação pixel a pixel entre um print do jogo (`calibration_v2.lua`, retificado para 288x160) e o preview.
  Batem exatamente: réguas, `drawRect`/`drawRectF`, triângulos e texto.
- **Fonte real do jogo** medida para 62 caracteres (`pixelfont._MEASURED`); minúsculas aparecem como maiúsculas.
- **`drawLine` não pinta o pixel final** (início inclusivo, fim exclusivo); o rasterizador agora faz o mesmo.
- Confirmado no jogo: limite de **8192** caracteres por script.
- Novo teste `tests/test_game_capture.py` (compara com `tests/data/game_v2_lit.npz`).
- Ainda divergem: **círculos** (o jogo usa polígonos de poucos lados) e **cores** (o jogo clareia tons médios).
  Novas folhas `calibration_v3_circulos.lua` e `calibration_v3_cores.lua` em `docs/calibracao/` para medir.

## 0.13.1 — Barra de ferramentas sem espaço sobrando
- A coluna esquerda estava larga (~170 px) porque dividia o espaço com o seletor de resolução. Agora o painel
  **Monitor** fica na coluna da direita (acima de Propriedades) e **Ferramentas** ocupa uma coluna de ~65 px,
  com o título na vertical; a área de edição ganhou essa largura.
- A barra vira **linha** (separadores verticais) quando acoplada no topo ou na base, e volta a coluna na
  esquerda/direita.
- `LAYOUT_VERSION` 2: layouts salvos da 0.12/0.13.0 são descartados e voltam ao novo padrão (Janela >
  Restaurar layout padrão também funciona).
- Testes: 525 (+1 ignorado), incluindo largura da coluna e orientação nas 4 áreas.

## 0.13.0 — Barra de ferramentas com ícones
- As 7 ferramentas (Texto, Valor de sensor, Retângulo, Círculo, Linha, Barra de progresso, Medidor circular)
  agora são botões de ícone SVG próprios (36 px, ícone de 20 px), em 3 grupos separados por um filete.
  O clique continua **adicionando** o objeto (o objeto novo fica selecionado).
- **Tooltip** com nome e atalho ("Barra de progresso (B)") após 600 ms, nome acessível e dica de status.
- **Atalhos de letra:** T, N, R, C, L, B, M. Valem só com o foco na área de edição ou na barra de ferramentas;
  não disparam ao digitar nos campos do painel Propriedades nem na lista de camadas (testado).
- Botões de camada ↑ ↓ trocaram o texto Unicode por ícones SVG com tooltip.
- Ícones em `storm_ui_studio/svg_icons/*.svg` (traço de 1,5 px, `currentColor`; cor e estado trocados em
  `icons.py`). `build_windows.bat` passou a incluir a pasta no executável (`--add-data`).
- Testes: 523 (+1 ignorado). Verificação por mutação: atalhos de janela inteira e remoção do alfa dos ícones
  fazem testes falharem.
- Não verificado: o executável do PyInstaller carregando os SVGs no Windows, a espera real do tooltip com mouse
  e o foco por teclado visível (só testados fora da tela).

## 0.12.0 — Painéis modulares
- Ferramentas, Monitor, Propriedades e Camadas agora são painéis nativos do Qt (`QDockWidget`): podem ser
  arrastados para qualquer lado, redimensionados na horizontal e na vertical, destacados em janelas flutuantes,
  reencaixados, agrupados em abas (arraste um sobre o outro) e ocultados no X do painel.
- Novo menu **Janela**: mostrar/ocultar cada painel e **Restaurar layout padrão**.
- A disposição (posição, tamanho, abas, visibilidade, janela) é salva automaticamente (400 ms após cada mudança
  e ao fechar) em `QSettings`, fora do projeto `.suis` e do desfazer. Layout salvo de versão diferente
  (`LAYOUT_VERSION`) ou corrompido volta ao padrão sem erro. Painel flutuante fora de qualquer tela é trazido de volta.
- A área de edição é o widget central, com tamanho mínimo 320×240: os painéis nunca a engolem.
- O painel Propriedades rola quando fica pequeno. Resolução do monitor virou o painel "Monitor".
- Testes: 504 (+1 ignorado): estrutura padrão, mover para todas as áreas, redimensionar, flutuar/reencaixar com
  o editor funcionando, abas, menu Janela, persistência entre sessões, autosave, layout incompatível/corrompido,
  resgate de painel fora da tela.
- Não verificado: arrastar painéis com o mouse (os testes usam a API do Qt) e vários monitores no Windows real.

## 0.11.0 — Menu de contexto, atalhos, seleção múltipla e bloqueio
- **Menu de contexto** (botão direito): Duplicar, Copiar, Recortar, Colar, Excluir, Inverter horizontal/vertical,
  Trazer para frente, Enviar para trás, Bloquear/Desbloquear, Selecionar tudo; com os atalhos exibidos e itens
  desativados conforme a seleção. Botão direito em objeto não selecionado o seleciona; em objeto já selecionado
  preserva a seleção; em área vazia só aparecem Colar e Selecionar tudo.
- **Atalhos:** Ctrl+C / V / X / D / A, Delete, Ctrl+Z / Y (já existiam), Ctrl+L (bloquear), Ctrl+] / Ctrl+[
  (frente/trás), setas movem 1 px e Shift+setas 10 px (sem encaixe). Valem só com o foco na área de edição ou na
  lista de camadas: não interferem na digitação dos campos (testado).
- **Seleção múltipla real:** Ctrl+A / retângulo de seleção; arrastar move todos os desbloqueados; o painel de
  Propriedades mostra "N objetos selecionados" (somente informativo).
- **Copiar/colar/duplicar** preservam todas as propriedades, criam objetos independentes (cópia profunda, novo
  identificador interno), deslocam ~8 px (múltiplo da grade; colar de novo desloca mais) e entram no topo.
  A área de transferência do sistema recebe um JSON próprio, então dá para colar entre janelas.
- **Inverter** dentro da própria área do objeto: linha troca as extremidades; medidor espelha o ângulo inicial e
  a direção; barra de progresso ganha a opção `reverse` (cresce do lado oposto; também no Lua); retângulo/círculo
  são simétricos (nada muda); texto/valor não invertem (item desativado).
- **Bloquear:** objeto bloqueado não move, não redimensiona, não é excluído/recortado/invertido/deslocado pelas
  setas e tem o painel desativado; ainda pode ser copiado, duplicado (a cópia nasce desbloqueada) e reordenado.
  Marcado com 🔒 nas camadas; salvo no projeto (`locked`, opcional: projetos antigos abrem desbloqueados).
- Cada comando é um passo próprio de desfazer/refazer.
- Refatoração: `MainWindow._item_from_object` (criar item a partir de dicionário) é usada ao abrir projeto,
  desfazer e colar; `EditorScene.item_to_dict` ao salvar, copiar e duplicar. Lógica pura em `edit_ops.py`.
- Testes: 490 (+1 ignorado).

## 0.10.0 — Borda configurável e preenchimento sempre dentro da borda
- **Espessura da borda** (0–16 px) para retângulo, círculo e barra de progresso; **espessura da linha** (1–16 px).
  0 = sem borda. A borda cresce para dentro da caixa do objeto (a caixa nunca aumenta).
- **Preenchimento nunca passa da borda:** o círculo preenchido usava raio `min(w,h)/2`, 0,5 px maior que o do
  contorno; agora usa o mesmo raio do contorno (centro geométrico, raio `(min(w,h)-1)/2`). Teste de regressão
  verifica, para vários tamanhos e espessuras, que o primeiro e o último pixel de cada linha/coluna são borda.
- Lua: espessura 1 gera o mesmo código de antes (`drawRect`/`drawCircle`/`drawLine`); maior que 1 usa faixas de
  `drawRectF` (retângulo), anel de triângulos com o helper `arc` (círculo) e dois `drawTriangleF` (linha grossa).
- Projetos antigos abrem com espessura 1 (propriedade `stroke_w` opcional no `.suis`).
- Testes: 445 (+1 ignorado).
- Não incluído: cantos arredondados e estilos de borda (tracejado), pois o jogo não tem primitivas para isso.

## 0.9.1 — Círculo corrigido
- **Causa do círculo "torto":** o polígono tinha poucos lados (`max(8, round(r*0.6))` = 9 lados para r=15, número
  ímpar e assimétrico) e o contorno passava 1 px do retângulo do objeto (raio/centro sem a compensação de
  `RECT_OUTLINE_EXTRA` que o retângulo já tinha).
- Agora: lados = `max(16, 4*round(r/2))` (múltiplo de 4, simétrico, ~2 lados por pixel de raio) e o contorno usa
  centro `x+(w-1)/2` e raio `(min(w,h)-1)/2`, ocupando exatamente w×h pixels, igual ao retângulo.
- Lua exportado para círculos muda (ex.: `drawCircle(51.5, 19.5, 11.5)` para 24×24 em (40,8)); o preenchimento segue
  com centro e raio geométricos.
- Convenções ainda ASSUMIDAS até calibrar no jogo (`docs/calibracao`).

## 0.9.0 — Grade e encaixe configuráveis
- **Espaçamento:** 1, 2, 4, 8, 16, 32 px ou personalizado (1–256), na caixa da barra de ferramentas.
- **Três controles independentes:** *Exibir grade*, *Encaixe* (liga/desliga) e *Espaçamento*. É possível ver a
  grade sem encaixe e encaixar com a grade escondida.
- O espaçamento vale para criar, mover, redimensionar e duplicar objetos. Objetos existentes nunca são
  reposicionados ao trocar o espaçamento. Os campos X/Y do painel de Propriedades continuam livres (regra existente).
- **Alt** durante o arraste/redimensionamento move livremente, sem alterar a configuração.
- **Grade adaptativa:** em zoom afastado só são desenhados múltiplos (potências de 2) do espaçamento, com no mínimo
  6 px na tela; o encaixe continua usando o espaçamento lógico, independente do zoom.
- As preferências da grade ficam salvas entre execuções (QSettings), fora do projeto `.suis` e do desfazer;
  valores inválidos voltam ao padrão (8 px, grade e encaixe ligados).
- Testes: 289 (+1 ignorado: caso de zoom 8 que não cabe na janela offscreen).

## 0.8.0 — Medidor circular configurável
- Novas propriedades do medidor: **Ângulo inicial** (0–359°), **Abertura do arco** (0–360°) e **Direção**
  (horário / anti-horário). Convenção: 0° = direita (3 h), crescendo no sentido horário na tela.
- O trilho cobre toda a abertura; o preenchimento ocupa `abertura × porcentagem` a partir do ângulo
  inicial, na direção escolhida. Abertura 0° não desenha nada; 360° é um círculo fechado.
- Densidade de segmentos proporcional à abertura (270° mantém 32). Editor, preview e Lua usam a mesma lógica
  (`components.gauge_angles` / `gauge_segments`).
- Compatibilidade: projetos antigos abrem como 135° / 270° / horário, com Lua idêntico ao anterior.
- Testes: 260 (inclui 72 combinações de início × abertura × direção comparando o preview ao Lua executado e
  verificação de pixels do trilho/preenchimento).
- Não feito: controle visual circular (dial); os campos numéricos aceitam valores exatos.

## 0.7.0 — Colocação adaptada ao monitor e Valor de sensor personalizável
- **Colocação inicial:** novos objetos agora são centralizados dentro da resolução atual do monitor e
  têm o tamanho padrão ajustado quando o monitor é menor que o objeto (ex.: círculo/medidor/barra em
  32×32), evitando nascer fora da área visível.
- **Valor de sensor completo:**
  - **Separador configurável** (padrão `": "`); quando o rótulo fica em branco, nenhum `": "` é exibido.
  - **Dígitos inteiros** (`Auto` ou `1–12` com zeros à esquerda, ex.: `005`, `099`, `100`), além das
    casas decimais.
  - **Pré-visualização** configurável no editor (sem ir para o Lua), para testar valores como `99` e `100`.
  - **Alinhamento** (`Esquerda`, `Centralizado`, `Direita`) tanto no editor quanto no Lua gerado
    (`screen.drawText` desloca conforme `#s` em tempo de execução).
- **Compatibilidade:** projetos v2–v4 continuam abrindo normalmente; a migração do texto `"0.0"` de v0.4
  agora só roda em projetos `version <= 2` para não sobrescrever rótulos numéricos/vazios atuais.

## 0.6.0 — Compilador de vários blocos Lua + Guia de montagem
- **Divisão automática em blocos:** se o projeto passa do limite, o Lua é dividido em blocos encadeados por
  vídeo (saída de vídeo -> entrada de vídeo). A divisão é por OBJETO (nunca por contagem de caracteres),
  cada bloco leva os helpers (`pct`, `arc`) de que precisa e lê só os canais que usa. A ordem das camadas
  é preservada (blocos = faixas contíguas); só o 1º bloco limpa a tela.
- **Limite configurável** (botão "Limite por bloco": 4096 / 8192), salvo no projeto (`block_limit`).
  Fontes divergem conforme a versão do jogo; confirme o valor do seu jogo.
- **Exportar:** 1 bloco -> `display.lua`; vários -> `display_bloco1.lua`, `display_bloco2.lua`...
- **Guia de montagem** completo: sensores -> canais Composite (fio lógico, não pino físico), mesmo
  Composite em todos os blocos, cadeia de vídeo bloco a bloco até o monitor.
- Barra de status mostra nº de blocos e tamanho de cada um; aviso se um único objeto passa do limite.
- Testes: 139 (blocos encadeados executados em Lua == um bloco grande, chamada a chamada).
- Limitações: objetos não são reordenados para agrupar canais; um objeto único maior que o limite não é dividido.

## 0.5.1 — Tela pixelada igual ao jogo + atalho Delete
- **Preview pixelado:** a área da tela agora mostra o monitor como o jogo: imagem w×h de pixels duros
  (sem suavização), ampliada por vizinho mais próximo. A imagem vem das MESMAS chamadas `screen.*`
  do Lua exportado (`preview.py` + `rasterizer.py`); a grade ficou translúcida por cima.
  Fonte 4×5 própria (`pixelfont.py`), minúsculas exibidas como maiúsculas, círculos como polígonos.
- **Delete** exclui os objetos selecionados (canvas ou lista de camadas; não interfere nos campos de
  texto) e há o botão "Excluir"; Desfazer restaura.
- Contorno de retângulo/barra: o Lua emite `drawRect(x, y, w-1, h-1)` para que o contorno ocupe
  exatamente w×h pixels (convenção a validar no jogo).
- `docs/calibracao/calibration.lua` + LEIA-ME: script para calibrar no jogo as convenções assumidas
  (drawRect, círculos, glifos). Pixel idêntico não é garantido enquanto não for calibrado.
- Testes: 128 (editor × Lua executado, pixel a pixel, para barra e medidor; Delete; pixelado).
- Nota: a v0.4.1 não tem Barra/Medidor — eles existem desde a 0.5.0.

## 0.5.0 — Texto fiel ao jogo e componentes inteligentes
**Texto**
- Texto e valor de sensor usam a métrica real do jogo: fonte fixa, 5×5 px por caractere, sem margem
  interna (antes: Arial redimensionável, ~4 px deslocado do que o Lua desenha).
- Texto não tem mais alças de redimensionamento (no jogo não existe tamanho de fonte); `font_size`
  deixou de ser salvo/exportado e é ignorado em projetos antigos.
- "Valor de sensor" mostra `RÓTULO: 0.0` (casas decimais e sufixo configuráveis no painel), exatamente
  o texto que o Lua desenha. Projetos da v0.4 cujo texto era o exemplo "0.0" passam a usar o rótulo "VALUE".
- Corrigido: a exportação Lua não definia a cor de texto/valor (herdava a cor do objeto anterior).

**Componentes**
- **Barra de progresso:** horizontal/vertical; canal Composite, mínimo, máximo, pré-visualização,
  cor da barra, fundo (opcional) e borda.
- **Medidor circular:** arco de 270°; canal, mínimo, máximo, pré-visualização, espessura, cor do arco e
  trilho (opcional).
- Ambos redimensionam com alças e encaixe de 8 px, entram na lista de camadas ("Barra de progresso",
  "Medidor circular"), são salvos/abertos, entram no desfazer/refazer e no Guia de Montagem (canais).
- Painel de propriedades passa a mostrar só os campos do tipo selecionado.
- Lua: `pct()` limita o valor a 0–100% (min == max não quebra); o arco usa `drawTriangleF`;
  helpers só são emitidos quando usados.

**Infra**
- Gerador de Lua extraído para `lua_gen.py` (sem Qt); tipos/extras em `components.py`.
- Formato de projeto v4 (adiciona componentes; v2/v3 continuam abrindo).
- Testes: 108 (inclui execução do Lua em interpretador e comparação editor × Lua).

## 0.4.1 — Correções de encaixe, resolução e redimensionamento
Etapa de correção; nenhuma funcionalidade nova de componentes.

**Encaixe em grade**
- Encaixe de **8 px** (antes 1 px), aplicado **durante** o arraste, não só ao soltar.
- Funciona também no redimensionamento: só as bordas arrastadas encaixam; o canto oposto não se move.
- Desligado = posicionamento livre (sem arredondar).
- Um simples clique não desloca mais o objeto. Seleção múltipla mantém as posições relativas.
- Texto: o encaixe vale para a posição; o "tamanho" (fonte) fica em pontos inteiros.
- Novos objetos nascem alinhados à grade quando o encaixe está ligado.

**Resolução**
- A grade acompanha a resolução (antes era fixa em 288×160).
- A área de desenho é exatamente W×H: fundo preto (igual ao `drawClear` exportado), borda, e o que
  fica fora do monitor aparece escurecido. A barra de status avisa quantos objetos ficaram fora.
- **Abrir projeto e desfazer/refazer agora restauram a resolução** (antes só o texto do combo mudava).
- Projetos guardam `width`/`height` (formato v3); projetos antigos (v2, só texto) abrem normalmente;
  resolução inválida cai em 288×160 com aviso.
- Zoom ajustado automaticamente ao trocar de resolução; atalho **Ctrl+0** / botão "Ajustar zoom".

**Redimensionamento / rastros**
- Corrigido: arrastar alça de topo/esquerda deslocava o desenho do objeto sem mudar `pos`, e a
  exportação Lua/salvamento perdiam esse deslocamento. A geometria agora é sempre normalizada.
- Redimensionar texto mantém fixo o canto oposto à alça.
- Alças e contorno usam a geometria real (sem a folga da caneta); atualização por `update()` com
  `FullViewportUpdate` e sem cache, eliminando áreas não repintadas.

**Outras correções encontradas**
- X/Y do painel de propriedades não atualizavam após arrastar (editar só X reaplicava um Y velho).
- Desfazer/refazer zerava o caminho do projeto (o próximo Salvar pedia "Salvar como").
- Abrir projeto com tipo de objeto desconhecido podia selecionar o objeto errado.

**Infra**
- Lógica pura em `storm_ui_studio/geometry.py` + testes em `tests/` (pytest).
- `docs/STORMWORKS_NOTES.md`: pesquisa sobre o Lua do Stormworks para o compilador.
- `build_windows.bat`: adicionado `--paths storm_ui_studio`.

## 0.4 — Aparência e produtividade
- Corrigido repaint fantasma durante edição no canvas.
- Cor independente para borda e preenchimento em retângulos e círculos.
- Ferramenta única de retângulo, com compatibilidade para projetos antigos.
- Zoom com roda do mouse, encaixe em grade opcional e histórico de desfazer/refazer.
- Salvamento de camadas ocultas no projeto.

## 0.3 — Redimensionamento visual
- Alças de canto no canvas para redimensionar retângulos e círculos.
- Redimensionamento de texto e valores ajustando o tamanho da fonte.
- Atualização da seleção e do contorno de edição no canvas.

## 0.2 — Sistema de camadas
- Painel de camadas com seleção sincronizada com o canvas.
- Reordenação de camadas para controlar frente/trás.
- Ocultar/mostrar e renomear camadas.
- Persistência da ordem, nome e visibilidade no projeto `.suis`.
- Exportação Lua respeitando a ordem visual.

## 0.1 — primeira base executável
- Editor desktop PySide6.
- Objetos gráficos básicos e valores de Composite.
- Salvar/abrir projeto e exportar Lua inicial.
