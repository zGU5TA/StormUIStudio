"""Testes puros (sem lupa / sem Qt) de componentes, Lua gerado e preview pixelado."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "storm_ui_studio"))

from components import (  # noqa: E402
    default_extra, merged_extra, value_prefix, value_number_format,
    format_value_text, value_label,
)
from lua_gen import compile_lua  # noqa: E402
from preview import draw_calls  # noqa: E402
from rasterizer import Framebuffer, render  # noqa: E402


def test_value_empty_label_omits_separator():
    ex = default_extra("value")
    assert value_prefix("VEL", ex) == "VEL: "
    assert value_prefix("", ex) == ""
    assert format_value_text("", {"decimals": 0, "suffix": ""}, 0) == "0"
    assert format_value_text("", {"decimals": 1, "suffix": "%"}, 42) == "42.0%"


def test_value_custom_separator():
    ex = {"separator": " = ", "decimals": 1, "suffix": " C"}
    assert format_value_text("TEMP", ex, 25) == "TEMP = 25.0 C"
    assert format_value_text("TEMP", {"separator": "", "decimals": 0}, 7) == "TEMP7"


def test_value_digits_zero_padding_and_overflow():
    ex = {"digits": 3, "decimals": 0, "separator": ": ", "suffix": ""}
    assert value_number_format(ex) == "%03.0f"
    assert format_value_text("", ex, 5) == "005"
    assert format_value_text("", ex, 99) == "099"
    assert format_value_text("", ex, 100) == "100"
    assert format_value_text("", ex, 1234) == "1234"

    ex_dec = {"digits": 3, "decimals": 2}
    assert value_number_format(ex_dec) == "%06.2f"
    assert format_value_text("", ex_dec, 5.5) == "005.50"


def test_value_preview_and_alignment_draw_calls():
    base = {"kind": "value", "x": 10, "y": 4, "text": "", "color": "#FFFFFF", "channel": 1}

    left = {**base, "extra": {"decimals": 0, "digits": 0, "align": "left", "preview": 99}}
    assert ["drawText", 10, 4, "99"] in draw_calls([left], {1: 99})
    assert ["drawText", 10, 4, "100"] in draw_calls([left], {1: 100})

    # preview "99" (10 px) em x=10 => centro = 15.0; "100" (15 px) => floor(15 - 7.5 + 0.5) = 8
    center = {**base, "extra": {"decimals": 0, "digits": 0, "align": "center", "preview": 99}}
    assert ["drawText", 10, 4, "99"] in draw_calls([center], {1: 99})
    assert ["drawText", 8, 4, "100"] in draw_calls([center], {1: 100})

    # preview "99" (10 px) em x=20 => direita = 30; "100" (15 px) => x = 15
    right = {**base, "x": 20, "extra": {"decimals": 0, "digits": 0, "align": "right", "preview": 99}}
    assert ["drawText", 20, 4, "99"] in draw_calls([right], {1: 99})
    assert ["drawText", 15, 4, "100"] in draw_calls([right], {1: 100})


def test_value_lua_generation_respects_custom_fields():
    obj = {
        "kind": "value", "x": 20, "y": 8, "text": "", "color": "#FFFFFF", "channel": 2,
        "extra": {"decimals": 0, "digits": 3, "separator": ": ", "suffix": "K",
                  "align": "right", "preview": 99},
    }
    code, channels = compile_lua([obj])
    assert channels == [2]
    assert 'string.format("%03.0f", values[2] or 0)' in code
    assert '": "' not in code
    assert '"K"' in code
    # preview "099K" tem 4 chars = 20 px => rx = 20 + 20 = 40
    assert "40 - #s * 5" in code


def test_value_alignment_pixels_expand_in_expected_direction():
    # 88 e 888: glifos '8' ocupam as 4 colunas (a conta não depende do desenho de '1' ou '9')
    base = {"kind": "value", "x": 16, "y": 4, "text": "", "color": "#FFFFFF", "channel": 1}
    for align in ("left", "center", "right"):
        obj = {**base, "extra": {"decimals": 0, "digits": 0, "align": align, "preview": 88}}
        d99, _, _ = render(draw_calls([obj], {1: 88}), 48, 16)
        d100, _, _ = render(draw_calls([obj], {1: 888}), 48, 16)
        fb99, fb100 = Framebuffer(48, 16), Framebuffer(48, 16)
        fb99.px[:], fb100.px[:] = d99, d100
        xs99 = [x for x in range(48) for y in range(16) if fb99.get_pixel(x, y) != (0, 0, 0)]
        xs100 = [x for x in range(48) for y in range(16) if fb100.get_pixel(x, y) != (0, 0, 0)]
        if align == "left":
            assert min(xs100) == min(xs99) and max(xs100) > max(xs99)
        elif align == "right":
            assert max(xs100) == max(xs99) and min(xs100) < min(xs99)
        else:
            assert min(xs100) < min(xs99) and max(xs100) > max(xs99)


def test_merged_extra_sanitizes_invalid_value_fields():
    ex = merged_extra("value", {"decimals": -2, "digits": -1, "align": "justify", "preview": "bad"})
    assert ex["decimals"] == 0 and ex["digits"] == 0
    assert ex["align"] == "left" and ex["preview"] == 0.0
    assert ex["separator"] == ": "
