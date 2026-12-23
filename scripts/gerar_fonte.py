"""Desenha a Ficha, a fonte de títulos do ContextForge.

A ideia: "ficha" é a tradução de token, e o agente vive de encaixar fichas num
espaço contado. Cada letra é um bloco cheio, aberto só por fendas da mesma largura.

Uso:
    pip install fonttools brotli shapely
    python scripts/gerar_fonte.py
"""
from __future__ import annotations

import math
import unicodedata
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from shapely import affinity
from shapely.geometry import LineString, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

RAIZ = Path(__file__).resolve().parents[1]
SAIDA = RAIZ / "web" / "fonts" / "ficha.woff2"

X, CAP, ASC, DESC = 540, 720, 760, -190
F = 58  # largura das fendas
RAIO = 96
HASTE = 173


def bloco(x0, y0, x1, y1, redondo=""):
    """Retângulo com os cantos pedidos arredondados: a, b, c, d = cima-esquerda, cima-direita, baixo-direita, baixo-esquerda."""
    forma = box(x0, y0, x1, y1)
    if not redondo:
        return forma
    raio = min(RAIO, (x1 - x0) * 0.45, (y1 - y0) * 0.45)
    mole = forma.buffer(-raio).buffer(raio, quad_segs=10)
    r = raio + 1
    cantos = {"a": box(x0, y1 - r, x0 + r, y1), "b": box(x1 - r, y1 - r, x1, y1), "c": box(x1 - r, y0, x1, y0 + r), "d": box(x0, y0, x0 + r, y0 + r)}
    return une(mole, *(canto for nome, canto in cantos.items() if nome not in redondo))


def une(*formas):
    return unary_union(formas)


def tira(forma, *cortes):
    return forma.difference(une(*cortes))


def v(x, y0, y1):
    return box(x - F / 2, y0, x + F / 2, y1)


def h(y, x0, x1):
    return box(x0, y - F / 2, x1, y + F / 2)


def P(*pontos):
    return Polygon(pontos)


FORA = 2000


def minusculas():
    g, w, c, H = {}, 400, 200, HASTE
    corpo = lambda redondo: bloco(0, 0, w, X, redondo)
    olho = v(c, 150, 390)
    g["o"] = tira(corpo("abcd"), olho)
    g["a"] = tira(corpo("abd"), h(372, -9, 222), h(180, 135, 252))
    g["e"] = tira(corpo("abcd"), h(172, 178, FORA), h(364, 140, 262))
    g["b"] = tira(une(corpo("bc"), box(0, 0, H, ASC)), olho)
    g["d"] = tira(une(corpo("ad"), box(w - H, 0, w, ASC)), olho)
    g["p"] = tira(une(corpo("bc"), box(0, DESC, H, X)), olho)
    g["q"] = tira(une(corpo("ad"), box(w - H, DESC, w, X)), olho)
    g["c"] = tira(corpo("abcd"), box(172, 205, FORA, 335))
    g["g"] = tira(bloco(0, DESC, w, X, "ac"), v(c, 185, 400), h(-2, -9, 228))
    g["n"] = tira(corpo("b"), v(c, -9, 385))
    g["h"] = tira(une(corpo("b"), box(0, 0, H, ASC)), v(c, -9, 385))
    g["u"] = tira(corpo("d"), v(c, 155, FORA))
    g["m"] = tira(bloco(0, 0, 627, X, "b"), v(c, -9, 385), v(427, -9, 385))
    g["r"] = une(box(0, 0, H, X), bloco(40, 345, 312, X, "b"))
    g["i"] = une(box(0, 0, H, X), box(0, X + F, H, X + F + 150))
    g["j"] = une(box(110, DESC, 110 + H, X), bloco(0, DESC, 200, DESC + 150, ""), box(110, X + F, 110 + H, X + F + 150))
    g["l"] = box(0, 0, H, ASC)
    g["f"] = une(bloco(62, 0, 62 + H, ASC, "a"), box(150, X + F, 332, ASC), box(0, 385, 322, X))
    g["t"] = une(bloco(62, 0, 62 + H, 690, "d"), box(150, 0, 330, 150), box(0, 385, 330, X))
    g["k"] = tira(une(box(0, 0, 432, X), box(0, 0, H, ASC)).difference(box(H + F, X, FORA, FORA)),
                  v(c, 345, FORA), v(c, -9, 195), P((433, 395), (268, 270), (433, 145)))
    g["s"] = tira(corpo("abcd"), h(364, 178, FORA), h(176, -9, 222))
    g["v"] = tira(P((0, X), (436, X), (312, 0), (124, 0)), P((184, X + 1), (252, X + 1), (218, 150)))
    g["w"] = tira(P((0, X), (668, X), (566, 0), (102, 0)), P((183, X + 1), (249, X + 1), (222, 150)), P((419, X + 1), (485, X + 1), (446, 150)), P((300, -1), (368, -1), (334, 330)))
    g["x"] = tira(box(0, 0, 440, X), P((170, X + 1), (270, X + 1), (220, 372)), P((170, -1), (270, -1), (220, 168)), P((-1, 405), (-1, 135), (92, 270)), P((441, 405), (441, 135), (348, 270)))
    g["y"] = tira(P((0, X), (436, X), (252, DESC), (58, DESC), (120, 10)), P((184, X + 1), (252, X + 1), (218, 160)))
    g["z"] = tira(box(0, 0, 392, X), P((-1, 385), (200, 385), (-1, 172)), P((393, 155), (192, 155), (393, 368)))
    return g


