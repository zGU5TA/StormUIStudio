"""Gera, em Python, as mesmas chamadas `screen.*` que o Lua exportado faz.

É a fonte da pré-visualização pixelada do editor. tests/test_preview.py EXECUTA o Lua
gerado (lupa) e exige que as chamadas coincidam com estas, uma a uma — assim a
pré-visualização não pode divergir do código exportado.
"""
import math

try:
    from storm_ui_studio.components import (circle_outline_args, gauge_angles, gauge_segments, CHANNEL_KINDS, CHAR_W, GAUGE_START_DEG, GAUGE_SWEEP_DEG,
                                            GAUGE_SEGMENTS, RECT_OUTLINE_EXTRA, merged_extra, fraction,
                                            format_value_text, value_label)
    from storm_ui_studio.lua_gen import lua_num, rgb, channel_of
except ImportError:
    from components import (circle_outline_args, gauge_angles, gauge_segments, CHANNEL_KINDS, CHAR_W, GAUGE_START_DEG, GAUGE_SWEEP_DEG,
                            GAUGE_SEGMENTS, RECT_OUTLINE_EXTRA, merged_extra, fraction,
                            format_value_text, value_label)
    from lua_gen import lua_num, rgb, channel_of


def _n(v):
    """Mesmo arredondamento (2 casas) que o Lua gerado recebe como literal."""
    return float(lua_num(v))


def _color(hex_color, fallback="#FFFFFF"):
    return ["setColor", *rgb(hex_color, fallback)]


def _arc(calls, cx, cy, r0, r1, a0, a1, n):
    st = (a1 - a0) / n
    for i in range(n):
        s, e = a0 + i * st, a0 + (i + 1) * st
        c1, s1, c2, s2 = math.cos(s), math.sin(s), math.cos(e), math.sin(e)
        calls.append(["drawTriangleF", cx + r0 * c1, cy + r0 * s1, cx + r1 * c1, cy + r1 * s1,
                      cx + r1 * c2, cy + r1 * s2])
        calls.append(["drawTriangleF", cx + r0 * c1, cy + r0 * s1, cx + r1 * c2, cy + r1 * s2,
                      cx + r0 * c2, cy + r0 * s2])


def draw_calls(objects, inputs=None):
    """Lista de chamadas screen.* de um frame. `inputs` = {canal: valor}; sem ele, cada
    barra/medidor usa o seu valor de pré-visualização e o valor de sensor usa 0."""
    calls = [["setColor", 0, 0, 0], ["drawClear"]]
    for o in objects:
        k = o["kind"]
        x, y = _n(o["x"]), _n(o["y"])
        ch = channel_of(o) if k in CHANNEL_KINDS else None

        def value_for(extra):
            if inputs is not None:
                return float(inputs.get(ch, 0))
            return float(extra.get("preview", 0))

        if k == "text":
            calls += [_color(o.get("color")), ["drawText", x, y, str(o.get("text", "")).replace("\n", " ")]]
        elif k == "value":
            ex = merged_extra("value", o.get("extra"))
            label = o["text"] if o.get("text") is not None else "VALUE"
            v = float(inputs.get(ch, 0)) if inputs is not None else ex["preview"]
            text = format_value_text(label, ex, v).replace("\n", " ").replace("\r", " ")
            align = ex["align"]
            if align == "left":
                draw_x = x
            else:
                ref_text = value_label(label, ex).replace("\n", " ").replace("\r", " ")
                ref_w = len(ref_text) * CHAR_W
                if align == "center":
                    cx = _n(float(o["x"]) + ref_w / 2.0)
                    draw_x = math.floor(cx - len(text) * (CHAR_W / 2.0) + 0.5)
                else:
                    rx = _n(float(o["x"]) + ref_w)
                    draw_x = rx - len(text) * CHAR_W
            calls += [_color(o.get("color")), ["drawText", draw_x, y, text]]
        elif k in ("rect", "circle"):
            w, h = float(o.get("w", 20)), float(o.get("h", 20))
            stroke = o.get("stroke") or o.get("color")
            if k == "circle":
                a = [_n(float(o["x"]) + w / 2), _n(float(o["y"]) + h / 2), _n(min(w, h) / 2)]
                a_out = [_n(v) for v in circle_outline_args(float(o["x"]), float(o["y"]), w, h)]
            else:
                a = [x, y, _n(w), _n(h)]
                a_out = [x, y, _n(max(0, w - RECT_OUTLINE_EXTRA)), _n(max(0, h - RECT_OUTLINE_EXTRA))]
            fn = "drawRect" if k == "rect" else "drawCircle"
            if o.get("fill"):
                calls += [_color(o["fill"]), [fn + "F", *a]]
            calls += [_color(stroke), [fn, *a_out]]
        elif k == "line":
            calls += [_color(o.get("stroke") or o.get("color")),
                      ["drawLine", x, y, _n(float(o["x"]) + float(o.get("x2", 40))),
                       _n(float(o["y"]) + float(o.get("y2", 0)))]]
        elif k == "progress":
            w, h = float(o.get("w", 64)), float(o.get("h", 12))
            ex = merged_extra("progress", o.get("extra"))
            p = fraction(value_for(ex), _n(ex["min"]), _n(ex["max"]))
            W, H = _n(w), _n(h)
            if o.get("fill"):
                calls += [_color(o["fill"]), ["drawRectF", x, y, W, H]]
            calls.append(_color(o.get("color"), "#69D9F4"))
            if ex["orientation"] == "vertical":
                n = math.floor(H * p + 0.5)
                if n > 0:
                    calls.append(["drawRectF", x, _n(float(o["y"]) + h) - n, W, n])
            else:
                n = math.floor(W * p + 0.5)
                if n > 0:
                    calls.append(["drawRectF", x, y, n, H])
            calls += [_color(o.get("stroke") or o.get("color"), "#69D9F4"),
                      ["drawRect", x, y, _n(max(0, w - RECT_OUTLINE_EXTRA)), _n(max(0, h - RECT_OUTLINE_EXTRA))]]
        elif k == "gauge":
            w, h = float(o.get("w", 48)), float(o.get("h", 48))
            ex = merged_extra("gauge", o.get("extra"))
            p = fraction(value_for(ex), _n(ex["min"]), _n(ex["max"]))
            r = min(w, h) / 2
            t = max(1.0, min(float(ex["thickness"]), r))
            cx, cy = _n(float(o["x"]) + w / 2), _n(float(o["y"]) + h / 2)
            r1, r0 = _n(r), _n(r - t)
            a0, sw = gauge_angles(ex)
            if abs(sw) < 1e-9:
                continue
            nseg = gauge_segments(ex["sweep_deg"])
            if o.get("fill"):
                calls.append(_color(o["fill"]))
                _arc(calls, cx, cy, r0, r1, a0, a0 + sw, nseg)
            calls.append(_color(o.get("color"), "#69D9F4"))
            if p > 0:
                _arc(calls, cx, cy, r0, r1, a0, a0 + sw * p, max(1, math.ceil(nseg * p)))
    return calls
