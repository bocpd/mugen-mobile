// controles.js -- controles táctiles de MUGEN MOBILE.
//
// Sustituye al touch.js del fork. Igual que aquel, no toca el motor: simula
// un teclado enviando KeyboardEvent a window con las teclas del jugador 1
// (flechas, Z X C / A S D, Enter, Escape). El motor solo lee .code/.key.
//
// La disposición (tamaños, posiciones, zona muerta, vibración) NO está aquí:
// vive en controles.config.json.
//
// Comportamiento:
//  - Palanca de 8 direcciones a la izquierda. El toque que la agarra puede
//    salirse del dibujo sin soltarla, y cualquier toque dentro de la "zona de
//    toque" la agarra aunque no caiga encima.
//  - Botones a la derecha. Multitáctil: cada dedo se sigue por separado.
//  - Solo aparecen en pantallas táctiles. Se esconden si se conecta un mando
//    o se pulsa un teclado real, y vuelven al tocar la pantalla.
//  - Vibración corta al pulsar (donde el navegador lo permite).
//
// Para pruebas: window.__ikemenTouch.{show,hide,toggle,state,isVisible,config}.
"use strict";

(() => {
	const POR_DEFECTO = {
		palanca: {
			tamano: [124, 38, 190], margenIzquierdo: 18, margenInferior: 18,
			zonaMuerta: 0.24, anchoDiagonal: 45, zonaDeToque: { ancho: 0.45, alto: 0.80 },
		},
		botones: {
			tamano: [46, 13, 66], margenDerecho: 14, margenInferior: 14,
			lista: [
				{ etiqueta: "A", tecla: "KeyZ", x: 2.75, y: 0.55 },
				{ etiqueta: "B", tecla: "KeyX", x: 1.70, y: 0.80 },
				{ etiqueta: "C", tecla: "KeyC", x: 0.65, y: 1.05 },
				{ etiqueta: "X", tecla: "KeyA", x: 2.90, y: 1.60 },
				{ etiqueta: "Y", tecla: "KeyS", x: 1.85, y: 1.85 },
				{ etiqueta: "Z", tecla: "KeyD", x: 0.80, y: 2.10 },
			],
		},
		sistema: [
			{ etiqueta: "ATRÁS", tecla: "Escape" },
			{ etiqueta: "START", tecla: "Enter" },
		],
		vibracion: { activa: true, milisegundos: 12 },
		opacidad: 1,
	};

	// KeyboardEvent.code -> .key
	const KEY_OF = {
		ArrowUp: "ArrowUp", ArrowDown: "ArrowDown", ArrowLeft: "ArrowLeft", ArrowRight: "ArrowRight",
		KeyZ: "z", KeyX: "x", KeyC: "c", KeyA: "a", KeyS: "s", KeyD: "d",
		Enter: "Enter", Escape: "Escape",
	};
	const ARRIBA = 1, ABAJO = 2, IZQ = 4, DER = 8;
	const TECLA_DIR = { [ARRIBA]: "ArrowUp", [ABAJO]: "ArrowDown", [IZQ]: "ArrowLeft", [DER]: "ArrowRight" };
	const CLAVE_OCULTO = "ikemen.touch.hidden";

	const esTactil = () =>
		(window.matchMedia && window.matchMedia("(pointer: coarse)").matches) ||
		"ontouchstart" in window || (navigator.maxTouchPoints || 0) > 0;

	let cfg = POR_DEFECTO;

	// ---- teclas sintéticas (con conteo, para no dejar teclas pegadas) -------
	const pulsadas = new Map(); // code -> cuántas fuentes la mantienen
	function emitir(tipo, code) {
		window.dispatchEvent(new KeyboardEvent(tipo, {
			code, key: KEY_OF[code] || code, bubbles: true, cancelable: true, composed: true,
		}));
	}
	function bajar(code) {
		const n = (pulsadas.get(code) || 0) + 1;
		pulsadas.set(code, n);
		if (n === 1) emitir("keydown", code);
	}
	function subir(code) {
		const n = (pulsadas.get(code) || 0) - 1;
		if (n <= 0) { if (pulsadas.delete(code)) emitir("keyup", code); }
		else pulsadas.set(code, n);
	}
	function soltarTodo() {
		for (const code of [...pulsadas.keys()]) { pulsadas.delete(code); emitir("keyup", code); }
	}

	function vibrar() {
		const v = cfg.vibracion;
		if (!v || !v.activa || !navigator.vibrate) return;
		try { navigator.vibrate(v.milisegundos || 10); } catch { /* bloqueado */ }
	}

	// Se reintenta en cada toque: es barato y el primero puede no bastar.
	function despertarAudio() {
		if (typeof window.__ikemenResumeAudio === "function") {
			try { window.__ikemenResumeAudio(); } catch { /* aún no arranca */ }
		}
	}

	// Dirección (máscara de bits) a partir del desplazamiento del pulgar.
	// dx, dy en píxeles desde el centro (y hacia abajo); radio en píxeles.
	function direccion(dx, dy, radio) {
		const p = cfg.palanca;
		if (Math.hypot(dx, dy) < radio * p.zonaMuerta) return 0;
		const diag = Math.min(60, Math.max(30, p.anchoDiagonal || 45));
		const ang = (Math.atan2(-dy, dx) * 180 / Math.PI + 360) % 360; // 0 = derecha, antihorario
		const dentro = ((ang % 90) + 90) % 90; // posición dentro del cuadrante
		const cuadrante = Math.floor(ang / 90) % 4;
		const cardinales = [DER, ARRIBA, IZQ, ABAJO];
		const a = cardinales[cuadrante], b = cardinales[(cuadrante + 1) % 4];
		const mitadCardinal = (90 - diag) / 2;
		if (dentro < mitadCardinal) return a;
		if (dentro > 90 - mitadCardinal) return b;
		return a | b;
	}

	// ---- DOM -----------------------------------------------------------------
	let raiz = null, baseEl = null, perillaEl = null, flechas = null;

	const clamp = (t) => `clamp(${t[0]}px, ${t[1]}vmin, ${t[2]}px)`;

	function css() {
		const p = cfg.palanca, b = cfg.botones;
		const maxX = Math.max(...b.lista.map((k) => k.x)) + 0.5;
		const maxY = Math.max(...b.lista.map((k) => k.y)) + 0.5;
		return `
#ikemen-touch {
	position: fixed; inset: 0; z-index: 40; pointer-events: none;
	user-select: none; -webkit-user-select: none;
	-webkit-touch-callout: none; -webkit-tap-highlight-color: transparent;
	font-family: system-ui, sans-serif; opacity: ${cfg.opacidad};
	--tu: ${clamp(b.tamano)};
	--dp: ${clamp(p.tamano)};
	--sal: env(safe-area-inset-left, 0px); --sar: env(safe-area-inset-right, 0px);
	--sat: env(safe-area-inset-top, 0px); --sab: env(safe-area-inset-bottom, 0px);
}
#ikemen-touch * { touch-action: none; box-sizing: border-box; }
#ikemen-touch.itc-hidden .itc-pad, #ikemen-touch.itc-auto .itc-pad { display: none; }
#ikemen-touch.itc-auto .itc-toggle { display: none; }
.itc-toggle {
	position: absolute; top: calc(var(--sat) + 10px); right: calc(var(--sar) + 10px);
	width: 40px; height: 34px; display: flex; align-items: center; justify-content: center;
	font-size: 19px; line-height: 1; background: rgba(16,16,22,.55);
	border: 1px solid rgba(255,255,255,.18); border-radius: 10px;
	pointer-events: auto; cursor: pointer; opacity: .85;
}
#ikemen-touch.itc-hidden .itc-toggle { opacity: .5; filter: grayscale(1); }
.itc-zona {
	position: absolute; left: 0; bottom: 0;
	width: ${p.zonaDeToque.ancho * 100}%; height: ${p.zonaDeToque.alto * 100}%;
	pointer-events: auto;
}
.itc-dpad {
	position: absolute;
	left: calc(var(--sal) + ${p.margenIzquierdo}px); bottom: calc(var(--sab) + ${p.margenInferior}px);
	width: var(--dp); height: var(--dp); border-radius: 50%;
	background: radial-gradient(circle at 50% 45%, rgba(40,40,52,.40), rgba(14,14,20,.42));
	border: 1px solid rgba(255,255,255,.16); pointer-events: none;
}
.itc-knob {
	position: absolute; left: 50%; top: 50%; width: 42%; height: 42%;
	margin: -21% 0 0 -21%; border-radius: 50%;
	background: rgba(255,255,255,.16); border: 1px solid rgba(255,255,255,.35);
	will-change: transform;
}
.itc-dpad.itc-on .itc-knob { background: rgba(226,51,51,.50); border-color: rgba(255,255,255,.7); }
.itc-ar {
	position: absolute; font-size: calc(var(--dp) * .12); color: rgba(255,255,255,.35);
	pointer-events: none; transition: color 60ms linear;
}
.itc-ar.itc-on { color: #fff; text-shadow: 0 0 10px rgba(255,90,90,.95); }
.itc-btns {
	position: absolute;
	right: calc(var(--sar) + ${b.margenDerecho}px); bottom: calc(var(--sab) + ${b.margenInferior}px);
	width: calc(var(--tu) * ${maxX.toFixed(2)}); height: calc(var(--tu) * ${maxY.toFixed(2)});
	pointer-events: none;
}
.itc-btn {
	position: absolute; width: var(--tu); height: var(--tu);
	display: flex; align-items: center; justify-content: center; border-radius: 50%;
	background: rgba(16,16,24,.44); border: 1px solid rgba(255,255,255,.22);
	color: rgba(255,255,255,.88); font-size: calc(var(--tu) * .34); font-weight: 600;
	pointer-events: auto; transition: transform 50ms linear, background-color 50ms linear;
}
/* Área de toque más grande que el dibujo: perdona pulgares imprecisos. */
.itc-btn::before { content: ""; position: absolute; inset: -9%; border-radius: 50%; }
.itc-btn.itc-on, .itc-pill.itc-on {
	background: rgba(226,51,51,.55); border-color: rgba(255,255,255,.65);
}
.itc-btn.itc-on { transform: scale(.92); }
.itc-meta {
	/* Arriba a la izquierda, en columna: en el centro tapaban el reloj y las barras de vida. */
	position: absolute; top: calc(var(--sat) + 8px); left: calc(var(--sal) + 10px);
	display: flex; flex-direction: column; gap: 8px; pointer-events: none;
}
.itc-pill {
	padding: 8px 14px; border-radius: 999px; background: rgba(16,16,24,.5); text-align: center;
	border: 1px solid rgba(255,255,255,.2); color: rgba(255,255,255,.8);
	font-size: 11px; font-weight: 600; letter-spacing: .12em; pointer-events: auto;
}
html.itc-touch-active, html.itc-touch-active body,
html.itc-touch-active #stage, html.itc-touch-active #ikemen-canvas {
	touch-action: none; user-select: none; -webkit-user-select: none;
	-webkit-touch-callout: none; overscroll-behavior: none;
}
`;
	}

	function el(tag, clase, texto) {
		const e = document.createElement(tag);
		if (clase) e.className = clase;
		if (texto !== undefined) e.textContent = texto;
		return e;
	}

	// ---- seguimiento multitáctil: identificador de toque -> { move?, end } ---
	const toques = new Map();
	function alMover(e) {
		let propio = false;
		for (const t of e.changedTouches) {
			const h = toques.get(t.identifier);
			if (h) { propio = true; if (h.move) h.move(t); }
		}
		if (propio && e.cancelable) e.preventDefault();
	}
	function alSoltar(e) {
		for (const t of e.changedTouches) {
			const h = toques.get(t.identifier);
			if (h) { toques.delete(t.identifier); h.end(); }
		}
	}

	function hacerPulsable(elem, code) {
		elem.addEventListener("touchstart", (e) => {
			e.preventDefault();
			despertarAudio();
			for (const t of e.changedTouches) {
				if (toques.has(t.identifier)) continue;
				elem.classList.add("itc-on");
				bajar(code);
				vibrar();
				toques.set(t.identifier, { end: () => { elem.classList.remove("itc-on"); subir(code); } });
			}
		}, { passive: false });
	}

	function hacerPalanca(zona) {
		let duenio = null, mascara = 0, rect = null;

		function aplicar(nueva) {
			const cambio = mascara ^ nueva;
			if (!cambio) return;
			for (const bit of [ARRIBA, ABAJO, IZQ, DER]) {
				if (!(cambio & bit)) continue;
				if (nueva & bit) { bajar(TECLA_DIR[bit]); flechas[bit].classList.add("itc-on"); }
				else { subir(TECLA_DIR[bit]); flechas[bit].classList.remove("itc-on"); }
			}
			mascara = nueva;
		}
		function seguir(t) {
			const radio = rect.width / 2;
			let dx = t.clientX - (rect.left + radio), dy = t.clientY - (rect.top + radio);
			aplicar(direccion(dx, dy, radio));
			const d = Math.hypot(dx, dy), tope = radio * 0.62;
			if (d > tope) { dx *= tope / d; dy *= tope / d; }
			perillaEl.style.transform = `translate(${dx.toFixed(1)}px, ${dy.toFixed(1)}px)`;
		}

		zona.addEventListener("touchstart", (e) => {
			e.preventDefault();
			despertarAudio();
			for (const t of e.changedTouches) {
				if (duenio !== null || toques.has(t.identifier)) continue;
				duenio = t.identifier;
				rect = baseEl.getBoundingClientRect();
				baseEl.classList.add("itc-on");
				seguir(t);
				toques.set(t.identifier, {
					move: seguir,
					end: () => {
						duenio = null; aplicar(0);
						baseEl.classList.remove("itc-on");
						perillaEl.style.transform = "";
					},
				});
			}
		}, { passive: false });
	}

	function construir() {
		if (raiz) return;
		const estilo = document.createElement("style");
		estilo.id = "ikemen-touch-style";
		estilo.textContent = css();
		document.head.appendChild(estilo);
		document.documentElement.classList.add("itc-touch-active");

		raiz = el("div");
		raiz.id = "ikemen-touch";

		const interruptor = el("div", "itc-toggle", "\u{1F3AE}");
		interruptor.setAttribute("role", "button");
		interruptor.setAttribute("aria-label", "Mostrar u ocultar los controles");
		interruptor.addEventListener("touchstart", (e) => { e.preventDefault(); despertarAudio(); api.toggle(); }, { passive: false });
		interruptor.addEventListener("click", () => api.toggle());
		raiz.appendChild(interruptor);

		const pad = el("div", "itc-pad");

		const zona = el("div", "itc-zona");
		baseEl = el("div", "itc-dpad");
		perillaEl = el("div", "itc-knob");
		baseEl.appendChild(perillaEl);
		flechas = {};
		for (const [bit, left, top, rot] of [
			[ARRIBA, "50%", "11%", 0], [DER, "89%", "50%", 90], [ABAJO, "50%", "89%", 180], [IZQ, "11%", "50%", 270],
		]) {
			const a = el("span", "itc-ar", "▲");
			a.style.left = left; a.style.top = top;
			a.style.transform = `translate(-50%, -50%) rotate(${rot}deg)`;
			baseEl.appendChild(a);
			flechas[bit] = a;
		}
		zona.appendChild(baseEl);
		hacerPalanca(zona);
		pad.appendChild(zona);

		const btns = el("div", "itc-btns");
		for (const b of cfg.botones.lista) {
			const btn = el("div", "itc-btn", b.etiqueta);
			btn.dataset.code = b.tecla;
			btn.style.right = `calc(var(--tu) * ${(b.x - 0.5).toFixed(2)})`;
			btn.style.bottom = `calc(var(--tu) * ${(b.y - 0.5).toFixed(2)})`;
			hacerPulsable(btn, b.tecla);
			btns.appendChild(btn);
		}
		pad.appendChild(btns);

		const meta = el("div", "itc-meta");
		for (const s of cfg.sistema) {
			const pill = el("div", "itc-pill", s.etiqueta);
			pill.dataset.code = s.tecla;
			hacerPulsable(pill, s.tecla);
			meta.appendChild(pill);
		}
		pad.appendChild(meta);

		raiz.appendChild(pad);
		document.body.appendChild(raiz);

		window.addEventListener("touchmove", alMover, { passive: false });
		window.addEventListener("touchend", alSoltar, { passive: true });
		window.addEventListener("touchcancel", alSoltar, { passive: true });

		// Nunca dejar teclas pegadas si la pestaña pierde el foco.
		window.addEventListener("blur", panico);
		document.addEventListener("visibilitychange", () => { if (document.hidden) panico(); });

		// Sin zoom por doble toque, sin menú de pulsación larga, sin pellizco.
		const stage = document.getElementById("stage");
		if (stage) stage.addEventListener("touchend", (e) => { if (e.cancelable) e.preventDefault(); }, { passive: false });
		document.addEventListener("contextmenu", (e) => e.preventDefault());
		document.addEventListener("gesturestart", (e) => e.preventDefault());
		document.addEventListener("dblclick", (e) => e.preventDefault());

		// Mando o teclado real: esconder. Tocar la pantalla: volver a mostrar.
		const autoOcultar = (si) => { if (si) panico(); raiz.classList.toggle("itc-auto", si); };
		window.addEventListener("gamepadconnected", () => autoOcultar(true));
		window.addEventListener("gamepaddisconnected", () => {
			const quedan = navigator.getGamepads ? [...navigator.getGamepads()].some(Boolean) : false;
			if (!quedan) autoOcultar(false);
		});
		window.addEventListener("keydown", (e) => { if (e.isTrusted) autoOcultar(true); });
		window.addEventListener("touchstart", () => { if (raiz.classList.contains("itc-auto")) autoOcultar(false); }, { passive: true, capture: true });
	}

	function panico() {
		// Terminar cada toque como si se hubiera levantado el dedo: si solo se
		// borrara el registro, la palanca se quedaría «agarrada» para siempre.
		for (const h of [...toques.values()]) { try { h.end(); } catch { /* nada */ } }
		toques.clear();
		soltarTodo();
		if (!raiz) return;
		for (const n of raiz.querySelectorAll(".itc-on")) n.classList.remove("itc-on");
		if (perillaEl) perillaEl.style.transform = "";
	}

	const api = {
		show() {
			construir();
			raiz.classList.remove("itc-hidden", "itc-auto");
			try { localStorage.removeItem(CLAVE_OCULTO); } catch { /* modo privado */ }
		},
		hide() {
			if (!raiz) return;
			raiz.classList.add("itc-hidden");
			panico();
			try { localStorage.setItem(CLAVE_OCULTO, "1"); } catch { /* modo privado */ }
		},
		toggle() {
			if (!raiz || raiz.classList.contains("itc-hidden")) api.show();
			else api.hide();
		},
		state() { return [...pulsadas.keys()]; },
		isVisible() { return !!raiz && !raiz.classList.contains("itc-hidden") && !raiz.classList.contains("itc-auto"); },
		config() { return cfg; },
		direccion, // expuesta para las pruebas
	};
	window.__ikemenTouch = api;

	function mezclar(base, extra) {
		const out = { ...base };
		for (const k of Object.keys(extra || {})) {
			if (k.startsWith("_")) continue;
			const v = extra[k];
			out[k] = (v && typeof v === "object" && !Array.isArray(v) && base[k] && typeof base[k] === "object")
				? mezclar(base[k], v) : v;
		}
		return out;
	}

	function arrancar() {
		if (!esTactil()) return; // escritorio: nada (se puede forzar con __ikemenTouch.show())
		construir();
		let oculto = false;
		try { oculto = localStorage.getItem(CLAVE_OCULTO) === "1"; } catch { /* modo privado */ }
		if (oculto) raiz.classList.add("itc-hidden");
	}

	api.listo = fetch("controles.config.json", { cache: "no-cache" })
		.then((r) => (r.ok ? r.json() : null))
		.then((j) => { if (j) cfg = mezclar(POR_DEFECTO, j); })
		.catch((e) => { console.warn("controles: no se pudo leer controles.config.json, uso los valores por defecto", e); })
		.then(arrancar);
})();