def maiusculas():
    g, w, c, H = {}, 440, 220, 185
    corpo = lambda redondo: bloco(0, 0, w, CAP, redondo)
    olho = v(c, 165, 555)
    g["O"] = tira(corpo("abcd"), olho)
    g["Q"] = une(g["O"], P((235, 40), (400, 60), (478, -110), (300, -110)))
    g["D"] = tira(corpo("bc"), olho)
    g["A"] = tira(corpo("ab"), v(c, -9, 195), v(c, 345, 560))
    g["B"] = tira(corpo("bc"), v(c, 440, 580), v(c, 135, 290), P((441, 410), (441, 320), (388, 365)))
    g["C"] = tira(corpo("abcd"), box(185, 285, FORA, 435))
    g["G"] = tira(corpo("abcd"), h(450, 193, FORA), v(220, 215, 460))
    g["E"] = tira(box(0, 0, 385, CAP), h(478, H, FORA), h(242, H, FORA))
    g["F"] = tira(box(0, 0, 375, CAP), h(478, H, FORA), box(H, -9, FORA, 215))
    g["H"] = tira(box(0, 0, w, CAP), v(c, 432, FORA), v(c, -9, 288))
    g["I"] = box(0, 0, H, CAP)
    g["J"] = tira(bloco(0, 0, 400, CAP, "cd"), box(-9, 300, 215, FORA), v(188, 160, 305))
    g["K"] = tira(box(0, 0, 470, CAP), v(212, 448, FORA), v(212, -9, 272), P((471, 540), (290, 360), (471, 180)))
    g["L"] = une(box(0, 0, H, CAP), box(0, 0, 372, 168))
    g["M"] = tira(box(0, 0, 680, CAP), P((258, CAP + 1), (422, CAP + 1), (340, 500)), v(212, -9, 440), v(468, -9, 440))
    g["N"] = tira(box(0, 0, 478, CAP), P((196, CAP + 1), (293, CAP + 1), (293, 330)), P((185, -1), (282, -1), (185, 390)))
    g["P"] = tira(une(box(0, 0, H, CAP), bloco(0, 235, 430, CAP, "bc")), v(212, 395, 560))
    g["R"] = tira(corpo("b"), v(c, 425, 575), v(c, -9, 265), P((441, 390), (441, 300), (388, 345)))
    g["S"] = tira(corpo("abcd"), h(484, 193, FORA), h(236, -9, 247))
    g["T"] = une(box(0, CAP - 168, 440, CAP), box(127, 0, 313, CAP))
    g["U"] = tira(corpo("cd"), v(c, 170, FORA))
    g["V"] = tira(P((0, CAP), (478, CAP), (338, 0), (140, 0)), P((201, CAP + 1), (277, CAP + 1), (239, 180)))
    g["W"] = tira(P((0, CAP), (720, CAP), (612, 0), (108, 0)), P((198, CAP + 1), (268, CAP + 1), (238, 170)), P((452, CAP + 1), (522, CAP + 1), (482, 170)), P((324, -1), (396, -1), (360, 460)))
    g["X"] = tira(box(0, 0, 480, CAP), P((184, CAP + 1), (296, CAP + 1), (240, 495)), P((184, -1), (296, -1), (240, 225)), P((-1, 545), (-1, 175), (100, 360)), P((481, 545), (481, 175), (380, 360)))
    g["Y"] = tira(P((0, CAP), (478, CAP), (332, 270), (332, 0), (146, 0), (146, 270)), P((201, CAP + 1), (277, CAP + 1), (239, 400)))
    g["Z"] = tira(box(0, 0, 420, CAP), P((-1, 552), (205, 552), (-1, 200)), P((421, 168), (215, 168), (421, 520)))
    return g


