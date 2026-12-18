"""Empaquetar: de tu carpeta de personaje a un personaje jugable en personajes/<id>/.

Uso:
    python fabrica/empaquetar.py mi_personaje            (normaliza solo si hace falta)
    python fabrica/empaquetar.py mi_personaje --renormalizar
    python fabrica/empaquetar.py mi_personaje --salida OTRA_CARPETA

La carpeta mi_personaje/ lleva:
    personaje.json         {"id": "muneco", "nombre": "Muñeco", "plantilla": "equilibrado"}
    reposo/ caminar_adelante/ ...   una subcarpeta por ranura (imágenes o un video)
    ajustes.json           (opcional) lo exporta el visor: {"ranuras": {"reposo": {"dx": 2, "dy": 0}}}
    sonidos/               (opcional) 5_0.wav, 0_1.wav ... = grupo_numero.wav; reemplazan los de la plantilla
"""
import argparse, json, os, re, shutil, sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import (RAIZ, cargar_plantilla, escribir_sff_v1, escribir_snd, leer_air, leer_snd,
                   sprites_usados)
import normalizar as N


def error(txt):
    sys.exit("ERROR: " + txt)


def cargar_cuadros(carpeta_listo, ranura_id):
    d = os.path.join(carpeta_listo, ranura_id)
    if not os.path.isdir(d):
        return None
    fs = sorted(f for f in os.listdir(d) if f.lower().endswith(".png"))
    return [Image.open(os.path.join(d, f)).convert("RGBA") for f in fs] or None


def elegir_cuadro(frames, k, m):
    """Sprite número k (de m distintos en la acción) -> cuadro del usuario más cercano por posición."""
    n = len(frames)
    if m == 1:
        return n // 2
    return round(k * (n - 1) / (m - 1))


def recortar(img, ancla, dx, dy):
    a = np.array(img)
    opaco = a[..., 3] >= 128
    ys, xs = np.nonzero(opaco)
    if len(xs) == 0:
        return None
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    rgb = a[y0:y1, x0:x1, :3]
    return {"rgb": rgb, "opaco": opaco[y0:y1, x0:x1], "eje": (int(ancla[0] - x0 - dx), int(ancla[1] - y0 - dy))}


