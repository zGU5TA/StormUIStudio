-- Gerado pelo Storm UI Studio
-- Canais numéricos de entrada: veja o Guia de Montagem.
local values = {}
function onTick()
    values[1] = input.getNumber(1)
end

function onDraw()
    screen.setColor(0, 0, 0)
    screen.drawClear()
    screen.setColor(105, 217, 244)
    do local s = string.format("%.0f", values[1] or 0); screen.drawText(math.floor(18.38 - #s * 2.5 + 0.5), 12.92, s) end
    screen.setColor(105, 217, 244)
    screen.drawText(16.05, 3.95, string.format("%.0f", values[1] or 0))
    screen.setColor(105, 217, 244)
    do local s = string.format("%.0f", values[1] or 0); screen.drawText(21.05 - #s * 5, 21.55, s) end
end
