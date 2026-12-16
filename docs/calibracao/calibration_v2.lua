-- Storm UI Studio - CALIBRAÇÃO v2 (monitor 288x160, 9x5 blocos).
-- Cole num bloco Lua ligado ao monitor, tire um print DE FRENTE, sem zoom nem ângulo, em tela cheia
-- (quanto maior o monitor na imagem, melhor), e envie. Veja LEIA-ME.md.
-- Réguas cinza: marcas a cada 8 px (curtas) e 32 px (longas) no topo e à esquerda, para ler coordenadas.
function onTick()
end

function onDraw()
    screen.setColor(0, 0, 0)
    screen.drawClear()
    -- 0) réguas (drawRectF de 1 px) e barra vermelha de alinhamento vertical do texto
    screen.setColor(128, 128, 128)
    for x = 8, 280, 8 do
        screen.drawRectF(x, 1, 1, (x % 32 == 0) and 6 or 3)
    end
    for y = 8, 152, 8 do
        screen.drawRectF(1, y, (y % 32 == 0) and 6 or 3, 1)
    end
    -- 1) drawRect (branco) e drawRectF (verde) de tamanhos 1,2,3,4,6 e 9x5: mede w ou w+1
    local sizes = {1, 2, 3, 4, 6}
    local x = 12
    for i = 1, #sizes do
        local s = sizes[i]
        screen.setColor(255, 255, 255)
        screen.drawRect(x, 12, s, s)
        screen.setColor(0, 255, 0)
        screen.drawRectF(x, 24, s, s)
        x = x + s + 8
    end
    screen.setColor(255, 255, 255)
    screen.drawRect(x, 12, 9, 5)
    screen.setColor(0, 255, 0)
    screen.drawRectF(x, 24, 9, 5)
    -- 2) linhas: horizontal (30 px de x), vertical, diagonais 45 graus e ângulos suaves
    screen.setColor(255, 255, 0)
    screen.drawLine(100, 12, 130, 12)
    screen.drawLine(100, 16, 100, 38)
    screen.drawLine(104, 16, 130, 38)
    screen.drawLine(104, 38, 130, 20)
    screen.drawLine(134, 12, 190, 24)
    screen.drawLine(134, 28, 190, 30)
    -- 3) círculos: contorno ciano (r = 1,2,3,5,10,20,30) e preenchido laranja (r = 1,2,3,5,10,20)
    screen.setColor(0, 255, 255)
    screen.drawCircle(14, 54, 1)
    screen.drawCircle(24, 54, 2)
    screen.drawCircle(36, 54, 3)
    screen.drawCircle(52, 54, 5)
    screen.drawCircle(82, 58, 10)
    screen.drawCircle(125, 64, 20)
    screen.drawCircle(168, 105, 30)
    screen.setColor(255, 128, 0)
    screen.drawCircleF(14, 90, 1)
    screen.drawCircleF(24, 90, 2)
    screen.drawCircleF(36, 90, 3)
    screen.drawCircleF(52, 90, 5)
    screen.drawCircleF(82, 100, 10)
    screen.drawCircleF(60, 132, 20)
    -- 4) triângulos (preenchidos e contorno)
    screen.setColor(255, 0, 255)
    screen.drawTriangleF(212, 12, 242, 12, 212, 42)
    screen.drawTriangleF(252, 42, 282, 12, 282, 42)
    screen.drawTriangle(214, 46, 234, 46, 224, 58)
    -- 5) texto: o canto superior esquerdo de cada linha é (205, y); barra vermelha em x=201
    screen.setColor(255, 0, 0)
    screen.drawRectF(201, 66, 1, 5)
    screen.setColor(255, 255, 255)
    screen.drawText(205, 66, "ABCDEFGHIJKLM")
    screen.drawText(205, 74, "NOPQRSTUVWXYZ")
    screen.drawText(205, 82, "abcdefghijklm")
    screen.drawText(205, 90, "nopqrstuvwxyz")
    screen.drawText(205, 98, "0123456789")
    screen.drawText(205, 106, ".,:;-+/%=()!?")
    screen.drawText(205, 114, "_'<>[]{}#$&*@")
    screen.drawText(205, 122, "The quick fox")
    screen.drawText(205, 130, "VALUE: 12.5 C")
    -- régua do texto: uma marca a cada 5 px (largura de caractere) sob as linhas
    screen.setColor(128, 128, 128)
    for i = 0, 13 do
        screen.drawRectF(205 + 5 * i, 140, 1, 2)
    end
    -- 6) contorno da tela inteira (drawRect 287x159: deve caber exatamente em 288x160)
    screen.setColor(255, 0, 0)
    screen.drawRect(0, 0, 287, 159)
end
