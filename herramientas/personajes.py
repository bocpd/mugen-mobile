"""Paquetes de personaje y catálogo de MUGEN MOBILE.

  python herramientas/personajes.py agregar RUTA [--privado]
      Importa un personaje Mugen (una carpeta o un .zip) a personajes/<id>/
      y le crea su meta.json. Con --privado va a personajes-privados/, que
      NUNCA se sube a GitHub (material de terceros, solo pruebas en casa).

  python herramientas/personajes.py construir [--con-privados]
      Genera web/personajes/<id>.zip y web/catalogo.json, y reporta el peso
      de cada personaje contra el presupuesto de memoria.

Cada paquete es una carpeta:
  personajes/<id>/meta.json
  personajes/<id>/chars/<id>/<id>.def ...   (archivos Mugen del personaje)
  personajes/<id>/stages/...                (opcional: su escenario)
"""
import hashlib, io, json, os, re, shutil, sys, tempfile, zipfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUBLICOS = os.path.join(RAIZ, "personajes")
PRIVADOS = os.path.join(RAIZ, "personajes-privados")
SALIDA = os.path.join(RAIZ, "web", "personajes")
CATALOGO = os.path.join(RAIZ, "web", "catalogo.json")

# Presupuesto. Los navegadores de teléfono (sobre todo iPhone) cierran la
# pestaña si usa demasiada memoria. Todo el catálogo se carga al arrancar.
# Son límites iniciales prudentes, sin medir aún en teléfonos reales.
MAX_ZIP_PERSONAJE = 12 * 1024 * 1024       # descarga de un personaje
MAX_MEMORIA_PERSONAJE = 30 * 1024 * 1024   # descomprimido en memoria
MAX_DESCARGA_TOTAL = 60 * 1024 * 1024      # todos los personajes juntos
MAX_MEMORIA_TOTAL = 150 * 1024 * 1024

MB = lambda n: f"{n / 1048576:6.1f} MB"


def leer_def(ruta):
    """Devuelve (nombre, archivos referenciados) de un .def de personaje."""
    texto = open(ruta, "rb").read().decode("latin1")
    nombre, refs, seccion = None, [], ""
    for linea in texto.splitlines():
        linea = linea.split(";")[0].strip()
        if not linea:
            continue
        m = re.match(r"\[(.+?)\]", linea)
        if m:
            seccion = m.group(1).strip().lower(); continue
        if "=" not in linea:
            continue
        clave, valor = [x.strip() for x in linea.split("=", 1)]
        valor = valor.strip('"').strip()
        clave = clave.lower()
        if seccion == "info" and clave in ("displayname", "name") and (nombre is None or clave == "displayname"):
            nombre = valor
        if seccion == "files" and valor and re.match(r"(cmd|cns|st\d*|stcommon|sprite|anim|sound|pal\d+|ai|movelist)$", clave):
            refs.append((clave, valor))
    return nombre, refs


def buscar_def(carpeta):
    """Encuentra el .def principal: el que se llama como su carpeta, o el único con [Files]."""
    candidatos = []
    for raiz, _, archivos in os.walk(carpeta):
        for a in archivos:
            if a.lower().endswith(".def"):
                r = os.path.join(raiz, a)
                try:
                    _, refs = leer_def(r)
                except OSError:
                    continue
                if any(k in ("cmd", "cns", "sprite", "anim") for k, _ in refs):
                    candidatos.append(r)
    if not candidatos:
        sys.exit("No encontré ningún .def de personaje (con sección [Files]) en " + carpeta)
    for r in candidatos:
        if os.path.splitext(os.path.basename(r))[0].lower() == os.path.basename(os.path.dirname(r)).lower():
            return r
    candidatos.sort(key=lambda r: (r.count(os.sep), len(r)))
    return candidatos[0]


