"""Compilador de vários blocos Lua encadeados por vídeo + guia de montagem."""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "storm_ui_studio"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lua_harness import run_lua  # noqa: E402
from lua_gen import compile_lua, compile_blocks  # noqa: E402
from guide import wiring_guide  # noqa: E402


def many_objects(n=40):
    objs = []
    for i in range(n):
        k = i % 5
        if k == 0:
            objs.append({"kind": "text", "x": 2, "y": 2 + i, "text": f"Linha numero {i}", "color": "#FFFFFF"})
        elif k == 1:
            objs.append({"kind": "value", "x": 2, "y": 2 + i, "text": f"V{i}", "color": "#69D9F4",
                         "channel": 1 + i % 32, "extra": {"decimals": 2, "suffix": " kt"}, "layer": f"Valor {i}"})
        elif k == 2:
            objs.append({"kind": "progress", "x": 4, "y": 4 + i, "w": 40, "h": 8, "color": "#00AAFF",
                         "stroke": "#FFFFFF", "fill": "#102030", "channel": 1 + i % 32,
                         "extra": {"min": 0, "max": 100, "preview": 50, "orientation": "horizontal"}})
        elif k == 3:
            objs.append({"kind": "gauge", "x": 50, "y": 4, "w": 40, "h": 40, "color": "#FF8800", "stroke": None,
                         "fill": "#221100", "channel": 1 + i % 32,
                         "extra": {"min": 0, "max": 100, "preview": 70, "thickness": 4}})
        else:
            objs.append({"kind": "rect", "x": 8, "y": 8 + i, "w": 20, "h": 10, "color": "#FF0000",
                         "stroke": "#FF0000", "fill": None})
    return objs


INPUTS = {c: (c * 7) % 100 for c in range(1, 33)}


def test_small_project_is_a_single_block_identical_to_compile_lua():
    objs = many_objects(6)
    blocks = compile_blocks(objs, 8192)
    assert len(blocks) == 1
    assert blocks[0]["code"] == compile_lua(objs)[0]
    assert blocks[0]["indices"] == list(range(6))


@pytest.mark.parametrize("limit", [1500, 2500, 4096])
def test_blocks_respect_limit_cover_all_objects_in_order(limit):
    objs = many_objects(40)
    blocks = compile_blocks(objs, limit)
    assert len(blocks) > 1
    flat = [i for b in blocks for i in b["indices"]]
    assert flat == list(range(len(objs)))                 # ordem de camadas preservada, nada perdido
    for b in blocks:
        assert b["size"] == len(b["code"]) <= limit and not b["oversize"]


def test_chained_blocks_draw_exactly_like_one_big_block():
    objs = many_objects(40)
    single_calls, _ = run_lua(compile_lua(objs)[0], INPUTS)
    blocks = compile_blocks(objs, 1500)
    chained = []
    for i, b in enumerate(blocks):
        calls, reads = run_lua(b["code"], INPUTS)
        if i:
            assert not any(c[0] == "drawClear" for c in calls)   # só o 1º bloco limpa a tela
        assert set(reads) == set(b["channels"])                  # cada bloco lê só o que usa
        chained += calls
    assert chained == single_calls


def test_each_block_is_self_contained_helpers_and_game_rules():
    objs = many_objects(40)
    blocks = compile_blocks(objs, 1500)
    for b in blocks:
        kinds = {objs[i]["kind"] for i in b["indices"]}
        assert ("local function arc" in b["code"]) == ("gauge" in kinds)
        assert ("local function pct" in b["code"]) == bool(kinds & {"progress", "gauge"})
        run_lua(b["code"], INPUTS)                               # sandbox do jogo: sem erro


def test_object_is_never_split_and_oversize_is_flagged():
    big = [{"kind": "text", "x": 0, "y": 0, "text": "x" * 300, "color": "#FFFFFF"}]
    blocks = compile_blocks(big, 200)
    assert len(blocks) == 1 and blocks[0]["oversize"] and blocks[0]["indices"] == [0]


def test_limit_4096_vs_8192_changes_block_count():
    objs = many_objects(120)
    assert len(compile_blocks(objs, 4096)) > len(compile_blocks(objs, 8192)) >= 1


def test_empty_project_has_one_block():
    b = compile_blocks([], 8192)
    assert len(b) == 1 and b[0]["indices"] == []
    run_lua(b[0]["code"], {})


def test_wiring_guide_lists_channels_blocks_and_video_chain():
    objs = many_objects(40)
    blocks = compile_blocks(objs, 1500)
    text = wiring_guide(objs, blocks, 1500)
    n = len(blocks)
    assert f"Blocos Lua necessários: {n}" in text
    assert "Canal 2:" in text and "Valor 1" in text
    assert "Bloco 1/%d" % n in text and "-> MONITOR" in text
    assert "entrada de vídeo do bloco 2" in text
    single = wiring_guide(objs[:3], compile_blocks(objs[:3], 8192), 8192)
    assert "saída de vídeo do bloco -> monitor" in single


# ------------------------------------------------------------ GUI
def test_gui_export_splits_into_files_and_limit_roundtrip(tmp_path):
    pytest.importorskip("PySide6")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    import main as app_main
    app = QApplication.instance() or QApplication([])
    w = app_main.MainWindow()
    for _ in range(14):
        w.scene.add_object("gauge")
    w.set_limit(4096)
    names = w.export_lua_to(str(tmp_path / "display.lua"))[0]
    assert len(names) > 1
    assert all(Path(n).exists() and len(Path(n).read_text(encoding="utf-8")) <= 4096 for n in names)
    assert names[0].endswith("display_bloco1.lua")
    data = w.project_data()
    assert data["block_limit"] == 4096
    w.set_limit(8192)
    w.load_project_data(data)
    assert w.limit == 4096 and "4096" in w.limit_action.text()
    assert "Blocos Lua" in w.statusBar().currentMessage()
    w.cycle_limit()
    assert w.limit == 8192
    assert w.limit_action.text() == "Limite por bloco: 8192"
