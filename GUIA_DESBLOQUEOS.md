# Personajes desbloqueables

Versión simple: el progreso se guarda **en el teléfono**.

## Lo que debes saber antes

- **Se pierde** si el jugador borra los datos del navegador o cambia de teléfono.
- **Se puede saltar**: quien sepa de computadoras puede editarlo, y el personaje bloqueado
  se descarga igual que los demás (solo está oculto).
- Para que el progreso siga al jugador de un teléfono a otro hacen falta cuentas y un
  servidor. Eso es la "versión completa" de la Fase 5 y aún no está hecha.

## Cómo hacer desbloqueable a un personaje

1. Abre el archivo `personajes/<id>/meta.json` del personaje con el Bloc de notas.
2. Cambia `"desbloqueable": false` por `"desbloqueable": true`.
3. En `"condicion"` pon una de las reglas de la tabla de abajo.
4. Guarda el archivo.
5. En Git Bash: `git add -A && git commit -m "Desbloqueable"` y luego `bash juego.sh publicar`.

| Regla | Qué escribir en `"condicion"` |
|---|---|
| Ganar 10 peleas contra la máquina | `{ "tipo": "victorias", "cantidad": 10 }` |
| Ganar 5 peleas usando a Kung Fu Man | `{ "tipo": "victorias_con", "personaje": "kfm720", "cantidad": 5 }` |
| Terminar el modo arcade | `{ "tipo": "arcade" }` |
| Terminar el modo arcade 3 veces | `{ "tipo": "arcade", "cantidad": 3 }` |
| Terminar el arcade con un personaje concreto | `{ "tipo": "arcade_con", "personaje": "kfm720" }` |

El `"personaje"` es el nombre de su carpeta dentro de `personajes/` (o `kfm720` para el
Kung Fu Man base).

## Cómo se comporta

- El personaje bloqueado no se ve: su casilla queda vacía en la selección.
- Solo cuentan las victorias **contra la máquina** (Arcade, Survival, etc.). No cuentan
  las peleas contra otra persona, ni Practice, ni Watch.
- El personaje aparece al volver al menú principal o al entrar a un modo después de
  cumplir la condición. No sale ningún aviso de "¡desbloqueado!" (pendiente).

## Ejemplo incluido

**Suave Dude** está oculto y aparece al ganar **3 peleas** contra la máquina.

## Para empezar de cero en un teléfono

Borra los datos del sitio en el navegador (o desinstala el icono y borra los datos de
navegación de esa página).
