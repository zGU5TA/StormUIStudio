-- Storm UI Studio - script de CALIBRAÇÃO (monitor 288x160, 9x5 blocos).
-- Cole num bloco Lua ligado ao monitor, tire um print de frente (sem zoom/ângulo) e envie.
-- Cada grupo fica em uma região de 32 px (marcas nos cantos) para facilitar a comparação.
function onTick()
end

function onDraw()
    screen.setColor(0, 0, 0)
    screen.drawClear()
    -- 1) drawRect de tamanhos conhecidos (contorno branco) e drawRectF (verde) ao lado
    screen.setColor(255, 255, 255)
    screen.drawRect(4, 4, 10, 6)
    screen.drawRect(20, 4, 20, 10)
    screen.setColor(0, 255, 0)
    screen.drawRectF(48, 4, 10, 6)
    screen.drawRectF(64, 4, 20, 10)
    -- 2) linhas: horizontal, vertical, diagonais e ângulos suaves
    screen.setColor(255, 255, 0)
    screen.drawLine(96, 4, 126, 4)
    screen.drawLine(96, 8, 96, 30)
    screen.drawLine(100, 8, 126, 30)
    screen.drawLine(100, 30, 126, 12)
    screen.drawLine(130, 4, 190, 14)
    -- 3) círculos r=5,10,20,30 (contorno ciano e preenchido laranja)
    screen.setColor(0, 255, 255)
    screen.drawCircle(20, 60, 5)
    screen.drawCircle(50, 60, 10)
    screen.drawCircle(95, 70, 20)
    screen.drawCircle(160, 80, 30)
    screen.setColor(255, 128, 0)
    screen.drawCircleF(20, 100, 5)
    screen.drawCircleF(50, 100, 10)
    screen.drawCircleF(95, 120, 20)
    -- 4) triângulos
    screen.setColor(255, 0, 255)
    screen.drawTriangleF(210, 40, 240, 40, 210, 70)
    screen.drawTriangleF(250, 70, 280, 40, 280, 70)
    screen.drawTriangle(210, 80, 240, 80, 225, 100)
    -- 5) texto (maiúsculas, minúsculas, dígitos, símbolos)
    screen.setColor(255, 255, 255)
    screen.drawText(200, 110, "ABC abc 0123")
    screen.drawText(200, 120, ".:-+/%=() VALUE")
    screen.drawText(200, 130, "The quick fox")
    -- 6) marcas de referência nos cantos (pixel único) e contorno da tela
    screen.setColor(255, 0, 0)
    screen.drawRect(0, 0, 287, 159)
end
