#!/usr/bin/env bash
# Comando único del proyecto. Se corre con Git Bash desde la carpeta del proyecto:
#   bash juego.sh compilar    compila el motor y empaqueta el contenido en web/
#   bash juego.sh contenido   solo reempaqueta el contenido (rápido, sin recompilar)
#   bash juego.sh probar      levanta el juego en http://localhost:8080
#   bash juego.sh personaje RUTA           importa un personaje (carpeta o .zip) al catálogo público
#   bash juego.sh personaje-privado RUTA   igual, pero solo para pruebas en casa (no se sube)
#   bash juego.sh probar-en-casa           sirve el juego CON los privados, para abrirlo desde el teléfono en tu wifi
#   bash juego.sh fabricar CARPETA          convierte tu arte en personaje jugable (ver fabrica/GUIA_GENERACION.md)
#   bash juego.sh fabricar-probar CARPETA   igual, y además lo prueba en el motor real (tarda unos 8 minutos)
#   bash juego.sh publicar    compila, y sube a GitHub y espera a que quede publicado
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

GO_DIR="/c/Users/Fernando/sdk/go1.27.5/go/bin"
[[ -d "$GO_DIR" ]] && export PATH="$GO_DIR:$PATH"
command -v zip >/dev/null 2>&1 || export PATH="$PWD/herramientas:$PATH"  # sustituto de zip
export PYTHONIOENCODING=utf-8  # para que los acentos salgan bien en la consola de Windows
export GOTOOLCHAIN=go1.24.7  # la versión de Go que pide el motor del fork

case "${1:-}" in
	compilar)  bash build/wasm.sh; python herramientas/personajes.py construir ;;
	contenido) bash build/wasm.sh --shell-only; python herramientas/personajes.py construir ;;
	probar)    python herramientas/personajes.py construir
	           echo "Abre http://localhost:8080  (Ctrl+C para parar)"; node web/dev-server.mjs 8080 ;;
	personaje) python herramientas/personajes.py agregar "${2:?falta la ruta de la carpeta o el .zip}"
	           python herramientas/personajes.py construir ;;
	personaje-privado)
	           python herramientas/personajes.py agregar "${2:?falta la ruta de la carpeta o el .zip}" --privado
	           python herramientas/personajes.py construir --con-privados ;;
	fabricar)  python fabrica/empaquetar.py "${2:?falta la carpeta con tu arte}"
	           python fabrica/validar.py "$2" --sin-motor
	           python herramientas/personajes.py construir ;;
	fabricar-probar)
	           python fabrica/empaquetar.py "${2:?falta la carpeta con tu arte}"
	           CHROME_BIN="${CHROME_BIN:-C:/Program Files/Google/Chrome/Application/chrome.exe}" python fabrica/validar.py "$2" ;;
	probar-en-casa)
		[[ -f web/ikemen.wasm ]] || bash build/wasm.sh
		python herramientas/personajes.py construir --con-privados
		ip="$(powershell -NoProfile -Command "(Get-NetIPAddress -AddressFamily IPv4 | Where-Object { \$_.PrefixOrigin -eq 'Dhcp' } | Select-Object -First 1).IPAddress" 2>/dev/null | tr -d '\r')"
		echo "En el teléfono (misma wifi que esta computadora) abre:  http://${ip:-IP-DE-ESTA-PC}:8080"
		echo "Si Windows pregunta por el firewall, elige «Permitir» en redes privadas; si no, el teléfono no podrá entrar."
		echo "Ctrl+C para parar. Al terminar corre 'bash juego.sh contenido' para quitar los privados del catálogo."
		HOST=0.0.0.0 node web/dev-server.mjs 8080 ;;
	publicar)
		bash build/wasm.sh
		python herramientas/personajes.py construir   # sin privados
		if [[ -n "$(git status --porcelain --untracked-files=no -- . ':!web/wasm_exec.js')" ]]; then
			echo "Hay cambios sin guardar (commit). Guárdalos antes de publicar:" >&2
			git status --short --untracked-files=no >&2
			exit 1
		fi
		git push origin HEAD:main
		gh workflow run deploy-pages.yml --repo bocpd/mugen-mobile --ref main
		sleep 8
		run_id="$(gh run list --repo bocpd/mugen-mobile --workflow deploy-pages.yml --limit 1 --json databaseId --jq '.[0].databaseId')"
		echo "GitHub está reconstruyendo el juego (unos 2 minutos)..."
		gh run watch "$run_id" --repo bocpd/mugen-mobile --exit-status --interval 15 >/dev/null
		echo "Publicado: https://bocpd.github.io/mugen-mobile/  (la página puede tardar 1 minuto más en refrescarse)"
		;;
	*) sed -n '2,11p' "$0"; exit 2 ;;
esac
