"""Fonte bitmap 4×5 (avanço de 5 px) usada na pré-visualização do texto.

Os glifos em `_MEASURED` foram **medidos no jogo** (v1.15.33, `docs/calibracao/calibration_v2.lua`,
print retificado em `docs/calibracao/game_v2_reconstruida.png`): A–Z, 0–9 e os símbolos
. , : ; - + / % = ( ) ! ? _ ' < > [ ] { } # $ & * @. Minúsculas aparecem como maiúsculas (confirmado:
os 26 pares são idênticos). Os demais caracteres (barra invertida, aspas, ^ | ~ ` etc.) ainda são
desenho próprio aproximado (`_RAW`) até serem calibrados.
"""

CHAR_W = 5
CHAR_H = 5

_RAW = {
    "A": ".XX.|X..X|XXXX|X..X|X..X", "B": "XXX.|X..X|XXX.|X..X|XXX.",
    "C": ".XXX|X...|X...|X...|.XXX", "D": "XXX.|X..X|X..X|X..X|XXX.",
    "E": "XXXX|X...|XXX.|X...|XXXX", "F": "XXXX|X...|XXX.|X...|X...",
    "G": ".XXX|X...|X.XX|X..X|.XXX", "H": "X..X|X..X|XXXX|X..X|X..X",
    "I": "XXX.|.X..|.X..|.X..|XXX.", "J": "..XX|...X|...X|X..X|.XX.",
    "K": "X..X|X.X.|XX..|X.X.|X..X", "L": "X...|X...|X...|X...|XXXX",
    "M": "X..X|XXXX|XXXX|X..X|X..X", "N": "X..X|XX.X|XXXX|X.XX|X..X",
    "O": ".XX.|X..X|X..X|X..X|.XX.", "P": "XXX.|X..X|XXX.|X...|X...",
    "Q": ".XX.|X..X|X..X|X.XX|.XXX", "R": "XXX.|X..X|XXX.|X.X.|X..X",
    "S": ".XXX|X...|.XX.|...X|XXX.", "T": "XXXX|.X..|.X..|.X..|.X..",
    "U": "X..X|X..X|X..X|X..X|.XX.", "V": "X..X|X..X|X..X|.XX.|.XX.",
    "W": "X..X|X..X|XXXX|XXXX|X..X", "X": "X..X|X..X|.XX.|X..X|X..X",
    "Y": "X..X|X..X|.XX.|.X..|.X..", "Z": "XXXX|...X|.XX.|X...|XXXX",
    "0": "XXXX|X..X|X..X|X..X|XXXX", "1": ".X..|XX..|.X..|.X..|XXX.",
    "2": ".XX.|X..X|..X.|.X..|XXXX", "3": "XXX.|...X|.XX.|...X|XXX.",
    "4": "X..X|X..X|XXXX|...X|...X", "5": "XXXX|X...|XXX.|...X|XXX.",
    "6": ".XXX|X...|XXX.|X..X|.XX.", "7": "XXXX|...X|..X.|.X..|.X..",
    "8": ".XX.|X..X|.XX.|X..X|.XX.", "9": ".XX.|X..X|.XXX|...X|XXX.",
    " ": "....|....|....|....|....",
    ".": "....|....|....|....|X...", ",": "....|....|....|.X..|X...",
    ":": "....|.X..|....|.X..|....", ";": "....|.X..|....|.X..|X...",
    "-": "....|....|XXXX|....|....", "+": "....|.X..|XXX.|.X..|....",
    "=": "....|XXXX|....|XXXX|....", "_": "....|....|....|....|XXXX",
    "/": "...X|..X.|.X..|X...|X...", "\\": "X...|X...|.X..|..X.|...X",
    "%": "X..X|...X|..X.|X...|X..X", "(": "..X.|.X..|.X..|.X..|..X.",
    ")": ".X..|..X.|..X.|..X.|.X..", "[": ".XX.|.X..|.X..|.X..|.XX.",
    "]": ".XX.|..X.|..X.|..X.|.XX.", "!": ".X..|.X..|.X..|....|.X..",
    "?": ".XX.|X..X|..X.|....|..X.", "*": "....|X.X.|.X..|X.X.|....",
    "<": "...X|..X.|.X..|..X.|...X", ">": "X...|.X..|..X.|.X..|X...",
    "#": ".X.X|XXXX|.X.X|XXXX|.X.X", "'": ".X..|.X..|....|....|....",
    '"': "X.X.|X.X.|....|....|....", "@": ".XX.|X..X|X.XX|X...|.XXX",
    "&": ".X..|X.X.|.X.X|X.X.|.X.X", "$": ".XXX|XX..|.XX.|..XX|XXX.",
    "^": ".X..|X.X.|....|....|....", "|": ".X..|.X..|.X..|.X..|.X..",
    "~": "....|.X.X|X.X.|....|....", "{": "..XX|.X..|XX..|.X..|..XX",
    "}": "XX..|..X.|..XX|..X.|XX..", "`": "X...|.X..|....|....|....",
}

