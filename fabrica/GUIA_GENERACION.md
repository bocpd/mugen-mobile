# Fábrica de personajes: de tu arte a un personaje jugable

Esta guía es para ti, Fer. Aquí no se edita ningún archivo de Mugen: tú entregas **dibujos de cada movimiento**
y la Fábrica arma el personaje con la lógica de pelea ya hecha (la plantilla **"equilibrado"**).

## La idea en 30 segundos

- La plantilla trae una lista fija de **ranuras** (reposo, caminar, saltar, puñetazos, patadas, recibir golpes...).
- Para cada ranura tú generas con IA unos cuantos cuadros (imágenes sueltas, o un video corto).
- La Fábrica quita el fondo, iguala el tamaño, pone los pies en su sitio y arma el personaje.
- Los tiempos de cada golpe y las cajas que pegan ya vienen en la plantilla: tu personaje **pelea igual que
  Kung Fu Man**, pero con tu cara y tu estilo. (Si un golpe no calza bien con tu dibujo, se ajusta en el visor.)

## Lo que necesitas instalado (una sola vez)

- Python 3.12 con Pillow y numpy (`pip install pillow numpy`).
- `ffmpeg`, solo si vas a dar **videos** en vez de imágenes sueltas. Si no lo tienes, usa imágenes (.png o .jpg).
- Para la prueba en el juego real: Node, Google Chrome y haber corrido una vez `bash juego.sh compilar`.

## Cómo pedírselo a la IA (esto es lo más importante)

Pega esto al principio de **todos** tus pedidos (cambia lo que está entre corchetes):

> Personaje de videojuego de peleas 2D, [descripción de tu personaje]. Vista lateral completa, cámara fija
> a la altura de su cintura, mirando hacia la **derecha**. Se ve el cuerpo **entero**, de pies a cabeza, con un
> poco de espacio alrededor. Fondo de **un solo color liso** ([verde brillante]) que **no aparece en el personaje**
> (ni en la ropa, ni en los ojos, ni en los brillos). Sin sombra en el piso, sin suelo, sin texto, sin otros personajes.
> **Mismo tamaño y misma distancia de la cámara en todos los cuadros.**

Reglas que no se rompen:

1. **Misma escala siempre.** El personaje debe medir lo mismo (en la pantalla) en todas las imágenes de todas las ranuras.
   Si cambias de herramienta o de resolución a mitad de camino, avisa y se vuelve a calibrar.
2. **Cámara lateral fija**, sin acercamientos, sin giros de cámara.
3. **Siempre mirando a la derecha.**
4. **Fondo liso de un solo color**, el mismo en todo. Que no se parezca a nada del personaje.
5. **El personaje completo dentro del cuadro**, sin que se salga ni toque los bordes (aunque patee o salte).
6. Si pides video: **5 a 8 segundos**, y que el movimiento sea **solo uno** (un puñetazo, no cuatro).

## La lista de ranuras

Las **obligatorias** hay que darlas todas. Las opcionales se pueden dejar para después: la Fábrica las rellena con
una parecida y te avisa. "Cuadros" es lo que conviene darle; si das más, se eligen repartidos parejo; si das menos, se repiten.

