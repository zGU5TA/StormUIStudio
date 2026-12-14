"""Gerador de Lua (sem Qt). Recebe a lista de objetos exportados pela cena
(dicionários) e devolve (código, canais usados).

Regras do Stormworks respeitadas:
* input.* só em onTick; screen.* só em onDraw (valores passam por `values`).
* Apenas bibliotecas disponíveis no jogo (math, string, ...).
"""
from components import (CHANNEL_KINDS, CHAR_W, GAUGE_START_DEG, GAUGE_SWEEP_DEG, GAUGE_SEGMENTS,
                        gauge_angles, gauge_segments, circle_outline_args, circle_ring_args, circle_fill_args, border_bands,
                        line_quad, normalize_stroke_w,
                        RECT_OUTLINE_EXTRA, merged_extra, value_label, value_number_format,
                        value_prefix)
import math

DEFAULT_LIMIT = 8192


def lua_num(n):
    n = float(n)
    if n.is_integer():
        return str(int(n))
    return f"{n:.2f}".rstrip("0").rstrip(".")


def lua_str(s):
    s = str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").replace("\r", " ")
    return f'"{s}"'


def rgb(hex_color, fallback="#FFFFFF"):
    h = (hex_color or fallback).lstrip("#")
    if len(h) != 6:
        h = fallback.lstrip("#")
    try:
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except ValueError:
        return rgb(fallback)


def set_color(hex_color, fallback="#FFFFFF"):
    r, g, b = rgb(hex_color, fallback)
    return f"screen.setColor({r}, {g}, {b})"


def channel_of(o):
    return max(1, min(32, int(o.get("channel", 1) or 1)))


def used_channels(objects):
    return sorted({channel_of(o) for o in objects if o["kind"] in CHANNEL_KINDS})


HELPER_PCT = """local function pct(v, a, b)
    if b == a then return 0 end
    local p = (v - a) / (b - a)
    if p < 0 then return 0 elseif p > 1 then return 1 end
    return p
end"""

HELPER_ARC = """local function arc(cx, cy, r0, r1, a0, a1, n)
    local st = (a1 - a0) / n
    for i = 0, n - 1 do
        local s, e = a0 + i * st, a0 + (i + 1) * st
        local c1, s1, c2, s2 = math.cos(s), math.sin(s), math.cos(e), math.sin(e)
        screen.drawTriangleF(cx + r0 * c1, cy + r0 * s1, cx + r1 * c1, cy + r1 * s1, cx + r1 * c2, cy + r1 * s2)
        screen.drawTriangleF(cx + r0 * c1, cy + r0 * s1, cx + r1 * c2, cy + r1 * s2, cx + r0 * c2, cy + r0 * s2)
    end
end"""


def _progress(o, ind):
    x, y = float(o["x"]), float(o["y"])
    w, h = float(o.get("w", 64)), float(o.get("h", 12))
    ex = merged_extra("progress", o.get("extra"))
    ch = channel_of(o)
    vmin, vmax = lua_num(ex["min"]), lua_num(ex["max"])
    X, Y, W, H = lua_num(x), lua_num(y), lua_num(w), lua_num(h)
    out = [f"{ind}do local p = pct(values[{ch}] or 0, {vmin}, {vmax})"]
    if o.get("fill"):
        out += [f"{ind}    {set_color(o['fill'])}", f"{ind}    screen.drawRectF({X}, {Y}, {W}, {H})"]
    out.append(f"{ind}    {set_color(o.get('color'), '#69D9F4')}")
    rev = bool(ex.get("reverse"))
    if ex["orientation"] == "vertical":
        out.append(f"{ind}    local n = math.floor({H} * p + 0.5)")
        top = Y if rev else f"{lua_num(y + h)} - n"          # invertido: cresce de cima para baixo
        out.append(f"{ind}    if n > 0 then screen.drawRectF({X}, {top}, {W}, n) end")
    else:
        out.append(f"{ind}    local n = math.floor({W} * p + 0.5)")
        left = f"{lua_num(x + w)} - n" if rev else X         # invertido: cresce da direita para a esquerda
        out.append(f"{ind}    if n > 0 then screen.drawRectF({left}, {Y}, n, {H}) end")
    t = normalize_stroke_w(o.get("stroke_w", 1), "progress")
    if t >= 1:
        out.append(f"{ind}    {set_color(o.get('stroke') or o.get('color'), '#69D9F4')}")
        out += _border_lines("rect", x, y, w, h, t, ind + "    ")
    out.append(f"{ind}end")
    return out


