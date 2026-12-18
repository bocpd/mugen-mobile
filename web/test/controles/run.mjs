#!/usr/bin/env node
// Prueba de los controles táctiles de MUGEN MOBILE en un Chrome sin ventana
// que se hace pasar por un teléfono en horizontal (844x390, táctil).
//
//   CHROME_BIN="C:/Program Files/Google/Chrome/Application/chrome.exe" node web/test/controles/run.mjs
//
// Comprueba: pantalla "toca para empezar", reparto de direcciones de la
// palanca, cuarto de círculo + botón (secuencia de teclas), multitáctil,
// aviso de girar en vertical, y que el motor real recibe los toques (navega
// del título a una pelea y hace un especial). Capturas en shots/.
import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const dir = path.dirname(fileURLToPath(import.meta.url));
const webDir = path.dirname(path.dirname(dir));
const chrome = process.env.CHROME_BIN || "/opt/pw-browsers/chromium";
const scratch = fs.mkdtempSync(path.join(os.tmpdir(), "mm-ctl-"));
const shots = path.join(dir, "shots");
fs.rmSync(shots, { recursive: true, force: true });
fs.mkdirSync(shots, { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const hijos = [];
const limpiar = () => { for (const c of hijos) { try { c.kill("SIGKILL"); } catch {} } try { fs.rmSync(scratch, { recursive: true, force: true }); } catch {} };
let fallos = 0;
const ok = (cond, msg) => { console.log((cond ? "  ok   " : "  FALLA ") + msg); if (!cond) fallos++; };

async function servidor() {
	const srv = spawn(process.execPath, [path.join(webDir, "dev-server.mjs"), "0"], { stdio: ["ignore", "pipe", "inherit"] });
	hijos.push(srv);
	let out = "";
	return await new Promise((res, rej) => {
		const t = setTimeout(() => rej(new Error("el servidor no arrancó")), 10000);
		srv.stdout.on("data", (d) => { out += d; const m = out.match(/listening on (http:\/\/[^\s]+)/); if (m) { clearTimeout(t); res(m[1]); } });
	});
}
async function navegador() {
	const proc = spawn(chrome, ["--headless=new", "--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
		"--autoplay-policy=no-user-gesture-required", "--window-size=844,390", "--remote-debugging-port=0",
		`--user-data-dir=${path.join(scratch, "perfil")}`, "about:blank"], { stdio: ["ignore", "ignore", "pipe"] });
	hijos.push(proc);
	let err = "";
	return await new Promise((res, rej) => {
		const t = setTimeout(() => rej(new Error("Chrome no arrancó: " + err)), 20000);
		proc.stderr.on("data", (d) => { err += d; const m = err.match(/DevTools listening on (ws:\/\/\S+)/); if (m) { clearTimeout(t); res(m[1]); } });
	});
}
class CDP {
	constructor(ws) {
		this.ws = ws; this.id = 0; this.p = new Map();
		ws.addEventListener("message", (ev) => {
			const m = JSON.parse(ev.data);
			if (m.id !== undefined && this.p.has(m.id)) { const { res, rej } = this.p.get(m.id); this.p.delete(m.id); m.error ? rej(new Error(m.error.message)) : res(m.result); }
			else if (m.method === "Runtime.exceptionThrown") console.error("[error de página] " + (m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text));
		});
	}
	static async conectar(url) { const ws = new WebSocket(url); await new Promise((r, j) => { ws.onopen = r; ws.onerror = () => j(new Error("ws")); }); return new CDP(ws); }
	send(method, params = {}, sessionId) { const id = ++this.id; this.ws.send(JSON.stringify({ id, method, params, sessionId })); return new Promise((res, rej) => this.p.set(id, { res, rej })); }
}

const base = process.env.BASE_URL || (await servidor());
const cdp = await CDP.conectar(await navegador());
const { targetId } = await cdp.send("Target.createTarget", { url: "about:blank" });
const { sessionId: s } = await cdp.send("Target.attachToTarget", { targetId, flatten: true });
const ev = async (expr) => { const r = await cdp.send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true }, s); if (r.exceptionDetails) throw new Error("eval: " + JSON.stringify(r.exceptionDetails).slice(0, 400)); return r.result.value; };
const foto = async (n) => { const r = await cdp.send("Page.captureScreenshot", { format: "png" }, s); fs.writeFileSync(path.join(shots, n + ".png"), Buffer.from(r.data, "base64")); };
const pantalla = (w, h) => cdp.send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 2, mobile: true, screenOrientation: w > h ? { type: "landscapePrimary", angle: 90 } : { type: "portraitPrimary", angle: 0 } }, s);
const toque = (type, pts) => cdp.send("Input.dispatchTouchEvent", { type, touchPoints: pts.map(([x, y, id]) => ({ x, y, id, radiusX: 8, radiusY: 8, force: 1 })) }, s);
const centro = (sel) => ev(`(()=>{const r=document.querySelector(${JSON.stringify(sel)}).getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2,r.width]})()`);
const sonda = () => ev("window.__sonda.splice(0).join(' ')");

