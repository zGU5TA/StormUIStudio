"""Executa o Lua gerado num interpretador (lupa) simulando as regras do Stormworks:

* `input.*` só funciona durante onTick; `screen.*` só durante onDraw (senão erro);
* só as bibliotecas do jogo existem (math, string, table, pairs, ipairs, next,
  tostring, tonumber); qualquer outro global gera erro;
* o script deve definir onTick/onDraw.
Retorna a lista de chamadas `screen.*` feitas em onDraw.
"""
import pytest

lupa = pytest.importorskip("lupa")
from lupa import LuaRuntime  # noqa: E402

RUNNER = r"""
return function(code, inputs, width, height, ticks)
    local calls, phase = {}, ""
    local function rec(name)
        return function(...)
            if phase ~= "draw" then error("screen." .. name .. " chamado fora de onDraw", 2) end
            local t = {name}
            local args = table.pack(...)
            for i = 1, args.n do t[#t + 1] = args[i] end
            calls[#calls + 1] = t
        end
    end
    local screen = {getWidth = function() return width end, getHeight = function() return height end}
    for _, n in ipairs({"setColor","drawClear","drawLine","drawCircle","drawCircleF","drawRect",
                        "drawRectF","drawTriangle","drawTriangleF","drawText","drawTextBox"}) do
        screen[n] = rec(n)
    end
    local reads = {}
    local input = {
        getNumber = function(i)
            if phase ~= "tick" then error("input.getNumber chamado fora de onTick", 2) end
            reads[#reads + 1] = i
            return inputs[i] or 0
        end,
        getBool = function(i)
            if phase ~= "tick" then error("input.getBool chamado fora de onTick", 2) end
            return false
        end,
    }
    local env = setmetatable({
        math = math, string = string, table = table, pairs = pairs, ipairs = ipairs,
        next = next, tostring = tostring, tonumber = tonumber, input = input, screen = screen,
    }, {__index = function(_, k) error("global indisponível no Stormworks: " .. tostring(k), 2) end})
    local chunk, err = load(code, "display.lua", "t", env)
    if not chunk then error(err) end
    chunk()
    if rawget(env, "onTick") == nil or rawget(env, "onDraw") == nil then error("faltam onTick/onDraw") end
    for _ = 1, ticks do
        phase = "tick"; env.onTick()
    end
    phase = "draw"; env.onDraw()
    phase = ""
    return calls, reads
end
"""


def run_lua(code, inputs=None, width=288, height=160, ticks=1):
    """-> (calls, reads): calls = [["drawRectF", x, y, w, h], ...]; reads = canais lidos em onTick."""
    lua = LuaRuntime(unpack_returned_tuples=True)
    runner = lua.execute(RUNNER)
    lua_inputs = lua.table_from({int(k): float(v) for k, v in (inputs or {}).items()})
    calls, reads = runner(code, lua_inputs, width, height, ticks)

    def seq(t):
        return [t[i] for i in range(1, len(t) + 1)]

    return [seq(c) for c in seq(calls)], seq(reads)