def retratos(reposo, pl):
    """Retrato chico (cabeza) y grande (cuerpo) hechos a partir del primer cuadro del reposo."""
    a = np.array(reposo)
    ys, xs = np.nonzero(a[..., 3] >= 128)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    cuerpo = reposo.crop((x0, y0, x1, y1))
    res = {}
    # grande: el 48 % de arriba (cabeza y pecho), en proporción 120x140, centrado en la cabeza
    gw, gh = pl["retratos"]["grande"][2:]
    alto = max(8, round(cuerpo.height * 0.48))
    ancho = round(alto * gw / gh)
    cab0 = np.array(cuerpo)[:max(4, alto // 3), :, 3] >= 128
    _, c0 = np.nonzero(cab0)
    cx0 = int(c0.mean()) if len(c0) else cuerpo.width // 2
    x_ini = cx0 - ancho // 2
    parte = Image.new("RGBA", (ancho, alto), (0, 0, 0, 0))
    parte.alpha_composite(cuerpo.crop((max(0, x_ini), 0, min(cuerpo.width, x_ini + ancho), alto)), (max(0, -x_ini), 0))
    res["grande"] = parte.convert("RGBa").resize((gw, gh), Image.LANCZOS).convert("RGBA")
    # chico: el 30 % de arriba, cuadrado, centrado en el centro de masa horizontal de esa parte
    cw, ch = pl["retratos"]["pequeno"][2:]
    lado = max(8, round(cuerpo.height * 0.30))
    cab = np.array(cuerpo)[:lado, :, 3] >= 128
    _, cxs = np.nonzero(cab)
    cx = int(cxs.mean()) if len(cxs) else cuerpo.width // 2
    ini = max(0, min(cuerpo.width - lado, cx - lado // 2))
    cabeza = cuerpo.crop((ini, 0, ini + lado, lado))
    res["pequeno"] = cabeza.convert("RGBa").resize((cw, ch), Image.LANCZOS).convert("RGBA")
    return res


def construir_paleta(imagenes):
    """imagenes: lista de (rgb, opaco). Devuelve paleta de 255 colores (matriz 255x3)."""
    px = np.concatenate([r[o] for r, o in imagenes]) if imagenes else np.zeros((1, 3), np.uint8)
    unicos, cuentas = np.unique(px, axis=0, return_counts=True)
    if len(unicos) <= 255:
        pal = np.zeros((255, 3), np.uint8); pal[:len(unicos)] = unicos
        return pal
    # mediana de corte sobre los colores únicos pesados por frecuencia
    cajas = [(unicos.astype(np.int32), cuentas.astype(np.int64))]
    while len(cajas) < 255:
        # parte la caja con más "volumen" (rango * población)
        mejor, mejor_pt = -1, -1
        for i, (c, w) in enumerate(cajas):
            if len(c) < 2:
                continue
            pt = (c.max(0) - c.min(0)).max() * w.sum() ** 0.5
            if pt > mejor_pt:
                mejor, mejor_pt = i, pt
        if mejor < 0:
            break
        c, w = cajas.pop(mejor)
        eje = int(np.argmax(c.max(0) - c.min(0)))
        orden = np.argsort(c[:, eje], kind="stable")
        c, w = c[orden], w[orden]
        acum = np.cumsum(w)
        corte = int(np.searchsorted(acum, acum[-1] / 2)) + 1
        corte = min(max(corte, 1), len(c) - 1)
        cajas += [(c[:corte], w[:corte]), (c[corte:], w[corte:])]
    pal = np.zeros((255, 3), np.uint8)
    for i, (c, w) in enumerate(cajas):
        pal[i] = np.round((c * w[:, None]).sum(0) / w.sum())
    return pal


def indexar(rgb, opaco, pal):
    """Cada píxel -> índice (1..255) del color más cercano de la paleta; transparente = 0."""
    h, w, _ = rgb.shape
    planos = rgb.reshape(-1, 3).astype(np.int32)
    clave = planos[:, 0] * 65536 + planos[:, 1] * 256 + planos[:, 2]
    u, inv = np.unique(clave, return_inverse=True)
    cols = np.stack([u >> 16, (u >> 8) & 255, u & 255], 1)
    d = ((cols[:, None, :] - pal[None, :, :].astype(np.int32)) ** 2).sum(2)
    cerca = d.argmin(1) + 1
    idx = cerca[inv].reshape(h, w).astype(np.uint8)
    idx[~opaco] = 0
    return idx


def reescribir_air(texto, plantilla, tiene_derrota, n_derrota):
    lineas, salida, cur = texto.split("\n"), [], None
    anular = set(plantilla.get("anular_acciones_sin_dibujo", []))
    omitiendo = False
    for ln in lineas:
        m = re.match(r"\s*\[Begin Action\s+(-?\d+)\]", ln, re.I)
        if m:
            cur = int(m.group(1))
            omitiendo = False
            salida.append(ln)
            if tiene_derrota and cur == 170:
                for i in range(n_derrota):
                    salida.append(f"170,{i}, 0,0, {-1 if i == n_derrota - 1 else 6}")
                omitiendo = True
            continue
        if omitiendo:
            if ln.strip() == "" or ln.strip().startswith(";"):
                omitiendo = False; salida.append(ln)
            continue
        if cur in anular:
            m2 = re.match(r"(\s*)(-?\d+)\s*,\s*(-?\d+)\s*,(.*)$", ln)
            if m2 and not ln.strip().lower().startswith("clsn"):
                ln = f"{m2.group(1)}-1,0,{m2.group(4)}"
        salida.append(ln)
    return "\n".join(salida)


def escribir_def(pid, nombre, autor):
    return f"""; Generado por la Fábrica de personajes de MUGEN MOBILE
[Info]
name = "{nombre}"
displayname = "{nombre}"
versiondate = 01,01,2026
mugenversion = 1.0
author = "{autor}"
pal.defaults = 1
localcoord = 320,240

[Files]
cmd     = {pid}.cmd
cns     = {pid}.cns
st      = {pid}.cns
stcommon = common1.cns
sprite  = {pid}.sff
anim    = {pid}.air
sound   = {pid}.snd
movelist = movelist.dat
pal1    = {pid}.act

[Palette Keymap]
x = 1
y = 1
z = 1
a = 1
b = 1
c = 1
x2 = 1
y2 = 1
z2 = 1
a2 = 1
b2 = 1
c2 = 1
"""


def empaquetar(carpeta, salida_base=None, renormalizar=False):
    carpeta = os.path.abspath(carpeta)
    cfg_ruta = os.path.join(carpeta, "personaje.json")
    if not os.path.isfile(cfg_ruta):
        error(f"Falta {cfg_ruta}. Crea ese archivo con: {{\"id\": \"mi_personaje\", \"nombre\": \"Mi Personaje\"}}")
    cfg = json.load(open(cfg_ruta, encoding="utf-8"))
    pid = cfg.get("id", "")
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,30}", pid):
        error("El 'id' en personaje.json debe ir en minúsculas, sin espacios ni acentos (letras, números y _), por ejemplo 'muneco'.")
    pl = cargar_plantilla(cfg.get("plantilla", "equilibrado"))
    listo = os.path.join(carpeta, "_listo")
    if renormalizar or not os.path.isdir(listo):
        print("== Normalizando el arte ==")
        N.normalizar_personaje(carpeta, pl["id"])
    avisos = []
    # ---- cuadros por ranura (con respaldo)
    propios = {r["id"]: cargar_cuadros(listo, r["id"]) for r in pl["ranuras"]}
    faltan = [r for r in pl["ranuras"] if r["obligatoria"] and not propios[r["id"]]]
    if faltan:
        error("Faltan ranuras OBLIGATORIAS (carpetas con cuadros dentro de " + carpeta + "):\n  - "
              + "\n  - ".join(f"{r['id']}  ({r['nombre']})" for r in faltan))

    def resolver(rid, vistos=()):
        r = next(x for x in pl["ranuras"] if x["id"] == rid)
        if propios[rid]:
            return propios[rid], rid
        sig = r.get("respaldo", "reposo")
        if rid in vistos:
            sig = "reposo"
        return resolver(sig, vistos + (rid,))

    cuadros = {}
    for r in pl["ranuras"]:
        c, origen = resolver(r["id"])
        cuadros[r["id"]] = c
        if origen != r["id"]:
            avisos.append(f"falta '{r['nombre']}' ({r['id']}): se usan los cuadros de '{origen}'")
        elif len(c) < r["cuadros"]:
            avisos.append(f"'{r['id']}' trae {len(c)} cuadros y se piden {r['cuadros']}: se repetirán algunos")
    ajustes = {}
    ruta_aj = os.path.join(carpeta, "ajustes.json")
    if os.path.isfile(ruta_aj):
        ajustes = json.load(open(ruta_aj, encoding="utf-8")).get("ranuras", {})
    # ---- air
    texto_air = open(os.path.join(pl["_ruta"], pl["archivos"]["air"]), "rb").read().decode("utf-8")
    acciones = leer_air(texto_air)
    tiene_derrota = bool(propios.get("derrota"))
    n_derrota = len(cuadros["derrota"]) if tiene_derrota else 0
    # ---- sprites: (grupo, indice) -> (ranura, cuadro)
    asign = {}
    usados = sprites_usados(acciones)
    for r in pl["ranuras"]:
        if r["id"] == "derrota":
            if tiene_derrota:
                for k in range(n_derrota):
                    asign[(170, k)] = ("derrota", k)
            continue
        for g in r["grupos"]:
            idxs = sorted(n for gg, n in usados if gg == g)
            for k, n in enumerate(idxs):
                asign[(g, n)] = (r["id"], elegir_cuadro(cuadros[r["id"]], k, len(idxs)))
    if tiene_derrota:
        usados = {u for u in usados if u[0] != 170}
        # la acción 170 se reescribe: los sprites viejos que solo ella usaba ya no hacen falta
    texto_air2 = reescribir_air(texto_air, pl, tiene_derrota, n_derrota)
    usados = sprites_usados(leer_air(texto_air2))
    sin = sorted(usados - set(asign))
    if sin:
        error("Hay sprites del .air sin cuadro asignado (error de la plantilla): " + str(sin[:10]))
    # ---- recortes
    cache, recortes = {}, {}
    for clave in sorted(usados):
        rid, k = asign[clave]
        aj = ajustes.get(rid, {})
        ck = (rid, k)
        if ck not in cache:
            cache[ck] = recortar(cuadros[rid][k], pl["ancla"], aj.get("dx", 0), aj.get("dy", 0))
        if cache[ck] is None:
            error(f"El cuadro {k + 1} de '{rid}' está vacío (todo transparente).")
        recortes[clave] = cache[ck]
    ret = retratos(cuadros["reposo"][0], pl)
    for nom, (g, n, w, h) in ((k, v) for k, v in pl["retratos"].items()):
        a = np.array(ret[nom])
        o = a[..., 3] >= 128
        if not o.any():
            error("El retrato salió vacío.")
        recortes[(g, n)] = {"rgb": a[..., :3], "opaco": o, "eje": (0, 0)}
        usados.add((g, n))
    # ---- paleta y SFF
    pal = construir_paleta([(r["rgb"], r["opaco"]) for r in {id(v): v for v in recortes.values()}.values()])
    paleta = bytes(3) + pal.tobytes()
    sprites, idxcache = [], {}
    for (g, n), r in sorted(recortes.items()):
        if id(r) not in idxcache:
            idxcache[id(r)] = indexar(r["rgb"], r["opaco"], pal)
        idx = idxcache[id(r)]
        sprites.append({"grupo": g, "indice": n, "ancho": idx.shape[1], "alto": idx.shape[0],
                        "eje": r["eje"], "indices": idx.tobytes()})
    sff = escribir_sff_v1(sprites, paleta)
    # ---- sonido
    snd_base = open(os.path.join(pl["_ruta"], pl["archivos"]["snd"]), "rb").read()
    sonidos = leer_snd(snd_base)
    dsn = os.path.join(carpeta, "sonidos")
    if os.path.isdir(dsn):
        for f in sorted(os.listdir(dsn)):
            m = re.fullmatch(r"(\d+)_(\d+)\.wav", f.lower())
            if not m:
                avisos.append(f"sonidos/{f}: el nombre debe ser GRUPO_NUMERO.wav (por ejemplo 5_0.wav); se ignora"); continue
            wav = open(os.path.join(dsn, f), "rb").read()
            if wav[:4] != b"RIFF":
                avisos.append(f"sonidos/{f} no parece un .wav; se ignora"); continue
            sonidos[(int(m.group(1)), int(m.group(2)))] = wav
    snd = escribir_snd(sonidos)
    # ---- escribir
    base = salida_base or os.path.join(RAIZ, "personajes")
    dest = os.path.join(base, pid)
    marca = os.path.join(dest, "fabrica.json")
    if os.path.exists(dest):
        if not os.path.isfile(marca):
            error(f"Ya existe {dest} y NO lo hizo la Fábrica; no lo toco. Cambia el 'id' en personaje.json.")
        shutil.rmtree(dest)
    cd = os.path.join(dest, "chars", pid)
    os.makedirs(cd)
    nombre = cfg.get("nombre", pid)
    open(os.path.join(cd, pid + ".def"), "w", encoding="utf-8").write(escribir_def(pid, nombre, cfg.get("autor", "Fábrica de personajes")))
    open(os.path.join(cd, pid + ".sff"), "wb").write(sff)
    open(os.path.join(cd, pid + ".air"), "wb").write(texto_air2.encode("utf-8"))
    for ext, clave in (("cmd", "cmd"), ("cns", "cns")):
        shutil.copy(os.path.join(pl["_ruta"], pl["archivos"][clave]), os.path.join(cd, f"{pid}.{ext}"))
    shutil.copy(os.path.join(pl["_ruta"], pl["archivos"]["movelist"]), os.path.join(cd, "movelist.dat"))
    open(os.path.join(cd, pid + ".snd"), "wb").write(snd)
    # Con SFF v1 el motor toma la paleta de un .act (los colores van en orden inverso: el último primero)
    open(os.path.join(cd, pid + ".act"), "wb").write(b"".join(paleta[i * 3:i * 3 + 3] for i in range(255, -1, -1)))
    json.dump({"id": pid, "nombre": nombre, "version": cfg.get("version", 1), "desbloqueable": False, "condicion": None,
               "escenario": None, "orden": cfg.get("orden", 200)}, open(os.path.join(dest, "meta.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    json.dump({"plantilla": pl["id"], "origen": "fabrica", "nota": pl["licencia"]}, open(marca, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\nPersonaje creado en {dest}")
    print(f"  {len(sprites)} sprites, SFF {len(sff) / 1024:.0f} KB, paleta compartida de 255 colores")
    for a in avisos:
        print("  AVISO: " + a)
    print("  Licencia: " + pl["licencia"])
    return dest


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("carpeta")
    ap.add_argument("--salida", help="carpeta donde crear <id>/ (por defecto personajes/)")
    ap.add_argument("--renormalizar", action="store_true")
    a = ap.parse_args()
    empaquetar(a.carpeta, a.salida, a.renormalizar)
