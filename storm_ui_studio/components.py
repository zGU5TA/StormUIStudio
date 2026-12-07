"""Definições puras (sem Qt) dos objetos e componentes inteligentes."""

# Texto do jogo: caractere de 4×5 px com 1 px de espaço => célula de 5×5.
CHAR_W = 5
CHAR_H = 5

# drawRect(x, y, w, h) desenha um contorno que ocupa (w+1)×(h+1) pixels (idioma comum
# `screen.drawRect(0, 0, W-1, H-1)` para contornar a tela). A VALIDAR com docs/calibracao.
# O gerador de Lua emite w-EXTRA / h-EXTRA para que o contorno ocupe exatamente w×h.
RECT_OUTLINE_EXTRA = 1

CHANNEL_KINDS = ("value", "progress", "gauge")      # objetos ligados a um canal Composite
RESIZABLE_KINDS = ("rect", "circle", "progress", "gauge")

DEFAULT_COLOR = "#69D9F4"
DEFAULT_TRACK = "#1B3038"

GAUGE_START_DEG = 135.0   # canto inferior esquerdo (y para baixo, sentido horário)
GAUGE_SWEEP_DEG = 270.0
GAUGE_SEGMENTS = 32


def default_extra(kind):
    if kind == "value":
        return {"decimals": 1, "suffix": ""}
    if kind == "progress":
        return {"min": 0.0, "max": 100.0, "preview": 60.0, "orientation": "horizontal"}
    if kind == "gauge":
        return {"min": 0.0, "max": 100.0, "preview": 60.0, "thickness": 4.0}
    return {}


def merged_extra(kind, extra):
    """Extra salvo + padrões (projetos antigos/incompletos continuam abrindo)."""
    result = default_extra(kind)
    if isinstance(extra, dict):
        result.update({k: v for k, v in extra.items() if k in result})
    return result


def fraction(value, vmin, vmax):
    """Posição de `value` entre vmin e vmax, limitada a [0, 1]. Igual ao `pct` do Lua."""
    try:
        if vmax == vmin:
            return 0.0
        p = (float(value) - float(vmin)) / (float(vmax) - float(vmin))
    except (TypeError, ValueError):
        return 0.0
    return 0.0 if p < 0 else 1.0 if p > 1 else p


def value_label(label, extra):
    """Texto de pré-visualização de um 'valor de sensor' (idêntico ao desenhado no Lua com valor 0)."""
    extra = merged_extra("value", extra)
    decimals = max(0, int(extra["decimals"]))
    return f"{label}: {0:.{decimals}f}{extra['suffix']}"


def text_size(text):
    """Largura/altura em pixels que `screen.drawText` ocupa para `text` (1 linha)."""
    return max(1, len(text)) * CHAR_W, CHAR_H
