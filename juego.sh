#!/usr/bin/env bash
# Comando único del proyecto. Se corre con Git Bash desde la carpeta del proyecto:
#   bash juego.sh compilar    compila el motor y empaqueta el contenido en web/
#   bash juego.sh contenido   solo reempaqueta el contenido (rápido, sin recompilar)
#   bash juego.sh probar      levanta el juego en http://localhost:8080
#   bash juego.sh publicar    compila, y sube a GitHub; GitHub reconstruye y publica solo
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

GO_DIR="/c/Users/Fernando/sdk/go1.27.5/go/bin"
[[ -d "$GO_DIR" ]] && export PATH="$GO_DIR:$PATH"
command -v zip >/dev/null 2>&1 || export PATH="$PWD/herramientas:$PATH"  # sustituto de zip
export GOTOOLCHAIN=go1.24.7  # la versión de Go que pide el motor del fork

case "${1:-}" in
	compilar)  bash build/wasm.sh ;;
	contenido) bash build/wasm.sh --shell-only ;;
	probar)    echo "Abre http://localhost:8080  (Ctrl+C para parar)"; node web/dev-server.mjs 8080 ;;
	publicar)
		bash build/wasm.sh
		if [[ -n "$(git status --porcelain --untracked-files=no -- . ':!web/wasm_exec.js')" ]]; then
			echo "Hay cambios sin guardar (commit). Guárdalos antes de publicar:" >&2
			git status --short --untracked-files=no >&2
			exit 1
		fi
		git push origin HEAD:main
		echo "Subido. GitHub tarda unos 3 minutos en reconstruir y publicar en:"
		echo "  https://bocpd.github.io/mugen-mobile/"
		echo "Progreso: https://github.com/bocpd/mugen-mobile/actions"
		;;
	*) sed -n '2,6p' "$0"; exit 2 ;;
esac
