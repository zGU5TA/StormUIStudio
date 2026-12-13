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


CHANNEL_KINDS = ("value", "progress", "gauge")      # objetos ligados a um canal Composite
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
        return {"min": 0.0, "max": 100.0, "preview": 60.0, "orientation": "horizontal"}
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