await cdp.send("Page.enable", {}, s);
await cdp.send("Runtime.enable", {}, s);
await pantalla(844, 390);
await cdp.send("Emulation.setTouchEmulationEnabled", { enabled: true, maxTouchPoints: 5 }, s);
await cdp.send("Page.addScriptToEvaluateOnNewDocument", { source: "window.__sonda=[];addEventListener('keydown',e=>__sonda.push('+'+e.code));addEventListener('keyup',e=>__sonda.push('-'+e.code));" }, s);
await cdp.send("Page.navigate", { url: base + "/index.html" }, s);

try {
	console.log("1. Pantalla «toca para empezar»");
	let t0 = Date.now(), puerta = false;
	while (Date.now() - t0 < 90000 && !(puerta = await ev("!!document.querySelector('#mm-toque.mm-visible')"))) await sleep(500);
	ok(puerta, "aparece al terminar la carga (" + Math.round((Date.now() - t0) / 1000) + " s)");
	ok(!(await ev("(window.__ikemenBootLog||[]).some(l=>/Check A/.test(l))")), "el motor NO arrancó antes del toque");
	await foto("1-toca-para-empezar");
	await toque("touchStart", [[422, 195, 0]]); await toque("touchEnd", []);
	await sleep(500);
	ok(!(await ev("!!document.querySelector('#mm-toque.mm-visible')")), "desaparece al tocar");
	t0 = Date.now(); let arrancado = false;
	while (Date.now() - t0 < 90000 && !(arrancado = await ev("(window.__ikemenBootLog||[]).some(l=>/Check D/.test(l))"))) await sleep(500);
	ok(arrancado, "el motor arranca después del toque");
	ok((await ev("window.__mmAudioCtx ? window.__mmAudioCtx.state : 'no existe'")) === "running", "el audio creado en el toque está activo");
	ok(!/could not create AudioContext|audio disabled/.test(await ev("(window.__ikemenBootLog||[]).join('\\n')")), "el motor aceptó ese audio");
	await ev("window.__ikemenTouch.listo");
	ok(await ev("window.__ikemenTouch.isVisible()"), "los controles se ven en pantalla táctil");

	console.log("2. Reparto de direcciones de la palanca (radio 100)");
	const dirs = await ev(`(()=>{const d=window.__ikemenTouch.direccion;const at=(g,r=80)=>d(Math.cos(g*Math.PI/180)*r,-Math.sin(g*Math.PI/180)*r,100);
		return {centro:d(5,5,100), der:at(0), arrDer:at(45), arr:at(90), arrIzq:at(135), izq:at(180), abjIzq:at(225), abj:at(270), abjDer:at(315), borde20:at(20), borde25:at(25)}})()`);
	const esperado = { centro: 0, der: 8, arrDer: 9, arr: 1, arrIzq: 5, izq: 4, abjIzq: 6, abj: 2, abjDer: 10, borde20: 8, borde25: 9 };
	for (const k of Object.keys(esperado)) ok(dirs[k] === esperado[k], `${k} = ${dirs[k]} (esperado ${esperado[k]})`);

	const [px, py, pw] = await centro(".itc-dpad");
	const R = pw / 2 * 0.8;
	const [ax, ay] = await centro('.itc-btn[data-code="KeyZ"]');
	const [bx, by] = await centro('.itc-btn[data-code="KeyX"]');
	console.log("2b. El motor real recibe los toques: del título a una pelea");
	const pulsar = async (sel, ms = 220) => { const [x, y] = await centro(sel); await toque("touchStart", [[x, y, 5]]); await sleep(ms); await toque("touchEnd", []); await sleep(250); };
	await sleep(6000);
	await pulsar('.itc-pill[data-code="Enter"]'); await sleep(2500);   // cierra el aviso de bienvenida
	await foto("4-menu");
	for (let i = 0; i < 24; i++) { await pulsar('.itc-btn[data-code="KeyZ"]'); await sleep(1800); } // Arcade, personaje, etc.
	await sleep(12000);
	await foto("5-pelea");
	// Cuarto de círculo adelante + X (puño): especial de Kung Fu Man.
	const [xx, xy] = await centro('.itc-btn[data-code="KeyA"]');
	for (let intento = 0; intento < 3; intento++) {
		await toque("touchStart", [[px, py + R, 1]]); await sleep(60);
		for (let g = 270; g <= 360; g += 15) { await toque("touchMove", [[px + Math.cos(g * Math.PI / 180) * R, py - Math.sin(g * Math.PI / 180) * R, 1]]); await sleep(40); }
		await toque("touchStart", [[px + R, py, 1], [xx, xy, 2]]); await sleep(120);
		await toque("touchEnd", []);
		await sleep(350);
		await foto("6-especial-intento" + (intento + 1));
		await sleep(1500);
	}
	const log = await ev("(window.__ikemenBootLog||[]).join('\\n')");
	ok(/Versus\.mp3|kfm720\.cns/.test(log), "el motor llegó a cargar la pelea (según su registro)");
	ok(!/BOOT-ERROR|panic|Engine exited/.test(log), "sin errores fatales del motor");
	console.log("3. Cuarto de círculo (abajo → abajo-adelante → adelante) + botón A");
	await sonda();
	await toque("touchStart", [[px, py + R, 1]]);
	for (let g = 270; g <= 360; g += 10) { await toque("touchMove", [[px + Math.cos(g * Math.PI / 180) * R, py - Math.sin(g * Math.PI / 180) * R, 1]]); await sleep(16); }
	await toque("touchStart", [[px + R, py, 1], [ax, ay, 2]]);
	const sec = await sonda();
	console.log("     teclas: " + sec);
	ok(sec === "+ArrowDown +ArrowRight -ArrowDown +KeyZ", "secuencia exacta abajo, abajo+derecha, derecha, A");

	console.log("4. Multitáctil: palanca + dos botones a la vez");
	await toque("touchStart", [[px + R, py, 1], [ax, ay, 2], [bx, by, 3]]);
	const estado = (await ev("window.__ikemenTouch.state().sort().join(',')"));
	ok(estado === "ArrowRight,KeyX,KeyZ", "mantenidos a la vez: " + estado);
	await foto("2-controles-pulsados");
	// CDP no deja soltar solo algunos dedos, así que el "touchend" de los dos botones se fabrica en la página.
	await ev(`(()=>{const t=(id)=>new Touch({identifier:id,target:document.body,clientX:0,clientY:0});
		window.dispatchEvent(new TouchEvent("touchend",{changedTouches:[t(2),t(3)],touches:[t(1)],bubbles:true}));})()`);
	{ const e2 = await ev("window.__ikemenTouch.state().join(',')"); ok(e2 === "ArrowRight", "soltar los botones no suelta la palanca (quedó: " + e2 + ")"); }
	await toque("touchEnd", []);
	ok((await ev("window.__ikemenTouch.state().length")) === 0, "al soltar todo no queda ninguna tecla pegada");

	console.log("5. El pulgar puede salirse del dibujo sin soltar la palanca");
	await sonda();
	await toque("touchStart", [[px, py - R, 1]]);
	await toque("touchMove", [[px, py - pw * 1.2, 1]]);
	ok((await ev("window.__ikemenTouch.state().join(',')")) === "ArrowUp", "sigue marcando arriba fuera del círculo");
	await toque("touchEnd", []);

	console.log("5b. La palanca sigue viva después de una interrupción con el pulgar encima");
	await toque("touchStart", [[px + R, py, 1]]);
	await ev("window.dispatchEvent(new Event('blur'))");   // p. ej. baja el centro de notificaciones
	ok((await ev("window.__ikemenTouch.state().length")) === 0, "la interrupción suelta todas las teclas");
	await toque("touchEnd", []);
	await toque("touchStart", [[px - R, py, 1]]);
	ok((await ev("window.__ikemenTouch.state().join(',')")) === "ArrowLeft", "un toque nuevo vuelve a mover la palanca");
	await toque("touchEnd", []);

	console.log("6. Aviso de girar en vertical");
	await pantalla(390, 844); await sleep(400);
	ok(await ev("getComputedStyle(document.getElementById('mm-girar')).display==='flex'"), "se muestra en vertical");
	await foto("3-vertical-gira-el-telefono");
	await pantalla(844, 390); await sleep(400);
	ok(await ev("getComputedStyle(document.getElementById('mm-girar')).display==='none'"), "se quita en horizontal");

	console.log("7. Teclado real esconde los controles; tocar los devuelve");
	await cdp.send("Input.dispatchKeyEvent", { type: "keyDown", code: "ShiftLeft", key: "Shift" }, s);
	await cdp.send("Input.dispatchKeyEvent", { type: "keyUp", code: "ShiftLeft", key: "Shift" }, s);
	ok(!(await ev("window.__ikemenTouch.isVisible()")), "se esconden con una tecla real");
	await toque("touchStart", [[422, 60, 9]]); await toque("touchEnd", []);
	ok(await ev("window.__ikemenTouch.isVisible()"), "vuelven al tocar la pantalla");

} catch (e) {
	console.error("ERROR de la prueba: " + e.message); fallos++;
}
limpiar();
console.log(fallos ? `\n${fallos} comprobación(es) fallaron` : "\nTodo pasó");
process.exit(fallos ? 1 : 0);
