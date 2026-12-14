"""Operações de edição puras (sem Qt) sobre objetos exportados (dicionários):
copiar/colar, deslocamento, inversão dentro da própria área e transporte pela área de transferência.

O menu de contexto, os atalhos e os botões usam os MESMOS métodos de MainWindow, que por sua vez
usam estas funções."""
import copy
import json

try:
    from storm_ui_studio.components import merged_extra
except ImportError:
    from components import merged_extra

CLIPBOARD_MARK = "storm-ui-studio/objects"
FLIPPABLE = ("line", "gauge", "progress", "rect", "circle")   # texto/valor não têm espelho útil
PASTE_STEP = 8


def paste_step(grid):
    """Deslocamento visual de colar/duplicar: ~8 px, sempre múltiplo do espaçamento da grade."""
    grid = max(1, int(grid))
    return grid * max(1, round(PASTE_STEP / grid))


def clone(d):
    """Cópia profunda: nada é compartilhado com o original."""
    return copy.deepcopy(d)


def offset(d, dx, dy):
    c = clone(d)
    c["x"] = round(float(c["x"]) + dx, 2)
    c["y"] = round(float(c["y"]) + dy, 2)
    return c


def can_flip(kind, axis=None):
    if kind == "progress" and axis:
        return True
    return kind in FLIPPABLE


def flip_changes(d, axis):
    """Mudanças (dict) que invertem o objeto dentro da PRÓPRIA área; {} se nada muda visualmente.
    axis: "h" (esquerda<->direita) ou "v" (cima<->baixo). A caixa do objeto não se move."""
    kind = d["kind"]
    if axis not in ("h", "v"):
        raise ValueError(axis)
    if kind == "line":
        if axis == "h":
            x2 = float(d.get("x2", 40))
            return {"x": round(float(d["x"]) + x2, 2), "x2": round(-x2, 2)}
        y2 = float(d.get("y2", 0))
        return {"y": round(float(d["y"]) + y2, 2), "y2": round(-y2, 2)}
    if kind == "gauge":
        ex = merged_extra("gauge", d.get("extra"))
        start = ex["start_deg"]
        # espelho horizontal: θ -> 180-θ; vertical: θ -> -θ; o sentido de varredura inverte
        new_start = (180.0 - start) % 360.0 if axis == "h" else (-start) % 360.0
        ex["start_deg"] = round(new_start, 4)
        ex["direction"] = "ccw" if ex["direction"] == "cw" else "cw"
        return {"extra": ex}
    if kind == "progress":
        ex = merged_extra("progress", d.get("extra"))
        horizontal = ex["orientation"] == "horizontal"
        if (axis == "h") != horizontal:
            return {}                          # eixo perpendicular ao crescimento: nada a inverter
        ex["reverse"] = not ex.get("reverse", False)
        return {"extra": ex}
    return {}                                  # retângulo/círculo são simétricos


# ------------------------------------------------------- área de transferência
def dump(objs):
    return json.dumps({"mark": CLIPBOARD_MARK, "objects": objs}, ensure_ascii=False)


def load(text):
    """Lista de objetos de um texto da área de transferência, ou None se não for nosso."""
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("mark") != CLIPBOARD_MARK:
        return None
    objs = data.get("objects")
    if not isinstance(objs, list):
        return None
    ok = [o for o in objs if isinstance(o, dict) and "kind" in o and "x" in o and "y" in o]
    return ok or None
