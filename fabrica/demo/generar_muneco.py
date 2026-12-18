"""Genera por programa el arte de relleno del 'Muñeco' (muñeco de palitos con algo de volumen).

Es 100 % original: se dibuja con Pillow a partir de ángulos de brazos y piernas.
No usa ningún sprite de Kung Fu Man ni de otro personaje.

    python fabrica/demo/generar_muneco.py [carpeta_salida]   (por defecto fabrica/demo/muneco_arte)

Deja en la carpeta: personaje.json y una subcarpeta por ranura con PNG sobre fondo verde liso,
cámara fija, personaje completo, misma escala, mirando a la derecha: justo lo que pide la guía.
"""
import json, math, os, shutil, sys

from PIL import Image, ImageDraw, ImageFilter

TAM = 640
SUELO = 560
FONDO = (70, 200, 110)          # verde liso; el muñeco no usa este color
PIEL, CAMISA, PANTALON, ZAPATO, CINTA = (244, 196, 150), (40, 90, 210), (45, 45, 70), (210, 70, 40), (220, 40, 50)
MUSLO, PANTORRILLA, TRONCO, BRAZO, ANTEBRAZO, CUELLO, CABEZA = 78, 78, 112, 62, 58, 14, 30


def rot(p, ang, c):
    a = math.radians(ang)
    x, y = p[0] - c[0], p[1] - c[1]
    return (c[0] + x * math.cos(a) - y * math.sin(a), c[1] + x * math.sin(a) + y * math.cos(a))


def pose(lean=0, fl=(15, -5), bl=(-15, -10), fa=(30, 110), ba=(10, 100), giro=0, alto=None):
    """Ángulos en grados medidos desde 'recto hacia abajo', positivo = hacia adelante (derecha).
    fl/bl: (muslo, pantorrilla) pierna de adelante/atrás. fa/ba: (brazo, antebrazo). lean: tronco inclinado.
    giro: gira todo el cuerpo alrededor de la cadera (negativo = cae de espaldas)."""
    def pierna(t, s):
        ra, rb = math.radians(t), math.radians(s)
        rodilla = (MUSLO * math.sin(ra), MUSLO * math.cos(ra))
        pie = (rodilla[0] + PANTORRILLA * math.sin(rb), rodilla[1] + PANTORRILLA * math.cos(rb))
        return rodilla, pie
    cad = (0.0, 0.0)
    fr, ff = pierna(*fl)
    br, bf = pierna(*bl)
    la = math.radians(lean)
    cuello = (TRONCO * math.sin(la), -TRONCO * math.cos(la))
    hombro = (cuello[0] * 0.92, cuello[1] * 0.92)
    cabeza = (cuello[0] + (CUELLO + CABEZA) * math.sin(la), cuello[1] - (CUELLO + CABEZA) * math.cos(la))

    def brazo(a, f):
        r1, r2 = math.radians(a), math.radians(f)
        codo = (hombro[0] + BRAZO * math.sin(r1), hombro[1] + BRAZO * math.cos(r1))
        mano = (codo[0] + ANTEBRAZO * math.sin(r2), codo[1] + ANTEBRAZO * math.cos(r2))
        return codo, mano
    fc, fm = brazo(*fa)
    bc, bm = brazo(*ba)
    p = dict(cad=cad, cuello=cuello, hombro=hombro, cabeza=cabeza, fr=fr, ff=ff, br=br, bf=bf, fc=fc, fm=fm, bc=bc, bm=bm)
    if giro:
        p = {k: rot(v, giro, cad) for k, v in p.items()}
    # apoyar el punto más bajo del cuerpo en el suelo
    bajo = max(v[1] for v in p.values()) + 6
    if alto is not None:
        bajo = max(v[1] for k, v in p.items() if k in ("ff", "bf")) + 6 - alto
    return {k: (v[0], v[1] - bajo + SUELO) for k, v in p.items()}


