// catalogo.js -- carga los personajes del catálogo de MUGEN MOBILE.
//
// catalogo.json (generado por herramientas/personajes.py) lista los paquetes:
// un zip por personaje con chars/<id>/... y, si trae, stages/...
// Aquí, antes de arrancar el motor:
//   1. Se descarga cada paquete que este jugador puede usar, con barra de
//      progreso, y se guarda en la caché del navegador (Cache API). La
//      próxima vez no se vuelve a descargar salvo que cambie su versión.
//   2. Se monta sobre el contenido base (/ikemen).
//   3. Se añaden sus líneas a data/select.def para que salgan en la selección.
// Los personajes son datos: agregar uno nunca requiere recompilar el motor.
//
// Nota: el motor lee los retratos de la pantalla de selección desde el .sff
// de cada personaje, así que necesita todos los paquetes al arrancar. Por eso
// se bajan aquí y no al elegir personaje.
"use strict";

(() => {
	const CACHE = "mm-personajes-v1";
	const fmtMB = (n) => (n / 1048576).toFixed(1) + " MB";

	async function bajarConCache(p, alAvanzar) {
		const url = "personajes/" + p.archivo + "?v=" + encodeURIComponent(p.sha);
		let cache = null;
		try { cache = await caches.open(CACHE); } catch { /* sin Cache API (http en red local, modo privado) */ }
		if (cache) {
			const hit = await cache.match(url);
			if (hit) { const b = new Uint8Array(await hit.arrayBuffer()); alAvanzar(b.length); return { bytes: b, deCache: true }; }
		}
		const r = await fetch(url);
		if (!r.ok) throw new Error(p.archivo + ": HTTP " + r.status);
		const partes = []; let n = 0;
		const lector = r.body.getReader();
		for (;;) {
			const { done, value } = await lector.read();
			if (done) break;
			partes.push(value); n += value.length; alAvanzar(value.length);
		}
		const bytes = new Uint8Array(n);
		let o = 0; for (const c of partes) { bytes.set(c, o); o += c.length; }
		if (cache) {
			try {
				await cache.put(url, new Response(bytes, { headers: { "Content-Type": "application/zip" } }));
				// Borra versiones viejas de este mismo paquete.
				for (const k of await cache.keys()) {
					const u = new URL(k.url);
					if (u.pathname.endsWith("/personajes/" + p.archivo) && !k.url.endsWith(url)) await cache.delete(k);
				}
			} catch (e) { console.warn("catálogo: no se pudo guardar en caché " + p.archivo, e); }
		}
		return { bytes, deCache: false };
	}

	// meta.json "condicion" -> llamada a mm_ok() de external/mods/mm_progreso.lua.
	// Solo se aceptan identificadores y números: nada del catálogo llega a Lua como código.
	function condicionLua(c) {
		const tipo = String(c.tipo || "");
		if (!/^(victorias|victorias_con|arcade|arcade_con)$/.test(tipo)) throw new Error("condición desconocida: " + tipo);
		const args = ["'" + tipo + "'"];
		if (c.personaje !== undefined) {
			if (!/^[a-z0-9_]+$/i.test(c.personaje)) throw new Error("personaje inválido en condición");
			args.push("'" + String(c.personaje).toLowerCase() + "'");
		}
		if (c.cantidad !== undefined) args.push(String(Math.max(1, Math.floor(Number(c.cantidad)) || 1)));
		return "mm_ok(" + args.join(", ") + ")";
	}

	function lineaSelect(p) {
		let l = p.id + "/" + p.def + ", " + (p.escenario || "stages/stage0-720.def");
		for (const extra of p.selectExtra || []) l += ", " + extra;
		// Desbloqueable: oculto hasta cumplir la condición. 'unlock' debe ir al final.
		if (p.desbloqueable && p.condicion) l += ", hidden=2, unlock = " + condicionLua(p.condicion);
		return l;
	}

	function reescribirSelect(personajes) {
		const ruta = "/ikemen/data/select.def";
		const crudo = globalThis.__fsLeer(ruta);
		if (!crudo) throw new Error("no encuentro data/select.def");
		// Byte a byte (TextDecoder("latin1") es en realidad windows-1252 y altera bytes).
		let texto = "";
		for (let c = 0; c < crudo.length; c++) texto += String.fromCharCode(crudo[c]);
		const lineas = texto.split(/\r?\n/);
		let i = lineas.findIndex((l) => /^\s*\[Characters\]/i.test(l));
		if (i < 0) throw new Error("select.def sin sección [Characters]");
		// Insertar antes de "randomselect" si existe; si no, al final de la sección.
		let j = i + 1;
		while (j < lineas.length && !/^\s*\[/.test(lineas[j]) && !/^\s*randomselect\b/i.test(lineas[j])) j++;
		lineas.splice(j, 0, ...personajes.map(lineaSelect));
		const escenarios = [...new Set(personajes.map((p) => p.escenario).filter(Boolean))];
		if (escenarios.length) {
			const k = lineas.findIndex((l) => /^\s*\[ExtraStages\]/i.test(l));
			if (k >= 0) lineas.splice(k + 1, 0, ...escenarios);
		}
		const salida = lineas.join("\r\n");
		const bytes = new Uint8Array(salida.length);
		for (let c = 0; c < salida.length; c++) bytes[c] = salida.charCodeAt(c) & 0xff;
		globalThis.__fsEscribir(ruta, bytes);
	}

	window.__cargarCatalogo = async (setStatus, setProgress) => {
		let cat;
		try {
			const r = await fetch("catalogo.json", { cache: "no-cache" });
			if (!r.ok) throw new Error("HTTP " + r.status);
			cat = await r.json();
		} catch (e) {
			console.warn("catálogo: no hay catalogo.json, sigo solo con el contenido base", e);
			return;
		}
		window.__catalogo = cat;
		// Fase 5 decide aquí qué personajes bloqueados puede usar este jugador.
		const permitido = window.__personajePermitido || (() => true);
		const lista = (cat.personajes || []).filter(permitido);
		if (!lista.length) return;

		const total = lista.reduce((a, p) => a + p.tamano, 0);
		let hecho = 0, deCache = 0;
		const montados = [];
		for (const p of lista) {
			setStatus("Cargando personajes… " + p.nombre);
			try {
				// Estos valores acaban en select.def: solo rutas simples, nada que pueda colar código.
				if (![p.id, p.def, p.archivo, p.escenario].filter(Boolean).every((v) => /^\w[\w.\/-]*$/.test(v) && !v.includes(".."))) {
					throw new Error("valor inválido en el catálogo");
				}
				const { bytes, deCache: c } = await bajarConCache(p, (n) => {
					hecho += n; setProgress(Math.min(1, hecho / total));
					setStatus("Cargando personajes… " + p.nombre + " · " + fmtMB(hecho) + " / " + fmtMB(total));
				});
				if (c) deCache++;
				await globalThis.mountZipBuffer(bytes, "/ikemen");
				montados.push(p);
			} catch (e) {
				// Un paquete roto no debe tumbar el juego: se salta y se avisa.
				console.error("catálogo: no se pudo cargar " + p.id + ": " + (e && e.message || e));
			}
		}
		reescribirSelect(montados);
		console.log("catálogo: " + montados.length + "/" + lista.length + " personajes montados (" + deCache + " desde caché, " + fmtMB(total) + ")");
		window.__catalogoMontado = montados.map((p) => p.id);
	};
})();