def _gauge(o, ind):
    x, y = float(o["x"]), float(o["y"])
    w, h = float(o.get("w", 48)), float(o.get("h", 48))
    ex = merged_extra("gauge", o.get("extra"))
    ch = channel_of(o)
    r = min(w, h) / 2
    t = max(1.0, min(float(ex["thickness"]), r))
    cx, cy = lua_num(x + w / 2), lua_num(y + h / 2)
    r1, r0 = lua_num(r), lua_num(r - t)
    a0, sw = gauge_angles(ex)
    if abs(sw) < 1e-9:                      # abertura 0°: nada a desenhar
        return []
    A0 = f"{a0:.4f}"
    SW = f"{abs(sw):.4f}"
    op = "-" if sw < 0 else "+"
    nseg = gauge_segments(ex["sweep_deg"])
    out = [f"{ind}do local p = pct(values[{ch}] or 0, {lua_num(ex['min'])}, {lua_num(ex['max'])})"]
    if o.get("fill"):
        out += [f"{ind}    {set_color(o['fill'])}",
                f"{ind}    arc({cx}, {cy}, {r0}, {r1}, {A0}, {A0} {op} {SW}, {nseg})"]
    out += [f"{ind}    {set_color(o.get('color'), '#69D9F4')}",
            f"{ind}    if p > 0 then arc({cx}, {cy}, {r0}, {r1}, {A0}, {A0} {op} {SW} * p, "
            f"math.max(1, math.ceil({nseg} * p))) end",
            f"{ind}end"]
    return out


def border_needs_arc(o):
    return o["kind"] == "circle" and normalize_stroke_w(o.get("stroke_w", 1), "circle") > 1


def _border_lines(kind, x, y, w, h, t, ind):
    """Borda de espessura t (>=1) dentro da caixa. t=1 usa drawRect/drawCircle (compat.)."""
    if kind == "circle":
        if t == 1:
            cx, cy, r = circle_outline_args(x, y, w, h)
            return [f"{ind}screen.drawCircle({lua_num(cx)}, {lua_num(cy)}, {lua_num(r)})"]
        cx, cy, r0, r1, n = circle_ring_args(x, y, w, h, t)
        return [f"{ind}arc({lua_num(cx)}, {lua_num(cy)}, {lua_num(r0)}, {lua_num(r1)}, 0, 6.2832, {n})"]
    if t == 1:
        return [f"{ind}screen.drawRect({lua_num(x)}, {lua_num(y)}, {lua_num(max(0, w - RECT_OUTLINE_EXTRA))}, "
                f"{lua_num(max(0, h - RECT_OUTLINE_EXTRA))})"]
    return [f"{ind}screen.drawRectF({lua_num(bx)}, {lua_num(by)}, {lua_num(bw)}, {lua_num(bh)})"
            for bx, by, bw, bh in border_bands(x, y, w, h, t)]


def _object_lines(o, ind="    "):
    """Linhas Lua (dentro de onDraw) de UM objeto. Unidade indivisível da divisão em blocos."""
    lines = []
    k = o["kind"]
    x, y = lua_num(o["x"]), lua_num(o["y"])
    if k == "text":
        lines.append(f"{ind}{set_color(o.get('color'))}")
        lines.append(f"{ind}screen.drawText({x}, {y}, {lua_str(o.get('text', ''))})")
    elif k == "value":
        ex = merged_extra("value", o.get("extra"))
        ch = channel_of(o)
        label = o["text"] if o.get("text") is not None else "VALUE"
        prefix = value_prefix(label, ex)
        fmt = value_number_format(ex)
        expr = f'string.format("{fmt}", values[{ch}] or 0)'
        if prefix:
            expr = f"{lua_str(prefix)} .. {expr}"
        if ex["suffix"]:
            expr = f"{expr} .. {lua_str(ex['suffix'])}"
        lines.append(f"{ind}{set_color(o.get('color'))}")
        align = ex["align"]
        if align == "left":
            lines.append(f"{ind}screen.drawText({x}, {y}, {expr})")
        else:
            ref_text = value_label(label, ex).replace("\n", " ").replace("\r", " ")
            ref_w = len(ref_text) * CHAR_W
            if align == "center":
                cx = lua_num(float(o["x"]) + ref_w / 2.0)
                lines.append(f"{ind}do local s = {expr}; screen.drawText("
                             f"math.floor({cx} - #s * {lua_num(CHAR_W / 2)} + 0.5), {y}, s) end")
            else:
                rx = lua_num(float(o["x"]) + ref_w)
                lines.append(f"{ind}do local s = {expr}; screen.drawText({rx} - #s * {CHAR_W}, {y}, s) end")
    elif k in ("rect", "circle"):
        w, h = float(o.get("w", 20)), float(o.get("h", 20))
        ox, oy = float(o["x"]), float(o["y"])
        stroke = o.get("stroke") or o.get("color")
        t = normalize_stroke_w(o.get("stroke_w", 1), k)
        if k == "circle":
            fcx, fcy, fr = circle_fill_args(ox, oy, w, h)
            fill_args = f"{lua_num(fcx)}, {lua_num(fcy)}, {lua_num(fr)}"
        else:
            fill_args = f"{x}, {y}, {lua_num(w)}, {lua_num(h)}"
        fn = "Rect" if k == "rect" else "Circle"
        if o.get("fill"):
            lines.append(f"{ind}{set_color(o['fill'])}")
            lines.append(f"{ind}screen.draw{fn}F({fill_args})")
        if t >= 1:
            lines.append(f"{ind}{set_color(stroke)}")
            lines += _border_lines(k, ox, oy, w, h, t, ind)
    elif k == "line":
        t = normalize_stroke_w(o.get("stroke_w", 1), "line")
        lines.append(f"{ind}{set_color(o.get('stroke') or o.get('color'))}")
        x2, y2 = float(o["x"]) + float(o.get("x2", 40)), float(o["y"]) + float(o.get("y2", 0))
        quad = line_quad(float(o["x"]), float(o["y"]), x2, y2, t) if t > 1 else None
        if quad:
            for tri in quad:
                lines.append(f"{ind}screen.drawTriangleF({', '.join(lua_num(v) for v in tri)})")
        else:
            lines.append(f"{ind}screen.drawLine({x}, {y}, {lua_num(x2)}, {lua_num(y2)})")
    elif k == "progress":
        lines += _progress(o, ind)
    elif k == "gauge":
        lines += _gauge(o, ind)
    return lines


