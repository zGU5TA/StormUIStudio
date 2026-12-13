"""Funções puras (sem Qt) de geometria, encaixe em grade e resolução.

Ficam separadas de main.py para poderem ser testadas sem interface gráfica
(veja tests/test_geometry.py).
"""
import math
import re

GRID_SIZE = 8                              # padrão
GRID_CHOICES = (1, 2, 4, 8, 16, 32)        # espaçamentos prontos (há também o personalizado)
GRID_MIN, GRID_MAX = 1, 256
DEFAULT_RESOLUTION = (288, 160)
MAX_SCREEN_DIM = 2048

_RES_RE = re.compile(r"^\s*(\d+)\s*[×xX*]\s*(\d+)\s*$")


# --------------------------------------------------------------- grade
def normalize_grid(value, fallback=GRID_SIZE):
    """Espaçamento válido (inteiro de GRID_MIN a GRID_MAX); lixo volta ao padrão."""
    try:
        v = int(round(float(value)))
    except (TypeError, ValueError, OverflowError):
        return fallback
    return v if GRID_MIN <= v <= GRID_MAX else fallback


def visible_grid_step(grid, zoom, min_px=6.0):
    """Passo (em pixels do documento) das linhas DESENHADAS: o espaçamento lógico multiplicado
    por potências de 2 até as linhas ficarem a pelo menos `min_px` pixels na tela. O encaixe
    continua usando o espaçamento lógico."""
    grid = normalize_grid(grid)
    if zoom <= 0:
        return grid
    step = grid
    while step * zoom < min_px:
        step *= 2
    return step


# --------------------------------------------------------------- encaixe
def snap_value(value, grid=GRID_SIZE):
    """Arredonda para o múltiplo de `grid` mais próximo (metade sobe)."""
    return math.floor(value / grid + 0.5) * grid


def snap_point(x, y, enabled=True, grid=GRID_SIZE):
    if not enabled:
        return x, y
    return snap_value(x, grid), snap_value(y, grid)


def snap_drag_delta(anchor_x, anchor_y, dx, dy, enabled=True, grid=GRID_SIZE):
    """Ajusta o deslocamento de um arraste para que o objeto âncora (o que
    está sob o cursor) termine sobre a grade. Os demais objetos selecionados
    recebem o mesmo deslocamento e mantêm a posição relativa."""
    if not enabled:
        return dx, dy
    return (snap_value(anchor_x + dx, grid) - anchor_x,
            snap_value(anchor_y + dy, grid) - anchor_y)


# ---------------------------------------------------- redimensionamento
def resize_rect(rect, handle, dx, dy, snap=True, grid=GRID_SIZE, min_size=None):
    """Calcula o novo retângulo (x, y, w, h) em coordenadas de cena.

    handle: "nw", "ne", "sw" ou "se". A primeira letra é o lado vertical
    (n=topo, s=base); a segunda, o horizontal (w=esquerda, e=direita).
    Só as bordas arrastadas se movem (e encaixam na grade); as bordas
    opostas ficam exatamente onde estavam. O tamanho nunca fica menor que
    `min_size` (padrão: `grid` com encaixe, 1 sem encaixe).
    """
    if handle not in ("nw", "ne", "sw", "se"):
        raise ValueError(f"alça inválida: {handle!r}")
    x, y, w, h = rect
    if min_size is None:
        min_size = grid if snap else 1
    left, top, right, bottom = x, y, x + w, y + h

    if handle[1] == "w":
        new_left = left + dx
        limit = right - min_size
        if snap:
            new_left = snap_value(new_left, grid)
            limit = math.floor(limit / grid) * grid
        left = min(new_left, limit)
    else:
        new_right = right + dx
        limit = left + min_size
        if snap:
            new_right = snap_value(new_right, grid)
            limit = math.ceil(limit / grid) * grid
        right = max(new_right, limit)

    if handle[0] == "n":
        new_top = top + dy
        limit = bottom - min_size
        if snap:
            new_top = snap_value(new_top, grid)
            limit = math.floor(limit / grid) * grid
        top = min(new_top, limit)
    else:
        new_bottom = bottom + dy
        limit = top + min_size
        if snap:
            new_bottom = snap_value(new_bottom, grid)
            limit = math.ceil(limit / grid) * grid
        bottom = max(new_bottom, limit)

    return left, top, right - left, bottom - top


