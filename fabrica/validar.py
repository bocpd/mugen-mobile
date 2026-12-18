"""Validar: revisa un personaje antes de jugarlo.

Uso:
    python fabrica/validar.py mi_personaje              (tu carpeta de arte: revisa ranuras Y el personaje armado)
    python fabrica/validar.py muneco                    (solo el personaje armado en personajes/muneco)
    python fabrica/validar.py muneco --sin-motor        (salta la prueba en el motor real, que tarda unos 3 minutos)
    python fabrica/validar.py muneco --rival kfm        (contra quién pelea en la prueba; por defecto kfm)

Qué revisa:
  1. Que no falte ninguna ranura obligatoria (si le diste la carpeta de arte).
  2. Que ninguna animación del .air apunte a un dibujo que no existe en el .sff.
  3. Que el personaje CARGUE EN EL MOTOR REAL: arma el catálogo, abre el juego en Chrome sin ventana,
     elige al personaje contra el rival, y busca errores del motor que nombren al personaje.
     Deja capturas en web/test/boot/shots/ y el registro en web/test/boot/lastlog.txt.
Necesita: Node, Google Chrome y haber corrido antes 'bash juego.sh compilar' (para tener web/ikemen.wasm).
"""
import argparse, json, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import RAIZ, cargar_plantilla, leer_air, leer_sff_v1, sprites_usados

CHROME = os.environ.get("CHROME_BIN", "C:/Program Files/Google/Chrome/Application/chrome.exe")
IMG = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
VID = (".mp4", ".mov", ".webm", ".avi", ".mkv", ".m4v", ".gif")


def tiene_arte(carpeta):
    if not os.path.isdir(carpeta):
        return False
    return any(f.lower().endswith(IMG + VID) for f in os.listdir(carpeta))


def revisar_ranuras(carpeta):
    cfg = json.load(open(os.path.join(carpeta, "personaje.json"), encoding="utf-8"))
    pl = cargar_plantilla(cfg.get("plantilla", "equilibrado"))
    faltan = [r for r in pl["ranuras"] if r["obligatoria"] and not tiene_arte(os.path.join(carpeta, r["id"]))]
    opcionales = [r for r in pl["ranuras"] if not r["obligatoria"] and not tiene_arte(os.path.join(carpeta, r["id"]))]
    errores = [f"falta la ranura obligatoria '{r['id']}' ({r['nombre']}): crea la carpeta {r['id']}/ con sus cuadros" for r in faltan]
    avisos = [f"ranura opcional sin arte: {r['id']} (se rellenará con '{r.get('respaldo', 'reposo')}')" for r in opcionales]
    return cfg["id"], errores, avisos


def revisar_sprites(pid):
    cd = os.path.join(RAIZ, "personajes", pid, "chars", pid)
    errores = []
    for ext in ("def", "sff", "air", "cmd", "cns", "snd"):
        if not os.path.isfile(os.path.join(cd, f"{pid}.{ext}")):
            errores.append(f"falta {pid}.{ext} en {cd}")
    if errores:
        return errores
    sprites, _ = leer_sff_v1(open(os.path.join(cd, pid + ".sff"), "rb").read())
    existen = {(s["grupo"], s["indice"]) for s in sprites}
    air = leer_air(open(os.path.join(cd, pid + ".air"), "rb").read().decode("utf-8", "replace"))
    usados = sprites_usados(air)
    sin = sorted(usados - existen)
    if sin:
        errores.append(f"{len(sin)} sprites que el .air usa no existen en el .sff, por ejemplo: {sin[:8]}")
    vacios = [(s["grupo"], s["indice"]) for s in sprites if s["ancho"] < 1 or s["alto"] < 1]
    if vacios:
        errores.append(f"sprites vacíos: {vacios[:8]}")
    for need in ((9000, 0), (9000, 1), (0, 0)):
        if need not in existen:
            errores.append(f"falta el sprite {need} (retrato o reposo)")
    print(f"  {len(existen)} sprites en el .sff; el .air usa {len(usados)} distintos; todos presentes: {'sí' if not sin else 'NO'}")
    return errores