def numeros():
    w, c = 420, 210
    corpo = lambda redondo: bloco(0, 0, w, CAP, redondo)
    g = {"0": tira(corpo("abcd"), v(c, 165, 555)), "1": une(box(105, 0, 290, CAP), P((0, 520), (0, 640), (110, CAP), (110, 520)))}
    g["2"] = tira(corpo("ab"), h(478, -9, 235), h(222, 187, FORA))
    g["3"] = tira(corpo("bc"), h(484, -9, 235), h(236, -9, 235), P((421, 405), (421, 315), (368, 360)))
    g["4"] = tira(corpo(""), v(c, 340, FORA), box(-9, -9, 235, 172))
    g["5"] = tira(corpo("c"), h(496, 187, FORA), h(222, -9, 235))
    g["6"] = tira(corpo("abcd"), h(505, 187, FORA), v(c, 140, 300))
    g["7"] = P((0, CAP), (420, CAP), (420, 560), (262, 0), (68, 0), (222, 552), (0, 552))
    g["8"] = tira(corpo("abcd"), v(c, 445, 575), v(c, 140, 285), P((421, 405), (421, 325), (374, 365)), P((-1, 405), (-1, 325), (46, 365)))
    g["9"] = affinity.rotate(g["6"], 180, origin=(c, CAP / 2))
    return g


def sinais():
    p = 160
    virgula = P((0, p), (p, p), (p, 0), (90, -120), (10, -120), (50, 0), (0, 0))
    g = {".": box(0, 0, p, p), ",": virgula, ":": une(box(0, 0, p, p), box(0, 320, p, 320 + p)), ";": une(virgula, box(0, 320, p, 320 + p))}
    g["!"] = une(box(0, 0, p, p), box(0, p + F, p, CAP))
    g["?"] = une(box(125, 0, 125 + p, p), tira(bloco(0, p + F, 400, CAP, "ab"), box(-9, 0, 125, 470), box(125 + p, 0, FORA, 335), h(497, -9, 215)))
    g["-"], g["–"], g["—"] = box(0, 215, 230, 335), box(0, 215, 400, 335), box(0, 215, 700, 335)
    g["/"] = P((0, -60), (150, -60), (360, CAP + 40), (210, CAP + 40))
    g["("] = tira(bloco(0, DESC, 260, ASC, "ad"), box(HASTE, DESC + 130, FORA, ASC - 130))
    g[")"] = affinity.scale(g["("], -1, 1, origin=(130, 0))
    aspa = P((0, CAP), (130, CAP), (130, 600), (70, 470), (0, 470), (30, 590), (0, 590))
    g["’"], g["‘"] = aspa, affinity.rotate(aspa, 180, origin=(65, 595))
    g["”"], g["“"] = (une(a, affinity.translate(a, 130 + F)) for a in (g["’"], g["‘"]))
    g["'"], g['"'] = box(0, 460, 130, CAP), une(box(0, 460, 130, CAP), box(130 + F, 460, 260 + F, CAP))
    aro = tira(bloco(0, 0, 260, 330, "abcd"), v(130, 100, 230))
    g["%"] = une(affinity.translate(aro, 0, CAP - 330), affinity.translate(aro, 380, 0), P((130, 0), (250, 0), (510, CAP), (390, CAP)))
    g["+"], g["="] = une(box(0, 215, 400, 335), box(140, 75, 260, 475)), une(box(0, 125, 380, 245), box(0, 299, 380, 419))
    return g


ACENTOS = {
    "agudo": P((0, 0), (130, 0), (250, 150), (90, 150)),
    "grave": P((250, 0), (120, 0), (0, 150), (160, 150)),
    "circunflexo": P((0, 0), (120, 0), (175, 60), (230, 0), (350, 0), (245, 150), (105, 150)),
    "til": LineString([(340 * i / 40, 70 + 30 * math.sin(2 * math.pi * i / 40)) for i in range(41)]).buffer(52, cap_style="flat"),
    "trema": une(box(0, 0, 150, 130), box(150 + F, 0, 300 + F, 130)),
}
ACENTUADAS = {"áéíóú": "agudo", "àèìòù": "grave", "âêîôû": "circunflexo", "ãõñ": "til", "äëïöü": "trema"}