_MEASURED = {
    'A': '.XX.|X..X|XXXX|X..X|X..X',
    'B': 'XXX.|X..X|XXX.|X..X|XXX.',
    'C': '.XX.|X..X|X...|X..X|.XX.',
    'D': 'XXX.|X..X|X..X|X..X|XXX.',
    'E': 'XXXX|X...|XXX.|X...|XXXX',
    'F': 'XXXX|X...|XXX.|X...|X...',
    'G': '.XX.|X...|X.XX|X..X|.XX.',
    'H': 'X..X|X..X|XXXX|X..X|X..X',
    'I': '.X..|.X..|.X..|.X..|.X..',
    'J': '...X|...X|...X|X..X|.XX.',
    'K': 'X..X|X.X.|XX..|X.X.|X..X',
    'L': 'X...|X...|X...|X...|XXXX',
    'M': 'X..X|XXXX|X..X|X..X|X..X',
    'N': 'X..X|XX.X|X.XX|X..X|X..X',
    'O': '.XX.|X..X|X..X|X..X|.XX.',
    'P': 'XXX.|X..X|XXX.|X...|X...',
    'Q': '.XX.|X..X|X..X|X.XX|.XXX',
    'R': 'XXX.|X..X|XXX.|X.X.|X..X',
    'S': '.XXX|X...|.XX.|...X|XXX.',
    'T': 'XXX.|.X..|.X..|.X..|.X..',
    'U': 'X..X|X..X|X..X|X..X|.XX.',
    'V': 'X.X.|X.X.|X.X.|X.X.|.X..',
    'W': 'X..X|X..X|X..X|XXXX|X..X',
    'X': 'X..X|X..X|.XX.|X..X|X..X',
    'Y': 'X.X.|X.X.|.X..|.X..|.X..',
    'Z': 'XXXX|...X|.XX.|X...|XXXX',
    '0': '.XX.|X.XX|XX.X|X..X|.XX.',
    '1': '..X.|.XX.|..X.|..X.|..X.',
    '2': '.XX.|X..X|..X.|.X..|XXXX',
    '3': 'XXX.|...X|.XX.|...X|XXX.',
    '4': 'X..X|X..X|XXXX|...X|...X',
    '5': 'XXXX|X...|XXX.|...X|XXX.',
    '6': '.XX.|X...|XXX.|X..X|.XX.',
    '7': 'XXXX|...X|..X.|..X.|..X.',
    '8': '.XX.|X..X|.XX.|X..X|.XX.',
    '9': '.XX.|X..X|.XXX|...X|.XX.',
    '!': '.X..|.X..|.X..|....|.X..',
    '#': 'X.X.|XXXX|X.X.|XXXX|X.X.',
    '$': '.XXX|X.X.|.XX.|.X.X|XXX.',
    '%': 'XX..|...X|.XX.|X...|..XX',
    '&': '.X..|X.X.|.X..|X.X.|.X.X',
    "'": '.X..|.X..|....|....|....',
    '(': '..X.|.X..|.X..|.X..|..X.',
    ')': '.X..|..X.|..X.|..X.|.X..',
    '*': 'X..X|.XX.|XXXX|.XX.|X..X',
    '+': '....|.X..|XXX.|.X..|....',
    ',': '....|....|....|.X..|X...',
    '-': '....|....|XXX.|....|....',
    '.': '....|....|....|....|.X..',
    '/': '..X.|..X.|.X..|X...|X...',
    ':': '....|.X..|....|.X..|....',
    ';': '....|.X..|....|.X..|.X..',
    '<': '..X.|.X..|X...|.X..|..X.',
    '=': '....|XXX.|....|XXX.|....',
    '>': 'X...|.X..|..X.|.X..|X...',
    '?': 'XX..|..X.|.X..|....|.X..',
    '@': '.XX.|X..X|X.XX|X...|.XXX',
    '[': '.XX.|.X..|.X..|.X..|.XX.',
    ']': '.XX.|..X.|..X.|..X.|.XX.',
    '_': '....|....|....|....|XXXX',
    '{': '.XX.|.X..|XX..|.X..|.XX.',
    '}': 'XX..|.X..|.XX.|.X..|XX..',
}

MEASURED_CHARS = frozenset(_MEASURED) | {" "}
_RAW.update(_MEASURED)       # o que foi medido vale mais que o desenho próprio
GLYPHS = {ch: [row for row in raw.split("|")] for ch, raw in _RAW.items()}
for _ch, _rows in GLYPHS.items():
    assert len(_rows) == CHAR_H and all(len(r) == 4 for r in _rows), _ch


def glyph(ch):
    """Linhas do glifo (5 strings de 4 colunas, 'X' = pixel aceso)."""
    return GLYPHS.get(ch) or GLYPHS.get(ch.upper()) or GLYPHS["?"]
