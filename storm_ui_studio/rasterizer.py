"""Rasterizador de pixels (Python puro) que imita a tela do Stormworks.

Recebe a lista de chamadas `screen.*` — as MESMAS que o Lua faz — e devolve a imagem
w×h em pixels duros (sem suavização, sem antialiasing), pronta para ser ampliada por
vizinho mais próximo.

Convenções (todas num só lugar para serem calibradas com docs/calibracao):
* pixel (i, j) cobre [i, i+1) × [j, j+1); regra de preenchimento = centro do pixel;
* drawRect: contorno de 1 px que ocupa (w+RECT_OUTLINE_EXTRA)×(h+RECT_OUTLINE_EXTRA);
* drawCircle/drawCircleF: o jogo desenha polígonos, não círculos perfeitos — aqui um
  polígono com max(16, 4*round(r*2/4)) lados (múltiplo de 4);
* drawLine: Bresenham entre os pontos arredondados; o ponto inicial é pintado e o FINAL NÃO
  (medido no jogo: drawLine(100,12,130,12) acende x=100..129);
* drawText: glifos 4×5 com avanço de 5 px, canto superior esquerdo em (x, y).
Detalhes que dependem da GPU/driver no jogo (arredondamento de formas preenchidas) não
são reproduzíveis com certeza absoluta.
"""
import math

try:
    from storm_ui_studio.pixelfont import glyph, CHAR_W
    from storm_ui_studio.components import RECT_OUTLINE_EXTRA, circle_segment_count
except ImportError:
    from pixelfont import glyph, CHAR_W
    from components import RECT_OUTLINE_EXTRA, circle_segment_count

# Polígono com nº de lados múltiplo de 4 (simétrico nos 4 quadrantes, vértices nos pontos
# cardeais): ~2 lados por pixel de raio, no mínimo 16. Valores ASSUMIDOS: calibrar no jogo.
CIRCLE_MIN_SEGMENTS = 16
CIRCLE_SEGMENTS_PER_RADIUS = 2.0


def _round(v):
    return int(math.floor(v + 0.5))


def circle_segments(r):
    return circle_segment_count(r)


def circle_points(cx, cy, r):
    n = circle_segments(r)
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n))
            for i in range(n)]