| Carpeta (ranura) | Obligatoria | Cuadros | Qué pedir |
|---|---|---|---|
| `reposo` | sí | 6 | Parado en guardia, respirando suave. El último cuadro se parece al primero. **Se hace primero: de aquí sale la escala de todo.** |
| `caminar_adelante` | sí | 8 | Camina a la derecha, un ciclo completo de pasos (sin salirse del cuadro). |
| `caminar_atras` | sí | 8 | Camina hacia atrás, un ciclo completo. |
| `agacharse` | sí | 3 | Empieza a doblar rodillas, casi agachado, agachado del todo. |
| `salto` | sí | 6 | Se agacha para el impulso, despega, sube estirado, punto más alto, cae, a punto de aterrizar. |
| `puno_debil` | sí | 3 | Prepara el puño, puño estirado al máximo, recoge. |
| `puno_fuerte` | sí | 6 | Puñetazo grande: carga, giro, puño estirado al máximo, sostiene, recoge, guardia. |
| `patada_debil` | sí | 3 | Sube la rodilla, pierna estirada al máximo, recoge. |
| `patada_fuerte` | sí | 6 | Patada grande: carga, rodilla, pierna estirada al máximo, sostiene, recoge, guardia. |
| `dano_alto` | sí | 4 | Recibe un golpe en la cara: cabeza hacia atrás, más atrás, recupera. |
| `dano_bajo` | sí | 3 | Recibe un golpe en el estómago: se dobla hacia adelante, sostiene, recupera. |
| `dano_aire` | sí | 4 | Sale volando hacia atrás: golpeado, subiendo, horizontal, cayendo. |
| `caida` | sí | 5 | Choca contra el piso de espaldas, rebote, tumbado (este se mantiene), empieza a incorporarse, tumbado otra vez. |
| `girar` | no | 1 | Un cuadro a medio girar, de frente. |
| `correr` | no | 6 | Corre a la derecha, ciclo de 6 cuadros. |
| `agachado_puno_debil` / `agachado_puno_fuerte` | no | 2 / 5 | Puñetazos agachado. |
| `agachado_patada_debil` / `agachado_patada_fuerte` | no | 4 / 7 | Patadas bajas agachado. |
| `aire_puno_debil` / `aire_puno_fuerte` | no | 2 / 4 | Puñetazos en pleno salto. |
| `aire_patada_debil` / `aire_patada_fuerte` | no | 3 / 3 | Patadas en pleno salto. |
| `agarre` | no | 8 | Agarra al rival y lo lanza. |
| `especial_palma` | no | 8 | Especial 1: empuja con la palma hacia adelante. |
| `especial_rodilla` | no | 8 | Especial 2: se lanza con la rodilla adelante. |
| `especial_ascendente` | no | 10 | Especial 3: golpe hacia arriba, salta y cae. |
| `especial_golpe`, `especial_zankou` | no | 7 / 8 | Especiales 4 y 5 (puedes ignorarlos: usan puño fuerte / patada fuerte). |
| `bloqueo_pie` / `bloqueo_agachado` / `bloqueo_aire` | no | 3 / 3 / 2 | Se cubre con los antebrazos. |
| `mareado` | no | 4 | Tambaleándose. |
| `victoria` | no | 7 | Pose de victoria. |
| `derrota` | no | 4 | Cae derrotado (al acabarse el tiempo). |

El texto exacto de cada ranura (para copiarlo a la IA) está en `fabrica/plantillas/equilibrado/plantilla.json`,
campo `descripcion` de cada una.

**Consejo:** empieza solo con las 13 obligatorias. Cuando el personaje ya se vea bien en el juego, añades las demás.

## Paso a paso (uno a la vez)

Todo se escribe en **Git Bash** (la ventana negra), parado en la carpeta del proyecto.

1. Abre Git Bash en la carpeta del proyecto (clic derecho en la carpeta, "Open Git Bash here").
2. Crea la carpeta de tu personaje. Escribe: `mkdir mi_personaje` y pulsa Enter. (Ponle el nombre que quieras, **sin espacios ni acentos**.)
3. Dentro de `mi_personaje`, crea un archivo de texto llamado `personaje.json` con exactamente esto
   (cambia `id` y `nombre`; el `id` es en minúsculas, sin espacios ni acentos; el `nombre` sin ñ ni acentos, porque la letra del juego no las tiene):
   ```
   {"id": "mi_personaje", "nombre": "Mi Personaje", "plantilla": "equilibrado"}
   ```
   Cómo saber que salió bien: el archivo se llama `personaje.json` y no `personaje.json.txt`.
4. Genera con la IA los cuadros del **reposo**. Mételos en una carpeta llamada exactamente `reposo`
   dentro de `mi_personaje` (así: `mi_personaje/reposo/01.png`, `02.png`...). Si te dio un video, pon el video solo
   (por ejemplo `mi_personaje/reposo/reposo.mp4`).
5. Repite el paso 4 para cada ranura obligatoria de la tabla. El **nombre de la carpeta** es el de la primera columna.
6. Escribe: `python fabrica/normalizar.py mi_personaje` y pulsa Enter.
   Debería decir "Calibración: el personaje mide ... px" y al final "Listo: N ranuras normalizadas".
   Los avisos que salgan (por ejemplo "casi no se pudo quitar el fondo") dicen qué arreglar en tu arte.
7. Mira la carpeta `mi_personaje/_listo/reposo/`: ahí están los cuadros ya limpios (fondo transparente, pies abajo al centro).
   Ábrelos: el personaje debe verse completo y sin pedazos de fondo.
8. Escribe: `python fabrica/empaquetar.py mi_personaje` y pulsa Enter.
   Si todo va bien termina con "Personaje creado en personajes/mi_personaje". Si falta alguna ranura obligatoria, te dice cuál.