def contornos(forma):
    pen = TTGlyphPen(None)
    for poligono in getattr(forma, "geoms", [forma]):
        if not isinstance(poligono, Polygon) or poligono.area < 60:
            continue
        poligono = orient(poligono.simplify(0.7), -1)
        for anel in [poligono.exterior, *poligono.interiors]:
            pontos = [(round(x), round(y)) for x, y in anel.coords[:-1]]
            pen.moveTo(pontos[0])
            for p in pontos[1:]:
                pen.lineTo(p)
            pen.closePath()
    return pen.glyph()


def gravar(nome, descricao, formas, lado, espaco, kern, x, cap):
    """formas: caractere -> desenho. lado(ch) -> folga à esquerda e à direita."""
    nomes = {ch: f"uni{ord(ch):04X}" for ch in formas}
    vazio = TTGlyphPen(None).glyph()
    glifos, metricas = {".notdef": vazio, "space": vazio}, {".notdef": (400, 0), "space": (espaco, 0)}
    for ch, forma in formas.items():
        x0, _, x1, _ = forma.bounds
        esquerda, direita = lado(ch)
        glifos[nomes[ch]] = contornos(affinity.translate(forma, esquerda - x0))
        metricas[nomes[ch]] = (round(x1 - x0 + esquerda + direita), round(esquerda))
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(list(glifos))
    fb.setupCharacterMap({32: "space", 160: "space", **{ord(ch): n for ch, n in nomes.items()}})
    fb.setupGlyf(glifos)
    fb.setupHorizontalMetrics(metricas)
    fb.setupHorizontalHeader(ascent=960, descent=-240)
    fb.setupNameTable({"familyName": nome, "styleName": "Bold", "uniqueFontIdentifier": f"{nome} Bold 1.0", "fullName": f"{nome} Bold",
                       "psName": f"{nome}-Bold", "version": "Version 1.0", "designer": "Gabriel Arcanjo", "description": descricao})
    fb.setupOS2(sTypoAscender=960, sTypoDescender=-240, sTypoLineGap=0, usWinAscent=960, usWinDescent=240, usWeightClass=700,
                sxHeight=x, sCapHeight=cap, fsSelection=0x20)
    fb.updateHead(macStyle=1)
    fb.setupPost()
    pares = "\n".join(f"  pos {nomes[a]} {nomes[b]} {v};" for (as_, bs), v in kern.items() for a in as_ for b in bs)
    fb.addOpenTypeFeatures(f"feature kern {{\n{pares}\n}} kern;")
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    fb.font.flavor = "woff2"
    fb.font.save(SAIDA)
    print(f"{SAIDA.relative_to(RAIZ)}: {SAIDA.stat().st_size / 1024:.1f} KB, {len(formas)} letras e sinais")


def main() -> None:
    base = {**minusculas(), **maiusculas(), **numeros(), **sinais()}
    base["$"] = une(base["S"], box(150, -80, 290, CAP + 80).difference(box(0, 0, 440, CAP)))
    for letras, acento in ACENTUADAS.items():
        marca = ACENTOS[acento]
        for ch in letras + letras.upper():
            letra = unicodedata.normalize("NFD", ch)[0]
            corpo = box(0, 0, HASTE, X) if letra == "i" else base[letra]
            meio, centro = (corpo.bounds[0] + corpo.bounds[2]) / 2, (marca.bounds[0] + marca.bounds[2]) / 2
            base[ch] = une(corpo, affinity.translate(marca, meio - centro, (CAP if ch.isupper() else X) + F))
    for ch, letra in (("ç", "c"), ("Ç", "C")):
        base[ch] = une(base[letra], P((140, 10), (270, 10), (290, -190), (100, -190), (100, -100), (165, -100)))
    lado = lambda ch: (16, 16) if ch in "vwxyzVWXYAT7/" else (32, 32)
    kern = {("VWYT", "aeocgsáãâéêóõô"): -30, ("TVY", ".,"): -90, ("r", "aeocgdq.,"): -14, ("L", "TVY"): -40, ("f", "aeo"): -10}
    gravar("Ficha", "Fonte de titulos do ContextForge Agent.", base, lado, 220, kern, X, CAP)


if __name__ == "__main__":
    main()
