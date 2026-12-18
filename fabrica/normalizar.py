"""Normalizar: convierte el arte en bruto (fotos o video) en cuadros listos para empaquetar.

Uso (lo normal, todo el personaje de una vez):
    python fabrica/normalizar.py mi_personaje

Uso suelto (una sola ranura):
    python fabrica/normalizar.py CARPETA_O_VIDEO --ranura reposo --salida SALIDA --calibracion mi_personaje/calibracion.json

Qué hace con cada ranura:
  1. Saca los cuadros (de una carpeta de imágenes, de un GIF o de un video con ffmpeg).
  2. Quita el fondo plano: mira el color de las 4 esquinas y borra lo que se le parece
     y toca el borde de la imagen (sin IA; no borra colores iguales que estén DENTRO del personaje).
  3. Recorta, y escala TODO con la misma escala: se calcula con el reposo (su altura se lleva a la altura de
     referencia de la plantilla) y se guarda en calibracion.json para las demás ranuras.
  4. Pone los pies en el punto de anclaje fijo del lienzo (centro, abajo) y deja un PNG con transparencia.
"""
import argparse, glob, json, os, shutil, subprocess, sys, tempfile

import numpy as np
from PIL import Image, ImageSequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import cargar_plantilla

IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
VID_EXT = (".mp4", ".mov", ".webm", ".avi", ".mkv", ".m4v")
LADO_TRABAJO = 640      # lado mayor al que se baja cada cuadro mientras se quita el fondo
TOLERANCIA = 40.0       # distancia de color (0-441) para considerar "es fondo" si toca el borde
TOLERANCIA_ESTRICTA = 22.0  # lo que sea casi exactamente del color del fondo se borra aunque quede encerrado (entre las piernas, etc.)


class Aviso(list):
    def __call__(self, texto):
        self.append(texto)
        print("  AVISO: " + texto)


def hay_ffmpeg():
    return shutil.which("ffmpeg") is not None


# ------------------------------------------------------------ cuadros
def sacar_cuadros(entrada, n_pedidos, tmp, aviso):
    """Devuelve lista de imágenes PIL (RGBA), ya reducida a lo más n_pedidos*? cuadros repartidos parejo."""
    archivos = []
    video = None
    if os.path.isdir(entrada):
        todos = sorted(glob.glob(os.path.join(entrada, "*")))
        archivos = [f for f in todos if f.lower().endswith(IMG_EXT)]
        videos = [f for f in todos if f.lower().endswith(VID_EXT + (".gif",))]
        if not archivos and videos:
            video = videos[0]
    elif entrada.lower().endswith(IMG_EXT):
        archivos = [entrada]
    else:
        video = entrada
    imgs = []
    if archivos:
        elegidos = repartir(archivos, n_pedidos)
        for f in elegidos:
            imgs.append(Image.open(f).convert("RGBA"))
        return imgs
    if video is None:
        return []
    if video.lower().endswith(".gif"):
        im = Image.open(video)
        marcos = [f.copy().convert("RGBA") for f in ImageSequence.Iterator(im)]
        return repartir(marcos, n_pedidos)
    if not hay_ffmpeg():
        raise SystemExit("Esta ranura trae un VIDEO, pero no encuentro 'ffmpeg' en tu computadora.\n"
                         "  Opciones: instala ffmpeg, o saca los cuadros del video tú mismo y ponlos como imágenes (.png) en la carpeta.")
    d = tempfile.mkdtemp(dir=tmp)
    subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vf", "fps=24", "-vsync", "0", os.path.join(d, "%05d.png")], check=True)
    cuadros = sorted(glob.glob(os.path.join(d, "*.png")))
    if not cuadros:
        raise SystemExit("ffmpeg no pudo sacar cuadros de " + video)
    return [Image.open(f).convert("RGBA") for f in repartir(cuadros, n_pedidos)]