def agregar(ruta, privado):
    ruta = os.path.abspath(ruta)
    if not os.path.exists(ruta):
        sys.exit("No existe: " + ruta)
    tmp = None
    if os.path.isfile(ruta):
        if not zipfile.is_zipfile(ruta):
            sys.exit("Solo acepto una carpeta o un archivo .zip (si es .rar o .7z, descomprímelo primero).")
        tmp = tempfile.mkdtemp(prefix="mm-pj-")
        with zipfile.ZipFile(ruta) as z:
            for info in z.infolist():  # sin rutas que se salgan de la carpeta
                destino = os.path.realpath(os.path.join(tmp, info.filename))
                if not destino.startswith(os.path.realpath(tmp) + os.sep):
                    sys.exit("El zip trae rutas sospechosas: " + info.filename)
            z.extractall(tmp)
        carpeta = tmp
    else:
        carpeta = ruta
    def_principal = buscar_def(carpeta)
    origen = os.path.dirname(def_principal)
    pid = re.sub(r"[^a-z0-9_]+", "_", os.path.splitext(os.path.basename(def_principal))[0].lower()).strip("_")
    nombre, _ = leer_def(def_principal)
    base = PRIVADOS if privado else PUBLICOS
    destino = os.path.join(base, pid)
    if os.path.exists(os.path.join(PUBLICOS, pid)) or os.path.exists(os.path.join(PRIVADOS, pid)):
        sys.exit(f"Ya existe un personaje con id '{pid}'. Borra su carpeta primero si quieres reemplazarlo.")
    shutil.copytree(origen, os.path.join(destino, "chars", pid))
    viejo = os.path.join(destino, "chars", pid, os.path.basename(def_principal))
    nuevo = os.path.join(destino, "chars", pid, pid + ".def")
    if os.path.normcase(viejo) != os.path.normcase(nuevo):
        os.rename(viejo, nuevo)
    meta = {"id": pid, "nombre": nombre or pid, "version": 1, "desbloqueable": False, "condicion": None,
            "escenario": None, "orden": 100}
    json.dump(meta, open(os.path.join(destino, "meta.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    if tmp:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"Importado '{meta['nombre']}' como {os.path.relpath(destino, RAIZ)}" + ("  (PRIVADO: no se sube a GitHub)" if privado else ""))
    return pid


def validar(carpeta, meta):
    """Errores que impedirían cargar el personaje. Lista vacía = bien."""
    pid, errores = meta["id"], []
    cdir = os.path.join(carpeta, "chars", pid)
    d = os.path.join(cdir, pid + ".def")
    if not os.path.isfile(d):
        return [f"falta chars/{pid}/{pid}.def"]
    existentes = {}
    for raiz, _, archivos in os.walk(cdir):
        for a in archivos:
            existentes[os.path.relpath(os.path.join(raiz, a), cdir).replace(os.sep, "/").lower()] = True
    _, refs = leer_def(d)
    tiene = {k for k, _ in refs}
    for obligatorio in ("cmd", "sprite", "anim"):
        if obligatorio not in tiene:
            errores.append(f"el .def no declara '{obligatorio}' en [Files]")
    for clave, valor in refs:
        v = valor.replace("\\", "/").lower()
        if clave.startswith("pal") or clave in ("stcommon", "ai", "movelist", "sound"):
            continue  # opcionales, o los pone el motor (common1.cns)
        if v not in existentes and not os.path.isfile(os.path.join(RAIZ, "engine", "data", os.path.basename(v))):
            errores.append(f"el .def pide '{valor}' ({clave}) y no está en la carpeta")
    if meta.get("escenario") and not os.path.isfile(os.path.join(carpeta, *meta["escenario"].split("/"))) \
            and not os.path.isfile(os.path.join(RAIZ, "content", *meta["escenario"].split("/"))):
        errores.append(f"meta.json pide el escenario '{meta['escenario']}' y no existe")
    return errores


def empaquetar(carpeta, meta):
    """Zip determinista (mismas entradas -> mismos bytes -> misma huella)."""
    buf = io.BytesIO()
    crudo = 0
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for sub in ("chars", "stages", "sound"):
            base = os.path.join(carpeta, sub)
            for raiz, dirs, archivos in os.walk(base):
                dirs.sort()
                for a in sorted(archivos):
                    ruta = os.path.join(raiz, a)
                    rel = os.path.relpath(ruta, carpeta).replace(os.sep, "/")
                    datos = open(ruta, "rb").read()
                    crudo += len(datos)
                    info = zipfile.ZipInfo(rel, date_time=(2026, 1, 1, 0, 0, 0))
                    info.compress_type = zipfile.ZIP_DEFLATED
                    info.external_attr = 0o644 << 16
                    z.writestr(info, datos)
        z.writestr(zipfile.ZipInfo(f"chars/{meta['id']}/meta.json", date_time=(2026, 1, 1, 0, 0, 0)),
                   json.dumps(meta, ensure_ascii=False))
    return buf.getvalue(), crudo


def construir(con_privados):
    fuentes = []
    for base, privado in ((PUBLICOS, False), (PRIVADOS, True)):
        if privado and not con_privados:
            continue
        if os.path.isdir(base):
            for d in sorted(os.listdir(base)):
                if os.path.isfile(os.path.join(base, d, "meta.json")):
                    fuentes.append((os.path.join(base, d), privado))
    shutil.rmtree(SALIDA, ignore_errors=True)
    os.makedirs(SALIDA, exist_ok=True)
    entradas, avisos, fallos = [], [], []
    for carpeta, privado in fuentes:
        meta = json.load(open(os.path.join(carpeta, "meta.json"), encoding="utf-8"))
        meta.setdefault("id", os.path.basename(carpeta))
        if not re.fullmatch(r"[a-z0-9_]+", str(meta["id"])):
            fallos.append((str(meta["id"]), ["id inválido: solo minúsculas, números y guion bajo"])); continue
        if meta.get("escenario") and not re.fullmatch(r"stages/[\w.\-/]+\.def", meta["escenario"]):
            fallos.append((meta["id"], ["escenario inválido: debe ser como stages/nombre.def"])); continue
        errores = validar(carpeta, meta)
        if errores:
            fallos.append((meta["id"], errores)); continue
        datos, crudo = empaquetar(carpeta, meta)
        archivo = meta["id"] + ".zip"
        open(os.path.join(SALIDA, archivo), "wb").write(datos)
        e = {"id": meta["id"], "nombre": meta.get("nombre", meta["id"]), "archivo": archivo,
             "def": meta["id"] + ".def", "escenario": meta.get("escenario"),
             "version": meta.get("version", 1), "tamano": len(datos), "memoria": crudo,
             "sha": hashlib.sha256(datos).hexdigest()[:16],
             "desbloqueable": bool(meta.get("desbloqueable")), "condicion": meta.get("condicion"),
             "orden": meta.get("orden", 100), "privado": privado}
        entradas.append(e)
        if len(datos) > MAX_ZIP_PERSONAJE:
            avisos.append(f"{e['id']}: pesa {MB(len(datos)).strip()} de descarga (límite {MB(MAX_ZIP_PERSONAJE).strip()})")
        if crudo > MAX_MEMORIA_PERSONAJE:
            avisos.append(f"{e['id']}: ocupa {MB(crudo).strip()} en memoria (límite {MB(MAX_MEMORIA_PERSONAJE).strip()})")
    entradas.sort(key=lambda e: (e["orden"], e["id"]))
    td, tm = sum(e["tamano"] for e in entradas), sum(e["memoria"] for e in entradas)
    if td > MAX_DESCARGA_TOTAL:
        avisos.append(f"TOTAL: {MB(td).strip()} de descarga al arrancar (límite {MB(MAX_DESCARGA_TOTAL).strip()})")
    if tm > MAX_MEMORIA_TOTAL:
        avisos.append(f"TOTAL: {MB(tm).strip()} en memoria (límite {MB(MAX_MEMORIA_TOTAL).strip()})")
    json.dump({"formato": 1, "personajes": entradas}, open(CATALOGO, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print(f"{'personaje':<22}{'descarga':>10}{'memoria':>11}  notas")
    for e in entradas:
        notas = ", ".join(x for x in ("PRIVADO" if e["privado"] else "", "desbloqueable" if e["desbloqueable"] else "") if x)
        print(f"{e['id']:<22}{MB(e['tamano']):>10}{MB(e['memoria']):>11}  {notas}")
    print(f"{'TOTAL (' + str(len(entradas)) + ')':<22}{MB(td):>10}{MB(tm):>11}")
    for a in avisos:
        print("AVISO de presupuesto -> " + a)
    for pid, errores in fallos:
        print(f"ERROR: '{pid}' NO se incluyó:")
        for x in errores:
            print("   - " + x)
    if any(e["privado"] for e in entradas):
        print("OJO: este catálogo incluye personajes PRIVADOS. Sirve para probar en casa; no lo publiques.")
    return 1 if fallos else 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["agregar"] and len(args) >= 2:
        agregar(args[1], "--privado" in args)
    elif args[:1] == ["construir"]:
        sys.exit(construir("--con-privados" in args))
    else:
        print(__doc__); sys.exit(2)
