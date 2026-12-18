# Cómo agregar un personaje

No hace falta recompilar el motor. Un personaje es una carpeta de archivos Mugen
(`.def`, `.sff`, `.air`, `.cmd`, `.cns`, `.snd`).

## Personaje propio o con permiso para publicarse

1. Ten el personaje en una carpeta o en un `.zip` (si viene en `.rar` o `.7z`, descomprímelo antes).
2. Abre **Git Bash** en la carpeta del proyecto.
3. Escribe `bash juego.sh personaje "RUTA"` cambiando `RUTA` por la ubicación de la carpeta o el zip. Verás una tabla con su peso.
4. Escribe `git add -A && git commit -m "Nuevo personaje"` para guardar el cambio.
5. Escribe `bash juego.sh publicar`. En unos 3 minutos aparece en la selección de personajes.

## Personaje de terceros (solo pruebas en casa)

Los personajes bajados de internet casi siempre usan material de juegos comerciales.
**No pueden ir al enlace público.** Para probarlos en tu teléfono, dentro de tu wifi:

1. Abre **Git Bash** en la carpeta del proyecto.
2. Escribe `bash juego.sh personaje-privado "RUTA"`.
3. Escribe `bash juego.sh probar-en-casa`. Te mostrará una dirección como `http://192.168.1.20:8080`.
4. Abre esa dirección en el navegador del teléfono, conectado a la misma wifi.

Quedan en `personajes-privados/`, que git ignora: nunca se suben.
Límite de este modo: al no ser una dirección segura (https), el teléfono no guarda
los personajes en caché ni deja instalarlo como app.

## Ajustes de cada personaje

Cada personaje tiene un `meta.json` en su carpeta (`personajes/<id>/meta.json`):

| Campo | Para qué sirve |
|---|---|
| `nombre` | Nombre que se muestra al cargar. |
| `version` | Súbelo cuando cambies archivos del personaje. |
| `orden` | Posición en la selección (menor = antes). |
| `escenario` | Su escenario, por ejemplo `stages/mi_escenario.def`. Los archivos van en `personajes/<id>/stages/`. |
| `desbloqueable` | `true` para que empiece oculto. |
| `condicion` | Qué hay que lograr para desbloquearlo (ver `GUIA_DESBLOQUEOS.md`). |

## Presupuesto de peso

Todos los personajes se descargan al abrir el juego, porque el motor saca los retratos
de la pantalla de selección de dentro de cada personaje. Por eso el total importa.
`bash juego.sh contenido` avisa si se pasa de estos límites iniciales (aún sin medir en
teléfonos reales):

- Un personaje: 12 MB de descarga, 30 MB en memoria.
- Todos juntos: 60 MB de descarga, 150 MB en memoria.

## Quitar un personaje

Borra su carpeta dentro de `personajes/` y vuelve a publicar.
