# Notas técnicas — Lua do Stormworks (base para o compilador)

Pesquisa feita em dezembro/2026 em fontes públicas. **Nada aqui foi validado dentro do jogo.**
Cada item traz o grau de confiança e a fonte; o que estiver como "a validar" deve ser testado no
Stormworks antes de virar regra do compilador.

## Estrutura de um bloco Lua (microcontrolador)

| Fato | Confiança | Fonte |
|---|---|---|
| O bloco Lua tem 2 entradas (Composite e Vídeo) e 2 saídas (Composite e Vídeo). | Alta | [Wiki oficial — Lua Programming](https://stormworks.fandom.com/wiki/Wiki/Building/Lua_Programming) |
| `onTick()` roda a cada tick lógico (~60/s); é o **único** lugar onde `input.*` / `output.*` funcionam. Chamar `screen.*` ali não tem efeito/dá erro. | Alta | [Wiki — Special Advice for Lua](https://stormworks.fandom.com/wiki/Wiki/Guides/Lua/Special_Advice_for_Lua), [wikiwiki.jp](https://wikiwiki.jp/sbarjp/Lua%E3%82%B9%E3%82%AF%E3%83%AA%E3%83%97%E3%83%88) |
| `onDraw()` roda a cada quadro, **uma vez por monitor** ligado; `input.*` / `output.*` não funcionam ali. Valores lidos em `onTick` devem ser guardados em variáveis. | Alta | mesmas |
| Limite de tempo: ~16 ms por chamada para não atrasar; acima de 100 ms o resultado é descartado. | Média | Wiki — Special Advice |
| Bibliotecas Lua disponíveis: `pairs, ipairs, next, tostring, tonumber, math, table, string`. (`string.format` existe; `math.atan2` **não**: usar `math.atan(y, x)`.) | Alta | Wiki oficial; Special Advice |
| Lua 5.3. | Média | [Steam — Microcontroller Lua video](https://steamcommunity.com/app/573090/discussions/0/1649919326316112777/) |
| Ao despawnar/respawnar o veículo, variáveis Lua reiniciam; só componentes Memory persistem. | Alta | Special Advice |

## Limite de caracteres — **divergência a resolver**

* O pedido do projeto fixa **8.192** caracteres por bloco.
* As fontes que encontrei (wiki oficial e thread da Steam com resposta de um desenvolvedor)
  citam **4.096**: [wiki](https://stormworks.fandom.com/wiki/Wiki/Building/Lua_Programming),
  [Steam](https://steamcommunity.com/app/573090/discussions/0/2574320091916447805).
  Podem estar desatualizadas (o texto da thread é antigo).
* **Decisão:** manter 8.192 como padrão (é o requisito do projeto), mas o limite deve ser
  **configurável** no compilador. Confirmar no jogo qual valor a versão atual aceita.

## Canais Composite

* 32 canais numéricos (`input.getNumber(1..32)`) e 32 booleanos (`input.getBool(1..32)`) por
  entrada; o mesmo para saída (`output.setNumber/Bool(1..32)`). — [wikiwiki.jp](https://wikiwiki.jp/sbarjp/Lua%E3%82%B9%E3%82%AF%E3%83%AA%E3%83%97%E3%83%88) (confiança média)
* Cada componente lógico leva 1 tick; sinais por caminhos diferentes podem chegar defasados
  (às vezes é preciso atrasar um caminho 1 tick). — Special Advice

## Vários blocos Lua e vídeo

* Para desenhar numa tela com mais de um bloco Lua, liga-se a **saída de vídeo** de um à
  **entrada de vídeo** do seguinte ("Simply connect the video out of LUA #1 to the video in of
  LUA #2", pode-se encadear quantos forem necessários). — [Steam — More LUA codes on one screen](https://steamcommunity.com/app/573090/discussions/0/3581993633020880130/)
* O vídeo de entrada funciona como camada de fundo: o script desenha por cima e **não** consegue
  ler o conteúdo; transparência é possível com o alfa de `screen.setColor`. — [Steam](https://steamcommunity.com/app/573090/discussions/0/1649919326316112777/)
* Os scripts **não compartilham variáveis**; dados passam por Composite (ou são recalculados).
  Como `onDraw` não lê Composite, **cada bloco que desenha precisa receber por Composite (em
  `onTick`) os valores de que depende**.
* Consequência para o compilador: a divisão é por **camada de vídeo + dependência de dados**,
  não por tamanho de texto. Ordem de empilhamento = ordem da cadeia de vídeo.
  *(A validar no jogo: ordem de camadas, e se o monitor deve ficar ligado ao último bloco.)*

## API de tela (`screen`)

`setColor(r,g,b[,a])`, `drawClear()`, `drawLine(x1,y1,x2,y2)`, `drawCircle/drawCircleF(x,y,r)`,
`drawRect/drawRectF(x,y,w,h)`, `drawTriangle/drawTriangleF(...)`, `drawText(x,y,texto)`,
`drawTextBox(x,y,w,h,texto,h_align,v_align)`, `getWidth()`, `getHeight()`.
Fonte: [wikiwiki.jp](https://wikiwiki.jp/sbarjp/Lua%E3%82%B9%E3%82%AF%E3%83%AA%E3%83%97%E3%83%88),
[gist](https://gist.github.com/thiemok/bb38634b60e6a240243ea488c73e17a1).

* **Texto:** fonte fixa, caractere de **4×5 px** — não existe tamanho de fonte em `drawText`.
  ([filp/stormworks-screen-api](https://www.github.com/filp/stormworks-screen-api), [wikiwiki.jp](https://wikiwiki.jp/sbarjp/Lua%E3%82%B9%E3%82%AF%E3%83%AA%E3%83%97%E3%83%88))
  ⇒ o redimensionamento de texto por tamanho de fonte do editor **não tem equivalente no Lua**
  (ver "Pendências").
* **Resolução:** de 32×32 até 288×160; use `getWidth()/getHeight()` porque o tamanho varia por
  monitor. ([Image to Lua](https://mrlennyn.github.io/imagetolua/help.html))
* Origem (0,0) no canto superior esquerdo (convenção do jogo; não encontrei fonte explícita).
* Sem confirmação: se `drawRect` desenha `w`×`h` ou `w+1`×`h+1` pixels. **Validar no jogo** antes
  de o compilador gerar bordas encostadas na margem da tela.

## Pinos físicos × canais Composite (para o guia de montagem)

São coisas distintas e o guia deve separá-las:

* **Sensor / pino físico:** nó do componente físico no veículo (onde o sensor é ligado por
  cabo ou nó elétrico).
* **Canal Composite:** índice (1–32) dentro do sinal Composite que entra/sai do bloco Lua.
* Fluxo típico: sensor → (pino físico) → bloco Composite Write (escolhe o canal) → cabo composite
  → entrada Composite do bloco Lua; saída de vídeo do último bloco Lua → entrada de vídeo do monitor.
  (Composite Write grava a partir de um canal inicial; Composite Read lê um canal por bloco —
  [Steam](https://steamcommunity.com/app/573090/discussions/0/2251182852555047515).)
* **Ainda não pesquisado/validado:** a lista de componentes (sensores) do jogo e o nome exato de
  cada pino. Fica para a etapa do guia de montagem.

## Pendências levantadas por esta pesquisa

1. Confirmar limite real (4.096 × 8.192) e tornar configurável.
2. ~~Texto~~ — **resolvido na v0.5.0**: célula de 5×5 px, sem redimensionar, sem margem. Falta apenas
   usar a fonte bitmap real do jogo (hoje os glifos são aproximados por uma fonte do sistema).
3. Validar no jogo se `drawRect` desenha `w`×`h` ou `w+1`×`h+1` pixels (afeta bordas de barra/retângulo).
4. Validar no jogo a cadeia de vídeo entre blocos e a ordem das camadas.

## Preview pixelado (0.5.1) — convenções assumidas, a calibrar no jogo
drawRect ocupa (w+1)×(h+1); círculos são polígonos com max(8, round(r*0.6)) lados; minúsculas como
maiúsculas; glifos próprios 4×5. Use `docs/calibracao/calibration.lua` e ajuste as constantes.
