"""Texto do Guia de Montagem (sem Qt). Recebe os blocos de lua_gen.compile_blocks."""
from components import CHANNEL_KINDS

KIND_NAMES = {"value": "Valor de sensor", "progress": "Barra de progresso", "gauge": "Medidor circular"}


def users_by_channel(objects):
    users = {}
    for o in objects:
        if o["kind"] in CHANNEL_KINDS:
            ch = max(1, min(32, int(o.get("channel", 1) or 1)))
            users.setdefault(ch, []).append(o.get("layer") or KIND_NAMES.get(o["kind"], o["kind"]))
    return users


def wiring_guide(objects, blocks, limit):
    users = users_by_channel(objects)
    n = len(blocks)
    out = ["GUIA DE MONTAGEM", ""]
    out.append(f"Blocos Lua necessários: {n}  (limite configurado: {limit} caracteres por bloco)")
    out.append("")
    out.append("1) SENSORES -> COMPOSITE")
    if not users:
        out.append("   Nenhum objeto depende de entrada numérica.")
    else:
        out.append("   Cada sensor vai para um canal Number de um bloco 'Composite Write Number' (ou equivalente);")
        out.append("   o canal é só um 'fio' dentro do Composite, não um pino físico do bloco Lua:")
        for ch in sorted(users):
            out.append(f"   • Canal {ch}: {', '.join(users[ch])}")
    out.append("")
    out.append("2) COMPOSITE -> BLOCOS LUA")
    out.append("   Ligue o MESMO cabo Composite à entrada Composite de TODOS os blocos Lua abaixo.")
    out.append("")
    out.append("3) BLOCOS LUA E VÍDEO")
    for i, b in enumerate(blocks):
        chs = ", ".join(map(str, b["channels"])) or "nenhum"
        out.append(f"   Bloco {i + 1}/{n}  ({b['size']} caracteres, {len(b['indices'])} objeto(s)); lê os canais: {chs}")
        if n == 1:
            out.append("      Vídeo: saída de vídeo do bloco -> monitor.")
        elif i == 0:
            out.append("      Vídeo: saída de vídeo -> entrada de vídeo do bloco 2 (este bloco limpa a tela).")
        elif i < n - 1:
            out.append(f"      Vídeo: entrada <- bloco {i}; saída -> bloco {i + 2}.")
        else:
            out.append(f"      Vídeo: entrada <- bloco {i}; saída -> MONITOR.")
        if b["oversize"]:
            out.append("      ATENÇÃO: um único objeto deste bloco já passa do limite.")
    out.append("")
    out.append("Os canais de bool/número que o bloco Lua não usa não precisam ser ligados.")
    return "\n".join(out)
