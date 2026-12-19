-- Storm UI Studio - CALIBRAÇÃO v3 (CÍRCULOS) - monitor 288x160 (9x5 blocos).
-- Mesmo procedimento da v2: print DE FRENTE, tela cheia, sem zoom. Veja LEIA-ME.md.
-- Contornos (ciano) e preenchidos (amarelo-alaranjado) de r = 1 a 24, todos com centro inteiro.
-- Linha a: contorno r=9..16 | linha b: contorno r=1..8 | linha c: cheio r=1..8 | linha d: cheio r=9..16
-- direita: contorno r=24 (em cima) e cheio r=24 (no meio) | embaixo: r=18,19,20 contorno e cheio.
function onTick()
end

local function row(y, r0, r1, filled)
    local x = 6
    for r = r0, r1 do
        local cx = x + r
        if filled then screen.drawCircleF(cx, y, r) else screen.drawCircle(cx, y, r) end
        x = cx + r + 4
    end
end

function onDraw()
    screen.setColor(0, 0, 0)
    screen.drawClear()
    screen.setColor(0, 255, 255)
    row(22, 9, 16, false)
    row(50, 1, 8, false)
    screen.setColor(255, 255, 0)
    row(70, 1, 8, true)
    row(98, 9, 16, true)
    screen.setColor(0, 255, 255)
    screen.drawCircle(262, 31, 24)
    screen.drawCircle(24, 139, 18)
    screen.drawCircle(70, 139, 19)
    screen.drawCircle(118, 139, 20)
    screen.setColor(255, 255, 0)
    screen.drawCircleF(262, 85, 24)
    screen.drawCircleF(170, 139, 18)
    screen.drawCircleF(215, 139, 19)
    screen.drawCircleF(262, 139, 20)
    -- moldura de referência (mesma da v2: serve para retificar a foto)
    screen.setColor(255, 0, 0)
    screen.drawRect(0, 0, 287, 159)
end
