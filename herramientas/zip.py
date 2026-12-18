"""Sustituto mínimo del programa `zip` para compilar en Windows (Git Bash no lo trae).

Solo cubre lo que usa build/wasm.sh:  zip -q -r SALIDA.zip DIR... [-x PATRON]...
Igual que el zip real, si SALIDA.zip ya existe se actualiza: las entradas con la
misma ruta se reemplazan (así content/ pisa al contenido base del motor).
"""
import fnmatch, os, sys, zipfile

args = [a for a in sys.argv[1:] if a not in ("-q", "-r")]
out, dirs, excl = None, [], []
i = 0
while i < len(args):
    if args[i] == "-x":
        excl.append(args[i + 1]); i += 2; continue
    if args[i].startswith("-"):
        sys.exit(f"zip.py: opción no soportada: {args[i]}")
    if out is None: out = args[i]
    else: dirs.append(args[i])
    i += 1
if not out or not dirs:
    sys.exit("uso: zip -q -r SALIDA.zip DIR... [-x PATRON]...")

entries = {}  # ruta -> bytes (None = directorio)
if os.path.exists(out):
    with zipfile.ZipFile(out) as z:
        for info in z.infolist():
            entries[info.filename] = None if info.is_dir() else z.read(info)

skip = lambda p: any(fnmatch.fnmatchcase(p, pat) for pat in excl)
for d in dirs:
    for root, subdirs, files in os.walk(d):
        subdirs.sort()
        rel = root.replace(os.sep, "/")
        if not skip(rel + "/"):
            entries[rel + "/"] = None
        for f in sorted(files):
            p = rel + "/" + f
            if not skip(p):
                with open(os.path.join(root, f), "rb") as fh:
                    entries[p] = fh.read()

with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for name, data in entries.items():
        if data is None: z.writestr(zipfile.ZipInfo(name), b"")
        else: z.writestr(name, data)