9. Escribe: `python fabrica/validar.py mi_personaje` y pulsa Enter. Tarda unos 8 minutos: abre el juego de verdad
   (sin ventana), elige a tu personaje contra Kung Fu Man y revisa errores.
   Si dice **TODO BIEN**, abre `web/test/boot/shots/shot-final.png` y mira la captura. (Para saltarte la prueba del juego: añade `--sin-motor` al final.)
10. Para jugarlo: `bash juego.sh contenido` y luego `bash juego.sh probar`, y abre http://localhost:8080.

### Si tu personaje se ve movido o los golpes no calzan: el visor

1. Abre con doble clic el archivo `fabrica/visor/index.html`.
2. En "La carpeta del personaje" elige `personajes/mi_personaje/chars/mi_personaje`.
3. En "plantilla.json" elige `fabrica/plantillas/equilibrado/plantilla.json`.
4. Elige una animación de la lista. Mira que los **pies** queden sobre la cruz amarilla y que el cuadro azul (cuerpo) envuelva a tu personaje. El rojo es la zona que pega.
5. Si está corrido, usa las flechas ◀ ▶ ▲ ▼ para moverlo (le afecta a toda esa ranura).
6. Pulsa "Guardar ajustes.json" y mueve ese archivo adentro de `mi_personaje/`.
7. Vuelve a correr `python fabrica/empaquetar.py mi_personaje`.

El visor **no** edita las cajas de golpe (solo las muestra).

### Sonidos propios (opcional)

Crea `mi_personaje/sonidos/` y mete archivos `.wav` llamados `GRUPO_NUMERO.wav` (por ejemplo `5_0.wav` es el golpe
suave). Los que no pongas se quedan con los de la plantilla.

## Para probar sin gastar IA: el muñeco de relleno

`python fabrica/demo/generar_muneco.py` dibuja por programa un muñeco de palitos (carpeta `fabrica/demo/muneco_arte`).
Luego `python fabrica/empaquetar.py fabrica/demo/muneco_arte` lo convierte en `personajes/muneco`.

## Decisiones técnicas (por si algún día hace falta)

- **Formato del .sff: SFF v1 con PCX de 256 colores.** El motor (`engine/src/image.go`) lee v1 (PCX con RLE y paleta de
  256 colores) y v2 (PNG formatos 10/11/12, RLE, LZ5). v1 es lo más simple: un solo codificador de unas 15 líneas, una paleta
  compartida por todos los cuadros y sin tablas de paletas ni PNG internos. No encontré ninguna biblioteca de Python
  que escriba SFF (solo una en Go y la herramienta oficial `sprmake2`), así que `fabrica/comun.py` trae un escritor propio.
- Con v1 el motor toma los colores de un archivo `.act` (colores en orden inverso, color 0 transparente): se genera solo
  (`<id>.act`) y el `.def` lo declara con `pal1 =`. Sin ese archivo el motor dibuja el personaje invisible.
- **Tamaño:** el personaje de pie mide 104 px (Kung Fu Man mide ~105), con los pies en el punto (128,176) de un lienzo de 256x192.
  Los sprites se recortan a lo opaco y el eje es ese punto. Así las cajas heredadas (que miden ~80 px de alto) calzan.
- **Cómo se reparten los cuadros:** la animación pide una lista de sprites; si en una ranura hay M dibujos distintos y tú das N cuadros,
  al dibujo número k le toca el cuadro más cercano a la posición k·(N-1)/(M-1). Con un solo dibujo se usa el cuadro del medio.
- **Animaciones que se reescriben:** la 191 y la 192 (tablas de madera de la intro de Kung Fu Man) se dejan invisibles (`-1,0`),
  y la 170 (derrota) se reescribe solo si das la ranura `derrota`.

## Límites y pendientes

- **Licencia:** la lógica (`.air`, `.cmd`, `.cns`, `.snd`) viene de Kung Fu Man de Elecbyte, bajo licencia
  **Creative Commons Atribución-NoComercial**. Un personaje hecho con esta plantilla **no puede usarse comercialmente** mientras
  conserve esos archivos. Tus dibujos son tuyos.
- Solo existe la plantilla **equilibrado**. Pendientes: **rápido**, **pesado** y **a distancia** (hay que preparar sus propios
  `.air/.cmd/.cns`).
- Resolución: los sprites quedan a la resolución de juego (104 px de alto). Una versión en alta resolución queda pendiente.
- El visor solo lee los `.sff` de la Fábrica (SFF v1) y no edita cajas.
- Retratos de la selección: se sacan solos del reposo (cabeza y pecho). Poner retratos propios queda pendiente.
- Una sola paleta (no hay colores alternativos).
