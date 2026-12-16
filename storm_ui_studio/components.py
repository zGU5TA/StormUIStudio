"""Definições puras (sem Qt) dos objetos e componentes inteligentes."""

# Texto do jogo: caractere de 4×5 px com 1 px de espaço => célula de 5×5.
CHAR_W = 5
CHAR_H = 5

# drawRect(x, y, w, h) desenha um contorno que ocupa (w+1)×(h+1) pixels (idioma comum
# `screen.drawRect(0, 0, W-1, H-1)` para contornar a tela). A VALIDAR com docs/calibracao.
# O gerador de Lua emite w-EXTRA / h-EXTRA para que o contorno ocupe exatamente w×h.
RECT_OUTLINE_EXTRA = 1

def circle_outline_args(x, y, w, h):
    """(cx, cy, r) do CONTORNO de um círculo para ele ocupar exatamente w×h pixels.
    Os pixels vão de x a x+w-1, então o centro é x+(w-1)/2 e o raio (min(w,h)-1)/2
    (mesma convenção de RECT_OUTLINE_EXTRA do retângulo). O preenchimento usa o
    centro geométrico x+w/2 e raio min(w,h)/2."""
    e = RECT_OUTLINE_EXTRA
    return x + (w - e) / 2, y + (h - e) / 2, max(0.0, (min(w, h) - e) / 2)


MAX_STROKE_W = 16
STROKE_KINDS = ("rect", "circle", "line", "progress")      # objetos com espessura de borda/linha


def normalize_stroke_w(value, kind="rect"):
    """Espessura da borda (inteiro). 0 = sem borda (não vale para linha: mínimo 1)."""
    try:
        v = int(round(float(value)))
    except (TypeError, ValueError, OverflowError):
        v = 1
    return max(1 if kind == "line" else 0, min(MAX_STROKE_W, v))


def circle_segment_count(r):
    """Lados do polígono que representa um círculo de raio r: múltiplo de 4 (simétrico),
    ~2 por pixel de raio, mínimo 16. Valor ASSUMIDO: calibrar no jogo."""
    return max(16, 4 * int(abs(r) * 2.0 / 4 + 0.5))


def circle_fill_args(x, y, w, h):
    """(cx, cy, r) do PREENCHIMENTO: centro geométrico e o mesmo raio do contorno de 1 px,
    para o preenchimento nunca passar da borda."""
    e = RECT_OUTLINE_EXTRA
    return x + w / 2, y + h / 2, max(0.0, (min(w, h) - e) / 2)


def circle_ring_args(x, y, w, h, t):
    """(cx, cy, r_interno, r_externo, lados) do anel de borda de espessura t (>1): ocupa
    exatamente a caixa w×h por dentro."""
    r_out = min(w, h) / 2
    return x + w / 2, y + h / 2, max(0.0, r_out - t), r_out, circle_segment_count(r_out)


def border_bands(x, y, w, h, t):
    """Retângulos (x, y, w, h) que formam a borda de espessura t por DENTRO da caixa."""
    t = min(t, w / 2, h / 2)
    if t <= 0:
        return []
    if 2 * t >= min(w, h):
        return [(x, y, w, h)]
    return [(x, y, w, t), (x, y + h - t, w, t), (x, y + t, t, h - 2 * t), (x + w - t, y + t, t, h - 2 * t)]


def line_quad(x1, y1, x2, y2, t):
    """Dois triângulos (6 pontos cada) de uma linha grossa de espessura t, ou None se degenerada."""
    import math
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy)
    if length == 0:
        return None
    nx, ny = -dy / length * t / 2, dx / length * t / 2
    a, b = (x1 + nx, y1 + ny), (x1 - nx, y1 - ny)
    c, d = (x2 - nx, y2 - ny), (x2 + nx, y2 + ny)
    return [a + b + c, a + c + d]


CHANNEL_KINDS = ("value", "progress", "gauge")      # objetos ligados a um canal Composite

# Ferramentas da barra: (tipo, nome, atalho de uma letra, arquivo do ícone). A ordem é a da barra;
# os grupos (texto/valor, formas, componentes) são separados por um filete.
TOOL_SPECS = (
    ("text", "Texto", "T", "text"),
    ("value", "Valor de sensor", "N", "value"),
    ("rect", "Retângulo", "R", "rect"),
    ("circle", "Círculo", "C", "circle"),
    ("line", "Linha", "L", "line"),
    ("progress", "Barra de progresso", "B", "progress"),
    ("gauge", "Medidor circular", "M", "gauge"),
)
TOOL_GROUPS = (("text", "value"), ("rect", "circle", "line"), ("progress", "gauge"))

RESIZABLE_KINDS = ("rect", "circle", "progress", "gauge")
VALUE_ALIGNS = ("left", "center", "right")

DEFAULT_COLOR = "#69D9F4"
DEFAULT_TRACK = "#1B3038"