def probar_en_motor(pid, rival):
    wasm = os.path.join(RAIZ, "web", "ikemen.wasm")
    if not os.path.isfile(wasm):
        return ["no existe web/ikemen.wasm: corre primero 'bash juego.sh compilar' (tarda 1 minuto)"], None
    if not os.path.isfile(CHROME):
        return [f"no encuentro Chrome en {CHROME}. Dime dónde está con la variable CHROME_BIN."], None
    r = subprocess.run([sys.executable, os.path.join(RAIZ, "herramientas", "personajes.py"), "construir"], cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "")
    if "NO se incluyó" in r.stdout:
        return ["el catálogo no incluyó al personaje:\n" + r.stdout], None
    cat = json.load(open(os.path.join(RAIZ, "web", "catalogo.json"), encoding="utf-8"))["personajes"]
    ids = [p["id"] for p in cat]
    if pid not in ids or rival not in ids:
        return [f"'{pid}' o '{rival}' no están en el catálogo ({ids})"], None
    # Ruta por los menús: Enter (aviso) -> Abajo (Versus) -> z -> selección. El cursor de P1 empieza en la
    # casilla 1; el de P2 se mueve con j/l y confirma con f. El motor trae una casilla extra, así que
    # a la derecha hay que dar (posición en el catálogo + 1) pasos. (Verificado con 'muneco'; sin verificar con otros.)
    pasos_p2 = ids.index(pid) + 1
    pasos_p1 = ids.index(rival) + 1 if rival != ids[0] else 0
    teclas = [(30, "Enter"), (34, "ArrowDown"), (38, "z")]
    t = 44
    for _ in range(pasos_p1):
        teclas.append((t, "ArrowRight")); t += 2
    teclas.append((t, "z")); t += 2          # P1 confirma
    for _ in range(pasos_p2):
        teclas.append((t, "l")); t += 2      # cursor de P2
    teclas.append((t, "f")); t += 6          # P2 confirma
    # escenario: se confirma con z / Enter; el motor va lento, así que se insiste un par de veces
    teclas += [(t, "z"), (t + 6, "Enter"), (t + 12, "z")]
    t += 130                                 # carga de la pelea (lenta sin tarjeta gráfica)
    # ya en pelea: P2 (el personaje probado) ataca y camina; P1 camina hacia él
    for tecla in ("ArrowRight", "f", "f", "g", "l", "f", "h", "j", "r", "t"):
        teclas.append((t, tecla)); t += 5
    env = dict(os.environ, CHROME_BIN=CHROME, DURATION=os.environ.get("DURATION", "440"),
               KEYS=",".join(f"{a}:{k}:400" for a, k in teclas))
    print("  Abriendo el juego en Chrome sin ventana (unos 8 minutos; el motor va lento sin tarjeta gráfica)...")
    p = subprocess.run(["node", os.path.join(RAIZ, "web", "test", "boot", "run.mjs")], cwd=RAIZ, env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    log = open(os.path.join(RAIZ, "web", "test", "boot", "lastlog.txt"), encoding="utf-8", errors="replace").read() if os.path.isfile(os.path.join(RAIZ, "web", "test", "boot", "lastlog.txt")) else ""
    errores = []
    if p.returncode != 0:
        errores.append("el motor se cayó o no arrancó:\n" + (p.stdout + p.stderr)[-800:])
    malas = [ln for ln in log.splitlines() if re.search(pid, ln, re.I) and re.search(r"error|fail|warn|invalid|missing|can't|cannot|not found|no such|unrecognized", ln, re.I)]
    if re.search(r"Invalid palette", log):
        malas.append("Invalid palette texture (el motor no encontró la paleta: falta pal1 = <id>.act en el .def)")
    if malas:
        errores.append("el motor se quejó del personaje:\n    " + "\n    ".join(malas[:10]))
    return errores, os.path.join(RAIZ, "web", "test", "boot", "shots")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("objetivo", help="carpeta de arte (mi_personaje) o id de un personaje ya armado (muneco)")
    ap.add_argument("--sin-motor", action="store_true")
    ap.add_argument("--rival", default="kfm")
    a = ap.parse_args()
    errores, avisos = [], []
    if os.path.isfile(os.path.join(a.objetivo, "personaje.json")):
        print("1. Ranuras de tu carpeta de arte")
        pid, e, w = revisar_ranuras(a.objetivo)
        errores += e; avisos += w
    else:
        pid = os.path.basename(a.objetivo.rstrip("/\\"))
    print(f"2. Dibujos del personaje armado (personajes/{pid})")
    errores += revisar_sprites(pid)
    capturas = None
    if not errores and not a.sin_motor:
        print("3. Prueba en el motor real")
        e, capturas = probar_en_motor(pid, a.rival)
        errores += e
    elif a.sin_motor:
        print("3. Prueba en el motor real: SALTADA (--sin-motor)")
    for w in avisos:
        print("  AVISO: " + w)
    if errores:
        print("\nHAY PROBLEMAS:")
        for e in errores:
            print("  - " + e)
        return 1
    print("\nTODO BIEN." + (f" Mira las capturas en {capturas} (la última, shot-final.png, debería mostrar la pelea)." if capturas else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