def segmento(d, a, b, ancho, color, claro):
    d.line([a, b], fill=(20, 20, 30), width=ancho + 6)
    for p in (a, b):
        d.ellipse([p[0] - ancho / 2 - 3, p[1] - ancho / 2 - 3, p[0] + ancho / 2 + 3, p[1] + ancho / 2 + 3], fill=(20, 20, 30))
    d.line([a, b], fill=color, width=ancho)
    for p in (a, b):
        d.ellipse([p[0] - ancho / 2, p[1] - ancho / 2, p[0] + ancho / 2, p[1] + ancho / 2], fill=color)
    # brillo para dar volumen
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy) or 1
    ox, oy = -dy / n * ancho * 0.22, dx / n * ancho * 0.22
    d.line([(a[0] + ox, a[1] + oy), (b[0] + ox, b[1] + oy)], fill=claro, width=max(2, ancho // 4))


def dibujar(p):
    ss = 2
    img = Image.new("RGB", (TAM * ss, TAM * ss), FONDO)
    d = ImageDraw.Draw(img)
    P = {k: (v[0] * ss + TAM * ss / 2, v[1] * ss) for k, v in p.items()}

    def seg(a, b, w, c, cl):
        segmento(d, P[a], P[b], w * ss, c, cl)
    osc = lambda c: tuple(int(x * 0.62) for x in c)
    claro = lambda c: tuple(min(255, int(x * 1.3 + 25)) for x in c)
    # atrás
    seg("cad", "br", 30, osc(PANTALON), PANTALON); seg("br", "bf", 26, osc(PANTALON), PANTALON)
    d.ellipse([P["bf"][0] - 22 * ss, P["bf"][1] - 12 * ss, P["bf"][0] + 30 * ss, P["bf"][1] + 12 * ss], fill=osc(ZAPATO))
    seg("hombro", "bc", 22, osc(CAMISA), CAMISA); seg("bc", "bm", 20, osc(PIEL), PIEL)
    # tronco y cabeza
    seg("cad", "cuello", 54, CAMISA, claro(CAMISA))
    seg("cuello", "cabeza", 16, PIEL, claro(PIEL))
    cx, cy = P["cabeza"]
    r = CABEZA * ss
    for i in range(10):
        k = i / 10
        col = tuple(int(PIEL[j] * (0.78 + 0.28 * k)) for j in range(3))
        rr = r * (1 - k * 0.7)
        d.ellipse([cx - rr - k * r * 0.12, cy - rr - k * r * 0.12, cx + rr - k * r * 0.12, cy + rr - k * r * 0.12], fill=col)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(20, 20, 30), width=3 * ss)
    d.rectangle([cx - r, cy - r * 0.45, cx + r, cy - r * 0.15], fill=CINTA)
    d.ellipse([cx + r * 0.25, cy - r * 0.05, cx + r * 0.5, cy + r * 0.2], fill=(20, 20, 30))
    # delante
    seg("cad", "fr", 30, PANTALON, claro(PANTALON)); seg("fr", "ff", 26, PANTALON, claro(PANTALON))
    d.ellipse([P["ff"][0] - 22 * ss, P["ff"][1] - 12 * ss, P["ff"][0] + 30 * ss, P["ff"][1] + 12 * ss], fill=ZAPATO, outline=(20, 20, 30), width=3 * ss)
    seg("hombro", "fc", 24, CAMISA, claro(CAMISA)); seg("fc", "fm", 21, PIEL, claro(PIEL))
    d.ellipse([P["fm"][0] - 14 * ss, P["fm"][1] - 14 * ss, P["fm"][0] + 14 * ss, P["fm"][1] + 14 * ss], fill=PIEL, outline=(20, 20, 30), width=3 * ss)
    return img.resize((TAM, TAM), Image.LANCZOS)


# --------------------------------------------------------------- las ranuras
def ciclo(n, f):
    return [f(i / n) for i in range(n)]


def caminar(sentido):
    def f(t):
        s = math.sin(2 * math.pi * t) * sentido
        c = math.cos(2 * math.pi * t) * sentido
        return pose(lean=3, fl=(28 * s, 28 * s - 22 * max(0, c)), bl=(-28 * s, -28 * s - 22 * max(0, -c)),
                    fa=(-25 * s, 40), ba=(25 * s, 40))
    return ciclo(8, f)


RANURAS = {
    "reposo": [pose(lean=2 + math.sin(i / 6 * math.pi) * 2.5, fa=(30 + i % 3, 108), ba=(8, 98)) for i in range(6)],
    "caminar_adelante": caminar(1),
    "caminar_atras": caminar(-1),
    "agacharse": [pose(lean=8, fl=(35, -20), bl=(-20, -50)), pose(lean=14, fl=(60, -15), bl=(-30, -70)),
                  pose(lean=18, fl=(75, -5), bl=(-40, -85), fa=(35, 105), ba=(15, 100))],
    "salto": [pose(lean=15, fl=(60, -20), bl=(-30, -70)), pose(lean=0, fl=(10, 5), bl=(-10, -5), fa=(-20, 20), ba=(-30, 10)),
              pose(lean=0, fl=(5, 0), bl=(-5, 0), fa=(-150, -170), ba=(-160, -170), alto=0),
              pose(lean=10, fl=(80, -40), bl=(30, -80), fa=(40, 100), ba=(30, 100), alto=0),
              pose(lean=0, fl=(8, 2), bl=(-8, -2), fa=(-40, -20), ba=(-50, -30), alto=0),
              pose(lean=10, fl=(40, -30), bl=(-10, -50))],
    "puno_debil": [pose(lean=8, fa=(60, 100), ba=(10, 90)), pose(lean=10, fa=(88, 90), ba=(8, 95)), pose(lean=5, fa=(55, 100), ba=(10, 90))],
    "puno_fuerte": [pose(lean=-8, fa=(-20, 30), ba=(10, 90)), pose(lean=5, fl=(25, 10), fa=(30, 80), ba=(8, 95)),
                    pose(lean=18, fl=(45, 15), bl=(-35, -15), fa=(92, 92), ba=(-20, 20)), pose(lean=18, fl=(45, 15), bl=(-35, -15), fa=(92, 92), ba=(-20, 20)),
                    pose(lean=10, fa=(60, 100), ba=(10, 90)), pose(lean=3, fa=(32, 108), ba=(8, 98))],
    "patada_debil": [pose(lean=-5, fl=(55, 10)), pose(lean=-14, fl=(85, 88), fa=(20, 80), ba=(-30, 30)), pose(lean=-6, fl=(50, 20))],
    "patada_fuerte": [pose(lean=-5, fl=(20, -10), bl=(-30, -20)), pose(lean=-10, fl=(75, -20), fa=(10, 100)),
                      pose(lean=-22, fl=(88, 88), bl=(-10, -10), fa=(30, 90), ba=(-40, 20)), pose(lean=-22, fl=(88, 88), bl=(-10, -10), fa=(30, 90), ba=(-40, 20)),
                      pose(lean=-8, fl=(60, 10)), pose(lean=2, fl=(15, -5))],
    "agachado_patada_debil": [pose(lean=15, fl=(75, 0), bl=(-40, -85)), pose(lean=20, fl=(88, 88), bl=(-40, -85), fa=(40, 100)),
                              pose(lean=22, fl=(88, 88), bl=(-40, -85), fa=(40, 100)), pose(lean=15, fl=(75, 0), bl=(-40, -85))],
    "aire_patada_debil": [pose(lean=5, fl=(70, 0), bl=(10, -30), alto=0), pose(lean=-10, fl=(88, 88), bl=(10, -40), alto=0),
                          pose(lean=-5, fl=(80, 40), bl=(10, -40), alto=0)],
    "especial_palma": [pose(lean=12, fl=(50, -10), bl=(-35, -50), fa=(10, 120), ba=(5, 120)) for _ in range(2)] +
                      [pose(lean=22, fl=(60, -5), bl=(-30, -30), fa=(88, 88), ba=(30, 100)) for _ in range(4)] +
                      [pose(lean=8, fa=(60, 100), ba=(10, 90)), pose(lean=2)],
    "bloqueo_pie": [pose(lean=-4, fa=(20, 170), ba=(20, 160)), pose(lean=-10, fa=(15, 175), ba=(15, 165)), pose(lean=-14, fl=(10, 0), fa=(15, 175), ba=(15, 165))],
    "dano_alto": [pose(lean=-14, fa=(-20, 20), ba=(-30, 10)), pose(lean=-22, fa=(-35, 0), ba=(-40, 0)), pose(lean=-12, fa=(-10, 40), ba=(-20, 30)), pose(lean=-4, fa=(10, 60), ba=(0, 40))],
    "dano_bajo": [pose(lean=28, fl=(25, 5), fa=(40, 40), ba=(35, 40)), pose(lean=38, fl=(30, 10), fa=(50, 30), ba=(45, 30)), pose(lean=20, fa=(35, 60), ba=(25, 60))],
    "dano_aire": [pose(lean=-20, fl=(30, 10), bl=(10, -20), alto=0), pose(lean=0, fl=(20, 5), bl=(0, -10), giro=-35, alto=0),
                  pose(lean=0, fl=(10, 0), bl=(0, -5), giro=-80, alto=0), pose(lean=0, fl=(10, 0), bl=(0, -5), giro=-130, alto=0)],
    "caida": [pose(lean=0, fl=(10, 0), bl=(0, -5), giro=-85), pose(lean=0, fl=(25, 5), bl=(10, -10), giro=-78),
              pose(lean=0, fl=(5, 0), bl=(-5, -5), giro=-90, fa=(20, 20), ba=(20, 20)),
              pose(lean=-30, fl=(65, 0), bl=(40, 0), fa=(30, 60), ba=(10, 60)),
              pose(lean=0, fl=(5, 0), bl=(-5, -5), giro=-90, fa=(30, 30), ba=(30, 30))],
    "victoria": [pose(lean=0, fa=(40 + i * 18, 40 + i * 20), ba=(-30 - i * 8, -30)) for i in range(7)],
    "derrota": [pose(lean=20, fl=(40, -20), bl=(-30, -70), fa=(30, 30), ba=(30, 30)), pose(lean=35, fl=(60, -10), bl=(-45, -85), fa=(35, 20), ba=(35, 20)),
                pose(lean=50, fl=(70, -5), bl=(-50, -90), fa=(30, 10), ba=(30, 10)), pose(lean=55, fl=(75, 0), bl=(-55, -90), fa=(25, 5), ba=(25, 5))],
}


def main():
    salida = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "muneco_arte"))
    shutil.rmtree(salida, ignore_errors=True)
    os.makedirs(salida)
    json.dump({"id": "muneco", "nombre": "Muneco", "plantilla": "equilibrado", "autor": "Fábrica de personajes (demo)"},
              open(os.path.join(salida, "personaje.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    for nombre, poses in RANURAS.items():
        os.makedirs(os.path.join(salida, nombre))
        for i, p in enumerate(poses):
            dibujar(p).save(os.path.join(salida, nombre, f"{i + 1:02d}.png"))
    print(f"Arte del muñeco en {salida} ({len(RANURAS)} ranuras)")


if __name__ == "__main__":
    main()
