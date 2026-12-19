-- Storm UI Studio - CALIBRAÇÃO v3 (CORES) - monitor 288x160 (9x5 blocos).
-- Print DE FRENTE, tela cheia. Cada linha tem 17 quadrados de 16x16 px (v = 0,16,32,...,240,255):
-- 1) cinza (r=g=b=v)   2) vermelho (r=v)   3) verde (g=v)   4) azul (b=v)
-- 5) cinco cores de uso comum do Studio, na ordem: (255,128,0) (128,255,128) (0,128,255) (255,255,128) (128,128,255)
function onTick()
end

local function val(i)
    return math.min(255, i * 16)
end

function onDraw()
    screen.setColor(0, 0, 0)
    screen.drawClear()
    for i = 0, 16 do
        local v = val(i)
        local x = 6 + i * 16
        screen.setColor(v, v, v)
        screen.drawRectF(x, 8, 16, 16)
        screen.setColor(v, 0, 0)
        screen.drawRectF(x, 32, 16, 16)
        screen.setColor(0, v, 0)
        screen.drawRectF(x, 56, 16, 16)
        screen.setColor(0, 0, v)
        screen.drawRectF(x, 80, 16, 16)
    end
    local pal = {{255, 128, 0}, {128, 255, 128}, {0, 128, 255}, {255, 255, 128}, {128, 128, 255}}
    for i = 1, #pal do
        screen.setColor(pal[i][1], pal[i][2], pal[i][3])
        screen.drawRectF(6 + (i - 1) * 32, 104, 32, 16)
    end
    -- moldura de referência (serve para retificar a foto)
    screen.setColor(255, 0, 0)
    screen.drawRect(0, 0, 287, 159)
end