class Framebuffer:
    def __init__(self, width, height):
        self.w, self.h = int(width), int(height)
        self.px = bytearray(self.w * self.h * 4)
        self.color = (255, 255, 255)
        self.clear((0, 0, 0))

    # ------------------------------------------------------------ básico
    def clear(self, color):
        r, g, b = color
        self.px[:] = bytes((r, g, b, 255)) * (self.w * self.h)

    def set_pixel(self, x, y):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 4
            r, g, b = self.color
            self.px[i:i + 4] = bytes((r, g, b, 255))

    def get_pixel(self, x, y):
        i = (y * self.w + x) * 4
        return tuple(self.px[i:i + 3])

    def _span(self, y, x0, x1):
        """Preenche [x0, x1) na linha y (índices inteiros, com recorte)."""
        if y < 0 or y >= self.h:
            return
        x0, x1 = max(0, x0), min(self.w, x1)
        if x1 <= x0:
            return
        r, g, b = self.color
        i = (y * self.w + x0) * 4
        self.px[i:i + (x1 - x0) * 4] = bytes((r, g, b, 255)) * (x1 - x0)

    # ------------------------------------------------------------ formas
    def rect_f(self, x, y, w, h):
        x0, x1 = math.ceil(x - 0.5), math.ceil(x + w - 0.5)
        y0, y1 = math.ceil(y - 0.5), math.ceil(y + h - 0.5)
        for j in range(max(0, y0), min(self.h, y1)):
            self._span(j, x0, x1)

    def rect(self, x, y, w, h):
        x0, y0 = _round(x), _round(y)
        x1 = _round(x + w + RECT_OUTLINE_EXTRA - 1)   # último pixel (inclusive)
        y1 = _round(y + h + RECT_OUTLINE_EXTRA - 1)
        if x1 < x0 or y1 < y0:
            return
        self._span(y0, x0, x1 + 1)
        self._span(y1, x0, x1 + 1)
        for j in range(y0 + 1, y1):
            self.set_pixel(x0, j)
            self.set_pixel(x1, j)

    def line(self, x1, y1, x2, y2):
        x1, y1, x2, y2 = _round(x1), _round(y1), _round(x2), _round(y2)
        dx, dy = abs(x2 - x1), -abs(y2 - y1)
        sx, sy = (1 if x1 < x2 else -1), (1 if y1 < y2 else -1)
        err = dx + dy
        if x1 == x2 and y1 == y2:
            self.set_pixel(x1, y1)                 # linha de comprimento 0: 1 px (não medido)
            return
        for _ in range(dx - dy + 2):
            if x1 == x2 and y1 == y2:
                break                              # extremo final exclusivo (medido no jogo)
            self.set_pixel(x1, y1)
            e2 = 2 * err
            if e2 >= dy:
                err += dy; x1 += sx
            if e2 <= dx:
                err += dx; y1 += sy

    def polygon_f(self, pts):
        """Preenche polígono simples pela regra do centro do pixel."""
        if len(pts) < 3:
            return
        ymin = min(p[1] for p in pts)
        ymax = max(p[1] for p in pts)
        n = len(pts)
        for j in range(max(0, math.ceil(ymin - 0.5)), min(self.h, math.ceil(ymax - 0.5))):
            yc = j + 0.5
            xs = []
            for k in range(n):
                (xa, ya), (xb, yb) = pts[k], pts[(k + 1) % n]
                if (ya <= yc < yb) or (yb <= yc < ya):
                    xs.append(xa + (yc - ya) * (xb - xa) / (yb - ya))
            xs.sort()
            for a in range(0, len(xs) - 1, 2):
                self._span(j, math.ceil(xs[a] - 0.5), math.ceil(xs[a + 1] - 0.5))

    def triangle_f(self, x1, y1, x2, y2, x3, y3):
        self.polygon_f([(x1, y1), (x2, y2), (x3, y3)])

    def circle_f(self, cx, cy, r):
        self.polygon_f(circle_points(cx, cy, r))

    def circle(self, cx, cy, r):
        pts = circle_points(cx, cy, r)
        for i, (xa, ya) in enumerate(pts):
            xb, yb = pts[(i + 1) % len(pts)]
            self.line(xa, ya, xb, yb)

    def triangle(self, x1, y1, x2, y2, x3, y3):
        self.line(x1, y1, x2, y2); self.line(x2, y2, x3, y3); self.line(x3, y3, x1, y1)

    def text(self, x, y, s):
        ox, oy = _round(x), _round(y)
        for i, ch in enumerate(str(s)):
            for row, bits in enumerate(glyph(ch)):
                for col, c in enumerate(bits):
                    if c == "X":
                        self.set_pixel(ox + i * CHAR_W + col, oy + row)


def render(calls, width, height):
    """Executa as chamadas screen.* e devolve (bytes RGBA, w, h)."""
    fb = Framebuffer(width, height)
    for c in calls:
        name, a = c[0], c[1:]
        if name == "setColor":
            fb.color = tuple(max(0, min(255, int(round(v)))) for v in a[:3])
        elif name == "drawClear":
            fb.clear(fb.color)
        elif name == "drawRectF":
            fb.rect_f(*a[:4])
        elif name == "drawRect":
            fb.rect(*a[:4])
        elif name == "drawLine":
            fb.line(*a[:4])
        elif name == "drawCircleF":
            fb.circle_f(*a[:3])
        elif name == "drawCircle":
            fb.circle(*a[:3])
        elif name == "drawTriangleF":
            fb.triangle_f(*a[:6])
        elif name == "drawTriangle":
            fb.triangle(*a[:6])
        elif name == "drawText":
            fb.text(a[0], a[1], a[2])
    return bytes(fb.px), width, height