def block_code(objects, index=0, total=1):
    """Código de UM bloco Lua. Só o primeiro bloco limpa a tela; os seguintes desenham por cima do
    vídeo recebido do bloco anterior (entrada de vídeo -> saída de vídeo encadeadas)."""
    channels = used_channels(objects)
    kinds = {o["kind"] for o in objects}
    title = "-- Gerado pelo Storm UI Studio" if total == 1 else \
        f"-- Gerado pelo Storm UI Studio - bloco {index + 1} de {total}"
    head = [title, "-- Canais numéricos de entrada: veja o Guia de Montagem."]
    if total > 1:
        head.append("-- Vídeo: ligue a saída de vídeo do bloco anterior a esta entrada de vídeo."
                    if index else "-- Vídeo: este é o primeiro bloco (limpa a tela).")
    head += ["local values = {}", "function onTick()"]
    for ch in channels:
        head.append(f"    values[{ch}] = input.getNumber({ch})")
    head += ["end", ""]
    if kinds & {"progress", "gauge"}:
        head += [HELPER_PCT, ""]
    if "gauge" in kinds or any(border_needs_arc(o) for o in objects):
        head += [HELPER_ARC, ""]
    lines = head + ["function onDraw()"]
    if index == 0:
        lines += ["    screen.setColor(0, 0, 0)", "    screen.drawClear()"]
    for o in objects:
        lines += _object_lines(o)
    lines.append("end")
    return "\n".join(lines) + "\n", channels


def compile_lua(objects, limit=DEFAULT_LIMIT):
    """Compatível com versões anteriores: tudo em um único bloco."""
    return block_code(objects)


def _worst_size(objs):
    """Tamanho pessimista: vale tanto para o 1º bloco (com limpeza) quanto para os demais."""
    return max(len(block_code(objs, 0, 99)[0]), len(block_code(objs, 1, 99)[0]))


def compile_blocks(objects, limit=DEFAULT_LIMIT):
    """Divide o projeto em blocos Lua encadeados por vídeo.

    A divisão é por OBJETO (nunca por contagem bruta de caracteres): cada objeto vai inteiro,
    com os helpers de que precisa, para o mesmo bloco. A ordem de desenho (camadas) é preservada,
    então os blocos são faixas contíguas da lista de objetos. Os blocos são medidos pelo código
    real gerado. Retorna lista de dicts: code, channels, indices, size, oversize (um único
    objeto que sozinho passa do limite)."""
    if not objects:
        c, ch = block_code([])
        return [{"code": c, "channels": ch, "indices": [], "size": len(c), "oversize": False}]
    groups, cur = [], []
    for i, o in enumerate(objects):
        trial = cur + [i]
        if cur and _worst_size([objects[j] for j in trial]) > limit:
            groups.append(cur)
            cur = [i]
        else:
            cur = trial
    groups.append(cur)
    total = len(groups)
    blocks = []
    for n, idx in enumerate(groups):
        code, ch = block_code([objects[j] for j in idx], n, total)
        blocks.append({"code": code, "channels": ch, "indices": idx, "size": len(code),
                       "oversize": len(code) > limit})
    return blocks