GAUGE_START_DEG = 135.0   # canto inferior esquerdo (y para baixo, sentido horário)
GAUGE_SWEEP_DEG = 270.0
GAUGE_SEGMENTS = 32
GAUGE_DIRECTIONS = ("cw", "ccw")   # horário / anti-horário


def default_extra(kind):
    if kind == "value":
        return {
            "decimals": 1,
            "digits": 0,
            "separator": ": ",
            "suffix": "",
            "align": "left",
            "preview": 0.0,
        }
    if kind == "progress":
        return {"min": 0.0, "max": 100.0, "preview": 60.0, "orientation": "horizontal", "reverse": False}
    if kind == "gauge":
        return {"min": 0.0, "max": 100.0, "preview": 60.0, "thickness": 4.0,
                "start_deg": GAUGE_START_DEG, "sweep_deg": GAUGE_SWEEP_DEG, "direction": "cw"}
    return {}


def merged_extra(kind, extra):
    """Extra salvo + padrões (projetos antigos/incompletos continuam abrindo)."""
    result = default_extra(kind)
    if isinstance(extra, dict):
        result.update({k: v for k, v in extra.items() if k in result})
    if kind == "value":
        result["decimals"] = max(0, int(result["decimals"]))
        result["digits"] = max(0, int(result["digits"]))
        result["separator"] = "" if result["separator"] is None else str(result["separator"])
        result["suffix"] = "" if result["suffix"] is None else str(result["suffix"])
        if result["align"] not in VALUE_ALIGNS:
            result["align"] = "left"
        try:
            result["preview"] = float(result["preview"])
        except (TypeError, ValueError):
            result["preview"] = 0.0
    if kind == "gauge":
        def num(key, fallback):
            try:
                v = float(result[key])
                return v if v == v else fallback          # NaN -> padrão
            except (TypeError, ValueError):
                return fallback
        result["start_deg"] = num("start_deg", GAUGE_START_DEG) % 360.0
        result["sweep_deg"] = max(0.0, min(360.0, num("sweep_deg", GAUGE_SWEEP_DEG)))
        if result["direction"] not in GAUGE_DIRECTIONS:
            result["direction"] = "cw"
    return result


def gauge_angles(extra):
    """(início, varredura com sinal) em radianos, arredondados a 4 casas como no Lua gerado.
    Ângulos em graus: 0° = direita (3 h), crescendo no sentido horário na tela.
    Anti-horário => varredura negativa."""
    import math
    ex = merged_extra("gauge", extra)
    a0 = float(f"{math.radians(ex['start_deg']):.4f}")
    sw = float(f"{math.radians(ex['sweep_deg']):.4f}")
    return a0, (-sw if ex["direction"] == "ccw" else sw)


def gauge_segments(sweep_deg):
    """Segmentos do arco inteiro: mesma densidade do medidor de 270° (32 segmentos)."""
    import math
    return max(1, math.ceil(GAUGE_SEGMENTS * sweep_deg / GAUGE_SWEEP_DEG - 1e-9))


def fraction(value, vmin, vmax):
    """Posição de `value` entre vmin e vmax, limitada a [0, 1]. Igual ao `pct` do Lua."""
    try:
        if vmax == vmin:
            return 0.0
        p = (float(value) - float(vmin)) / (float(vmax) - float(vmin))
    except (TypeError, ValueError):
        return 0.0
    return 0.0 if p < 0 else 1.0 if p > 1 else p


def value_prefix(label, extra):
    """Rótulo + separador; com rótulo vazio, nenhum separador é emitido."""
    text = "" if label is None else str(label)
    if not text:
        return ""
    extra = merged_extra("value", extra)
    return text + extra["separator"]


def value_number_format(extra):
    """Especificador printf/Lua compatível com `digits` (zeros à esquerda) e `decimals`."""
    extra = merged_extra("value", extra)
    decimals = extra["decimals"]
    digits = extra["digits"]
    if digits > 1:
        width = digits + (decimals + 1 if decimals > 0 else 0)
        return f"%0{width}.{decimals}f"
    return f"%.{decimals}f"


def format_value_text(label, extra, value):
    """Texto completo de um 'valor de sensor' para o valor numérico informado."""
    extra = merged_extra("value", extra)
    decimals = extra["decimals"]
    digits = extra["digits"]
    v = float(value)
    if v == 0:
        v = 0.0
    if digits > 1:
        width = digits + (decimals + 1 if decimals > 0 else 0)
        num = f"{v:0{width}.{decimals}f}"
    else:
        num = f"{v:.{decimals}f}"
    return f"{value_prefix(label, extra)}{num}{extra['suffix']}"


def value_label(label, extra):
    """Texto de pré-visualização de um 'valor de sensor' (idêntico ao desenhado no Lua com `preview`)."""
    extra = merged_extra("value", extra)
    return format_value_text(label, extra, extra["preview"])


def text_size(text):
    """Largura/altura em pixels que `screen.drawText` ocupa para `text` (1 linha)."""
    return max(1, len(text)) * CHAR_W, CHAR_H
