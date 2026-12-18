"""Piezas compartidas de la Fábrica de personajes: plantilla, .air y archivos SFF.

Formato de SFF elegido: SFF v1 con PCX de 256 colores (ver DECISIONES en GUIA_GENERACION.md).
Este motor (engine/src/image.go) lee v1 (PCX con RLE y paleta de 256 colores) y v2
(PNG 10/11/12, RLE, LZ5...). v1 gana por sencillez: un solo codificador (RLE de PCX,
unas 15 líneas), una paleta compartida por todos los cuadros y nada de PNG/compresión.
"""
import json, os, re, struct, sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
PLANTILLAS = os.path.join(AQUI, "plantillas")


def cargar_plantilla(nombre="equilibrado"):
    ruta = os.path.join(PLANTILLAS, nombre)
    if not os.path.isfile(os.path.join(ruta, "plantilla.json")):
        sys.exit(f"No existe la plantilla '{nombre}'. Disponibles: " + ", ".join(sorted(os.listdir(PLANTILLAS))))
    p = json.load(open(os.path.join(ruta, "plantilla.json"), encoding="utf-8"))
    p["_ruta"] = ruta
    return p


# ---------------------------------------------------------------- .air
def leer_air(texto):
    """Devuelve {accion: [(grupo, indice, ticks), ...]} (sin cajas)."""
    acciones, cur = {}, None
    for ln in texto.splitlines():
        ln = ln.split(";")[0].strip()
        m = re.match(r"\[Begin Action\s+(-?\d+)\]", ln, re.I)
        if m:
            cur = int(m.group(1)); acciones[cur] = []; continue
        if cur is None or ln.lower().startswith("clsn"):
            continue
        m = re.match(r"(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)", ln)
        if m:
            acciones[cur].append((int(m.group(1)), int(m.group(2)), int(m.group(5))))
    return acciones


def sprites_usados(acciones):
    return {(g, n) for fr in acciones.values() for g, n, _ in fr if g >= 0}


# ---------------------------------------------------------------- SFF v1
def _rle_pcx(filas, bpl):
    out = bytearray()
    for fila in filas:
        fila = bytes(fila) + b"\x00" * (bpl - len(fila))
        i = 0
        while i < bpl:
            v, n = fila[i], 1
            while i + n < bpl and fila[i + n] == v and n < 63:
                n += 1
            if n > 1 or v >= 0xC0:
                out.append(0xC0 | n)
            out.append(v)
            i += n
    return bytes(out)


def _pcx(ancho, alto, indices, paleta=None):
    bpl = ancho + (ancho & 1)
    cab = bytearray(128)
    cab[0], cab[1], cab[2], cab[3] = 0x0A, 5, 1, 8
    struct.pack_into("<HHHH", cab, 4, 0, 0, ancho - 1, alto - 1)
    struct.pack_into("<HH", cab, 12, 72, 72)
    cab[65] = 1
    struct.pack_into("<H", cab, 66, bpl)
    filas = [indices[y * ancho:(y + 1) * ancho] for y in range(alto)]
    datos = bytes(cab) + _rle_pcx(filas, bpl)
    if paleta is not None:
        datos += b"\x0C" + bytes(paleta)
    return datos


def escribir_sff_v1(sprites, paleta):
    """sprites: lista de dicts {grupo, indice, ancho, alto, eje:(x,y), indices:bytes}.
    paleta: 768 bytes RGB, color 0 = transparente. Todos los cuadros comparten la paleta."""
    sprites = sorted(sprites, key=lambda s: (s["grupo"], s["indice"]))
    cuerpo = bytearray()
    pos = 512
    for i, s in enumerate(sprites):
        primero = i == 0
        pcx = _pcx(s["ancho"], s["alto"], s["indices"], paleta if primero else None)
        siguiente = pos + 32 + len(pcx)
        sub = struct.pack("<IIhhHHHB", siguiente, len(pcx), s["eje"][0], s["eje"][1],
                          s["grupo"], s["indice"], max(i - 1, 0), 0 if primero else 1)
        sub += b"\x00" * 13
        cuerpo += sub + pcx
        pos = siguiente
    cab = bytearray(512)
    cab[0:12] = b"ElecbyteSpr\x00"
    cab[12:16] = bytes([0, 1, 0, 1])
    struct.pack_into("<IIII", cab, 16, 0, len(sprites), 512, 0)
    return bytes(cab) + bytes(cuerpo)


def leer_sff_v1(datos):
    """Lector mínimo de SFF v1 (el que escribimos). Devuelve lista de dicts como arriba, con RGBA aparte."""
    if datos[:12] != b"ElecbyteSpr\x00":
        raise ValueError("no es un .sff")
    if datos[15] != 1:
        raise ValueError("este lector solo entiende SFF v1 (el de la Fábrica)")
    n, ofs = struct.unpack_from("<II", datos, 20)
    res, paleta = [], None
    for i in range(n):
        sig, tam, ex, ey, g, num, enlace, misma = struct.unpack_from("<IIhhHHHB", datos, ofs)
        ini = ofs + 32
        fin = sig if sig > ofs else ini + tam
        w = struct.unpack_from("<H", datos, ini + 8)[0] + 1 - struct.unpack_from("<H", datos, ini + 4)[0]
        h = struct.unpack_from("<H", datos, ini + 10)[0] + 1 - struct.unpack_from("<H", datos, ini + 6)[0]
        bpl = struct.unpack_from("<H", datos, ini + 66)[0]
        bloque = datos[ini:fin]
        if not misma:
            paleta = bloque[-768:]
            bloque = bloque[:-769]
        rle = bloque[128:]
        px, k = bytearray(), 0
        while len(px) < bpl * h:
            b = rle[k]; k += 1
            if b >= 0xC0:
                px += bytes([rle[k]]) * (b & 0x3F); k += 1
            else:
                px.append(b)
        idx = b"".join(px[y * bpl:y * bpl + w] for y in range(h))
        res.append({"grupo": g, "indice": num, "ancho": w, "alto": h, "eje": (ex, ey), "indices": idx})
        ofs = sig
    return res, paleta


# ---------------------------------------------------------------- SND
def leer_snd(datos):
    """{(grupo, numero): bytes_wav}"""
    n, ofs = struct.unpack_from("<II", datos, 16)
    res = {}
    for _ in range(n):
        sig, ln, g, num = struct.unpack_from("<IIII", datos, ofs)
        res[(g, num)] = datos[ofs + 16: ofs + 16 + ln]
        ofs = sig
    return res


def escribir_snd(sonidos):
    cuerpo, pos, items = bytearray(), 512, sorted(sonidos.items())
    cab = bytearray(512)
    cab[0:12] = b"ElecbyteSnd\x00"
    cab[12:16] = bytes([0, 1, 0, 1])
    struct.pack_into("<II", cab, 16, len(items), 512)
    for (g, n), wav in items:
        sig = pos + 16 + len(wav)
        cuerpo += struct.pack("<IIII", sig, len(wav), g, n) + wav
        pos = sig
    return bytes(cab) + bytes(cuerpo)
