// movil.js -- comportamiento de teléfono para MUGEN MOBILE:
//  1. Pantalla "Toca para empezar": el audio en iPhone solo arranca tras un
//     toque del usuario, así que el motor no se lanza hasta ese toque.
//  2. Aviso "Gira el teléfono" en vertical (iPhone no deja bloquear la
//     orientación desde una página web).
// No toca el motor. main.js espera a window.__esperarToque() antes de go.run.
"use strict";

(() => {
	const tactil = (window.matchMedia && window.matchMedia("(pointer: coarse)").matches) ||
		"ontouchstart" in window || (navigator.maxTouchPoints || 0) > 0;

	const estilo = document.createElement("style");
	estilo.textContent = `
.mm-capa {
	position: fixed; inset: 0; z-index: 80; display: none;
	flex-direction: column; align-items: center; justify-content: center; gap: 18px;
	background: #000; color: #fff; text-align: center;
	font: 600 20px/1.4 system-ui, sans-serif; letter-spacing: .04em;
	padding: env(safe-area-inset-top, 0px) env(safe-area-inset-right, 0px) env(safe-area-inset-bottom, 0px) env(safe-area-inset-left, 0px);
	user-select: none; -webkit-user-select: none; -webkit-touch-callout: none; touch-action: none;
}
.mm-capa small { font: 400 13px/1.5 system-ui, sans-serif; color: #999; letter-spacing: 0; max-width: 80vw; }
.mm-capa .mm-icono { font-size: 54px; line-height: 1; }
#mm-toque.mm-visible { display: flex; }
#mm-toque .mm-boton {
	padding: 16px 34px; border-radius: 999px; background: #e33; color: #fff;
	animation: mm-latir 1.4s ease-in-out infinite;
}
@keyframes mm-latir { 50% { transform: scale(1.06); } }
#mm-girar { z-index: 90; }
#mm-girar .mm-icono { animation: mm-rotar 2s ease-in-out infinite; }
@keyframes mm-rotar { 0%, 20% { transform: rotate(0); } 60%, 100% { transform: rotate(-90deg); } }
@media (orientation: portrait) { html.mm-tactil #mm-girar { display: flex; } }
`;
	document.head.appendChild(estilo);
	if (tactil) document.documentElement.classList.add("mm-tactil");

	const girar = document.createElement("div");
	girar.id = "mm-girar";
	girar.className = "mm-capa";
	girar.innerHTML = '<div class="mm-icono">\u{1F4F1}</div><div>Gira el teléfono</div><small>El juego se juega en horizontal.</small>';
	document.body.appendChild(girar);

	const toque = document.createElement("div");
	toque.id = "mm-toque";
	toque.className = "mm-capa";
	toque.innerHTML = '<div class="mm-boton">Toca para empezar</div><small id="mm-consejo"></small>';
	document.body.appendChild(toque);

	// Consejo de instalación, solo si no está ya instalada como app.
	const instalada = (window.matchMedia && (window.matchMedia("(display-mode: standalone)").matches ||
		window.matchMedia("(display-mode: fullscreen)").matches)) || window.navigator.standalone === true;
	const esIOS = /iPad|iPhone|iPod/.test(navigator.userAgent) ||
		(navigator.platform === "MacIntel" && (navigator.maxTouchPoints || 0) > 1);
	if (!instalada) {
		toque.querySelector("#mm-consejo").textContent = esIOS
			? "Para pantalla completa: botón Compartir → «Agregar a inicio», y ábrelo desde el icono."
			: "Para que se abra como una app: menú del navegador → «Agregar a pantalla principal».";
	}

	// Audio en iPhone: el AudioContext solo suena si se crea (o se reanuda)
	// DENTRO de un toque del usuario, y el motor todavía no existe cuando se
	// toca «empezar». Así que el contexto se crea aquí, en el toque, y se le
	// entrega al motor: cuando Go haga `new AudioContext(...)` recibe este mismo.
	function prepararAudio() {
		// Que suene aunque el iPhone tenga puesto el interruptor de silencio (Safari 17+).
		try { if (navigator.audioSession) navigator.audioSession.type = "playback"; } catch { /* no disponible */ }
		const AC = window.AudioContext || window.webkitAudioContext;
		if (!AC || window.__mmAudioCtx) return;
		try {
			const ctx = new AC();
			const s = ctx.createBufferSource();
			s.buffer = ctx.createBuffer(1, 1, ctx.sampleRate);
			s.connect(ctx.destination); s.start(0);
			if (ctx.resume) ctx.resume().catch(() => {});
			window.__mmAudioCtx = ctx;
			const Unico = function () { return ctx; }; // un constructor que devuelve un objeto entrega ese objeto
			window.AudioContext = Unico; window.webkitAudioContext = Unico;
		} catch (e) { console.warn("movil: no se pudo preparar el audio", e); }
	}
	// iOS deja el audio suspendido o «interrumpido» tras una llamada o al
	// volver de otra app: reintentar al levantar cualquier dedo.
	const reanudar = () => {
		const c = window.__mmAudioCtx;
		if (c && c.state !== "running" && c.resume) c.resume().catch(() => {});
	};
	window.addEventListener("touchend", reanudar, { passive: true, capture: true });
	document.addEventListener("visibilitychange", () => { if (!document.hidden) reanudar(); });

	// Resuelve cuando el usuario toca. En escritorio resuelve de inmediato.
	window.__esperarToque = () => new Promise((resolver) => {
		if (!tactil) { resolver(); return; }
		toque.classList.add("mm-visible");
		const listo = (e) => {
			if (e.cancelable) e.preventDefault();
			toque.removeEventListener("touchend", listo);
			toque.removeEventListener("click", listo);
			toque.classList.remove("mm-visible");
			prepararAudio();
			resolver();
		};
		toque.addEventListener("touchend", listo, { passive: false });
		toque.addEventListener("click", listo);
	});
})();