# ----------------------------------------------------------- resolução
def format_resolution(w, h):
    return f"{int(w)} × {int(h)}"


def parse_resolution(text):
    """'288 × 160' (ou '288x160') -> (288, 160). Levanta ValueError."""
    if isinstance(text, (tuple, list)) and len(text) == 2:
        w, h = int(text[0]), int(text[1])
    else:
        m = _RES_RE.match(str(text))
        if not m:
            raise ValueError(f"resolução inválida: {text!r}")
        w, h = int(m.group(1)), int(m.group(2))
    if not (1 <= w <= MAX_SCREEN_DIM and 1 <= h <= MAX_SCREEN_DIM):
        raise ValueError(f"resolução fora do limite: {w}×{h}")
    return w, h


def resolution_from_project(data):
    """Lê a resolução de um dicionário de projeto .suis.

    Aceita projetos novos (width/height), antigos (apenas o texto
    "resolution") e inválidos/ausentes (cai no padrão 288×160).
    Retorna (w, h, origem) com origem em {"size", "text", "default"}.
    """
    try:
        if "width" in data and "height" in data:
            return (*parse_resolution((data["width"], data["height"])), "size")
    except (ValueError, TypeError):
        pass
    try:
        if "resolution" in data:
            return (*parse_resolution(data["resolution"]), "text")
    except (ValueError, TypeError):
        pass
    return (*DEFAULT_RESOLUTION, "default")


# ---------------------------------------------------- colocação inicial
def _place_axis(size, screen_size, snap=True, grid=GRID_SIZE):
    """Centraliza um segmento de comprimento `size` dentro de [0, screen_size]."""
    if size >= screen_size:
        return 0
    pos = (screen_size - size) / 2
    if snap:
        pos = snap_value(pos, grid)
        if pos + size > screen_size:
            pos = math.floor((screen_size - size) / grid) * grid
    return max(0, min(pos, screen_size - size))


def initial_object_bounds(default_w, default_h, screen_w, screen_h,
                          snap=True, grid=GRID_SIZE, square=False):
    """Posição e tamanho iniciais de um novo objeto para caber no monitor.

    Centraliza na tela atual, reduz dimensões padrão maiores que o monitor
    e respeita a grade quando `snap` está ligado sem empurrar para fora.
    """
    w = min(default_w, screen_w) if default_w > 0 else 0
    h = min(default_h, screen_h) if default_h > 0 else 0
    if square and w > 0 and h > 0:
        side = min(w, h)
        w, h = side, side
    x = _place_axis(w, screen_w, snap=snap, grid=grid)
    y = _place_axis(h, screen_h, snap=snap, grid=grid)
    return x, y, w, h


# ---------------------------------------------------------------- zoom
def fit_zoom(view_w, view_h, screen_w, screen_h, margin=16,
             min_zoom=0.35, max_zoom=12.0):
    """Zoom que mostra o monitor inteiro com `margin` px de folga.
    Usa zoom inteiro quando possível (pixels nítidos)."""
    avail_w = view_w - 2 * margin
    avail_h = view_h - 2 * margin
    if avail_w <= 0 or avail_h <= 0 or screen_w <= 0 or screen_h <= 0:
        return 2.0
    zoom = min(avail_w / screen_w, avail_h / screen_h)
    if zoom >= 1:
        zoom = math.floor(zoom)
    return max(min_zoom, min(max_zoom, zoom))