def repartir(lista, n):
    """Elige n elementos repartidos parejo (incluye el primero y el último). Si hay menos, los deja todos."""
    if n >= len(lista) or n <= 0:
        return list(lista)
    if n == 1:
        return [lista[len(lista) // 2]]
    return [lista[round(i * (len(lista) - 1) / (n - 1))] for i in range(n)]


# ------------------------------------------------------------ fondo
def color_fondo(rgb, aviso):
    h, w, _ = rgb.shape
    p = max(2, min(h, w) // 100)
    esquinas = [rgb[:p, :p], rgb[:p, -p:], rgb[-p:, :p], rgb[-p:, -p:]]
    med = [np.median(e.reshape(-1, 3), axis=0) for e in esquinas]
    mejor, grupo = None, []
    for m in med:
        g = [x for x in med if np.linalg.norm(x - m) < TOLERANCIA]
        if len(g) > len(grupo):
            mejor, grupo = m, g
    if len(grupo) < 3:
        aviso("las esquinas de un cuadro no tienen el mismo color; el fondo debe ser de UN solo color liso")
    return np.mean(grupo, axis=0)


def conectado_al_borde(candidato):
    """Píxeles de 'candidato' (bool) conectados (4 vecinos) con el borde de la imagen."""
    alc = np.zeros_like(candidato)
    alc[0, :] = candidato[0, :]; alc[-1, :] = candidato[-1, :]
    alc[:, 0] |= candidato[:, 0]; alc[:, -1] |= candidato[:, -1]
    while True:
        nuevo = alc.copy()
        nuevo[1:, :] |= alc[:-1, :]; nuevo[:-1, :] |= alc[1:, :]
        nuevo[:, 1:] |= alc[:, :-1]; nuevo[:, :-1] |= alc[:, 1:]
        nuevo &= candidato
        if (nuevo == alc).all():
            return alc
        alc = nuevo


def quitar_fondo(img, aviso):
    """img RGBA a tamaño de trabajo -> RGBA con el fondo transparente."""
    a = np.array(img)
    if (a[..., 3] < 250).any() and (a[..., 3] > 5).any():
        return img          # ya trae transparencia de verdad: se respeta
    rgb = a[..., :3].astype(np.float32)
    bg = color_fondo(rgb, aviso)
    dist = np.linalg.norm(rgb - bg, axis=2)
    fondo = conectado_al_borde(dist < TOLERANCIA) | (dist < TOLERANCIA_ESTRICTA)
    # halo: 2 píxeles más hacia adentro, solo si el color es "medio parecido" al fondo
    suave = dist < TOLERANCIA * 2.2
    for _ in range(2):
        v = fondo.copy()
        v[1:, :] |= fondo[:-1, :]; v[:-1, :] |= fondo[1:, :]
        v[:, 1:] |= fondo[:, :-1]; v[:, :-1] |= fondo[:, 1:]
        fondo = v & (suave | fondo)
    if fondo.mean() < 0.05:
        aviso("casi no se pudo quitar el fondo (¿el fondo es liso y de un solo color?)")
    a[..., 3] = np.where(fondo, 0, 255)
    return Image.fromarray(a, "RGBA")


def caja(alfa):
    """Caja (x0,y0,x1,y1) de lo opaco, ignorando motitas sueltas (filas/columnas con menos de 2 píxeles)."""
    m = alfa > 128
    filas = np.where(m.sum(axis=1) >= 2)[0]
    cols = np.where(m.sum(axis=0) >= 2)[0]
    if len(filas) == 0 or len(cols) == 0:
        return None
    return cols[0], filas[0], cols[-1] + 1, filas[-1] + 1


# ------------------------------------------------------------ una ranura
def normalizar_ranura(entrada, ranura, plantilla, calibracion, salida, aviso, tmp):
    lienzo = tuple(plantilla["lienzo"]); ancla = tuple(plantilla["ancla"])
    alto_ref = plantilla["altura_referencia"]
    n = ranura["cuadros"]
    crudos = sacar_cuadros(entrada, n, tmp, aviso)
    if not crudos:
        raise SystemExit(f"No encontré imágenes ni video en {entrada}")
    if len(crudos) < n:
        aviso(f"'{ranura['nombre']}': pediste {n} cuadros y hay {len(crudos)}; se usarán los que hay y se repetirán")
    trabajo = []
    for im in crudos:
        f = min(1.0, LADO_TRABAJO / max(im.size))
        w = im.resize((max(1, round(im.width * f)), max(1, round(im.height * f))), Image.LANCZOS) if f < 1 else im
        trabajo.append((quitar_fondo(w, aviso), f, im.height))
    # escala
    if ranura["id"] == "reposo" and "escala" not in calibracion:
        alturas = []
        for im, f, h0 in trabajo:
            b = caja(np.array(im)[..., 3])
            if b:
                alturas.append((b[3] - b[1]) / f)
        if not alturas:
            raise SystemExit("No pude encontrar al personaje en el reposo (¿se borró todo como si fuera fondo?)")
        alt = float(np.median(alturas))
        calibracion["escala"] = alto_ref / alt
        calibracion["alto_cuadro_ref"] = trabajo[0][2]
        print(f"  Calibración: el personaje mide {alt:.0f} px en tu arte -> se llevará a {alto_ref} px (escala {calibracion['escala']:.4f})")
    if "escala" not in calibracion:
        raise SystemExit("Falta la calibración: primero hay que normalizar el 'reposo' (de ahí sale la escala de todo el personaje).")
    os.makedirs(salida, exist_ok=True)
    for viejo in glob.glob(os.path.join(salida, "*.png")):
        os.remove(viejo)
    for i, (im, f, h0) in enumerate(trabajo):
        s = calibracion["escala"] * calibracion["alto_cuadro_ref"] / h0   # relativo al cuadro original
        k = s / f                                                         # relativo al cuadro de trabajo
        b = caja(np.array(im)[..., 3])
        if b is None:
            aviso(f"el cuadro {i + 1} de '{ranura['nombre']}' quedó vacío; se omite")
            continue
        rec = im.crop(b)
        nw, nh = max(1, round(rec.width * k)), max(1, round(rec.height * k))
        rec = rec.convert("RGBa").resize((nw, nh), Image.LANCZOS).convert("RGBA")
        al = np.array(rec)[..., 3]
        ys, xs = np.nonzero(al > 128)
        cx = float(xs.mean()) if len(xs) else nw / 2
        out = Image.new("RGBA", lienzo, (0, 0, 0, 0))
        px, py = round(ancla[0] - cx), ancla[1] - nh
        if px < 0 or py < 0 or px + nw > lienzo[0] or py + nh > lienzo[1] or (ancla[1] > lienzo[1]):
            aviso(f"un cuadro de '{ranura['nombre']}' se sale del lienzo ({lienzo[0]}x{lienzo[1]}); se recortó. "
                  "Revisa que el personaje no esté pegado al borde en tu arte o que la escala sea la misma.")
        out.alpha_composite(rec, (max(px, 0), max(py, 0)), (max(-px, 0), max(-py, 0)))
        out.save(os.path.join(salida, f"{i + 1:02d}.png"))
    return len(glob.glob(os.path.join(salida, "*.png")))


def normalizar_personaje(carpeta, plantilla_nombre=None):
    carpeta = os.path.abspath(carpeta)
    cfg_ruta = os.path.join(carpeta, "personaje.json")
    cfg = json.load(open(cfg_ruta, encoding="utf-8")) if os.path.isfile(cfg_ruta) else {}
    plantilla = cargar_plantilla(plantilla_nombre or cfg.get("plantilla", "equilibrado"))
    listo = os.path.join(carpeta, "_listo")
    calib_ruta = os.path.join(carpeta, "calibracion.json")
    calibracion = {}
    if os.path.isfile(calib_ruta) and "--recalibrar" not in sys.argv:
        calibracion = json.load(open(calib_ruta))
    aviso = Aviso()
    tmp = tempfile.mkdtemp()
    hechas, faltan = [], []
    try:
        orden = sorted(plantilla["ranuras"], key=lambda r: r["id"] != "reposo")  # el reposo primero
        for r in orden:
            fuente = os.path.join(carpeta, r["id"])
            if not os.path.exists(fuente):
                (faltan if r["obligatoria"] else []).append(r)
                continue
            print(f"Ranura '{r['id']}' ...")
            n = normalizar_ranura(fuente, r, plantilla, calibracion, os.path.join(listo, r["id"]), aviso, tmp)
            hechas.append((r["id"], n))
            if r["id"] == "reposo":
                json.dump(calibracion, open(calib_ruta, "w"), indent=1)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    json.dump(calibracion, open(calib_ruta, "w"), indent=1)
    print(f"\nListo: {len(hechas)} ranuras normalizadas en {listo}")
    if faltan:
        print("Faltan ranuras OBLIGATORIAS: " + ", ".join(r["id"] for r in faltan))
    return not faltan


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("entrada", help="carpeta del personaje (con una subcarpeta por ranura) o, con --ranura, una carpeta/video suelto")
    ap.add_argument("--ranura")
    ap.add_argument("--salida")
    ap.add_argument("--calibracion")
    ap.add_argument("--plantilla", default=None)
    ap.add_argument("--recalibrar", action="store_true", help="vuelve a calcular la escala desde el reposo")
    a = ap.parse_args()
    if not a.ranura:
        sys.exit(0 if normalizar_personaje(a.entrada, a.plantilla) else 1)
    pl = cargar_plantilla(a.plantilla or "equilibrado")
    r = next((x for x in pl["ranuras"] if x["id"] == a.ranura), None)
    if not r:
        sys.exit("Ranura desconocida. Las válidas: " + ", ".join(x["id"] for x in pl["ranuras"]))
    cal_ruta = a.calibracion or "calibracion.json"
    cal = {} if (a.recalibrar or not os.path.isfile(cal_ruta)) else json.load(open(cal_ruta))
    tmp = tempfile.mkdtemp()
    try:
        n = normalizar_ranura(a.entrada, r, pl, cal, a.salida or a.ranura + "_listo", Aviso(), tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    json.dump(cal, open(cal_ruta, "w"), indent=1)
    print(f"{n} cuadros guardados.")


if __name__ == "__main__":
    main()
