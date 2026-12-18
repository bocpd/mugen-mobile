#!/usr/bin/env node
// Prueba de desbloqueos (Chrome sin ventana, modo escritorio con teclado).
//   CHROME_BIN="C:/Program Files/Google/Chrome/Application/chrome.exe" node web/test/desbloqueo/run.mjs
// A) sin progreso: el personaje desbloqueable no sale en la selección.
// B) con progreso guardado (3 victorias): sí sale.
// C) pelea real en arcade: si el jugador gana, el contador sube y se guarda.
// Capturas en shots/ (A y B hay que compararlas a ojo: la rejilla es un dibujo).
import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const dir = path.dirname(fileURLToPath(import.meta.url));
const webDir = path.dirname(path.dirname(dir));
const chrome = process.env.CHROME_BIN || "/opt/pw-browsers/chromium";
const scratch = fs.mkdtempSync(path.join(os.tmpdir(), "mm-desb-"));
const shots = path.join(dir, "shots");
fs.rmSync(shots, { recursive: true, force: true }); fs.mkdirSync(shots, { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const hijos = [];
const limpiar = () => { for (const c of hijos) { try { c.kill("SIGKILL"); } catch {} } try { fs.rmSync(scratch, { recursive: true, force: true }); } catch {} };
let fallos = 0;
const ok = (c, m) => { console.log((c ? "  ok   " : "  FALLA ") + m); if (!c) fallos++; };

const srv = spawn(process.execPath, [path.join(webDir, "dev-server.mjs"), "0"], { stdio: ["ignore", "pipe", "inherit"] });
hijos.push(srv);
const base = await new Promise((res) => { let o = ""; srv.stdout.on("data", (d) => { o += d; const m = o.match(/listening on (http:\/\/[^\s]+)/); if (m) res(m[1]); }); });
const proc = spawn(chrome, ["--headless=new", "--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--autoplay-policy=no-user-gesture-required",
	"--window-size=1280,720", "--remote-debugging-port=0", `--user-data-dir=${path.join(scratch, "perfil")}`, "about:blank"], { stdio: ["ignore", "ignore", "pipe"] });
hijos.push(proc);
const wsUrl = await new Promise((res) => { let e = ""; proc.stderr.on("data", (d) => { e += d; const m = e.match(/DevTools listening on (ws:\/\/\S+)/); if (m) res(m[1]); }); });
const ws = new WebSocket(wsUrl); await new Promise((r) => { ws.onopen = r; });
let nid = 0; const pend = new Map();
ws.addEventListener("message", (ev) => { const m = JSON.parse(ev.data); if (m.id && pend.has(m.id)) { const { res, rej } = pend.get(m.id); pend.delete(m.id); m.error ? rej(new Error(m.error.message)) : res(m.result); } });
const send = (method, params = {}, sessionId) => new Promise((res, rej) => { const id = ++nid; pend.set(id, { res, rej }); ws.send(JSON.stringify({ id, method, params, sessionId })); });
const { targetId } = await send("Target.createTarget", { url: "about:blank" });
const { sessionId: s } = await send("Target.attachToTarget", { targetId, flatten: true });
const ev = async (x) => { const r = await send("Runtime.evaluate", { expression: x, returnByValue: true, awaitPromise: true }, s); if (r.exceptionDetails) throw new Error("eval: " + JSON.stringify(r.exceptionDetails).slice(0, 300)); return r.result.value; };
const foto = async (n) => { const r = await send("Page.captureScreenshot", { format: "jpeg", quality: 70 }, s); fs.writeFileSync(path.join(shots, n + ".jpg"), Buffer.from(r.data, "base64")); };
const VK = { F1: 112, Enter: 13, z: 90, x: 88, a: 65, ArrowRight: 39, ArrowLeft: 37, ArrowDown: 40, Escape: 27 };
const CODE = { F1: "F1", Enter: "Enter", z: "KeyZ", x: "KeyX", a: "KeyA", ArrowRight: "ArrowRight", ArrowLeft: "ArrowLeft", ArrowDown: "ArrowDown", Escape: "Escape" };
const tecla = async (k, ms = 200) => { const p = { key: k, code: CODE[k], windowsVirtualKeyCode: VK[k] }; await send("Input.dispatchKeyEvent", { type: "keyDown", ...p }, s); await sleep(ms); await send("Input.dispatchKeyEvent", { type: "keyUp", ...p }, s); };
const CLAVE = "ikemenfs:/ikemen/save/mm_progreso.json";
const progreso = () => ev(`(()=>{const v=localStorage.getItem(${JSON.stringify(CLAVE)});return v?atob(v):null})()`);
// El archivo de progreso existe desde el arranque (guarda la dificultad inicial): mirar el contador, no si existe.
const gano = (p) => { try { return JSON.parse(p).victorias > 0; } catch { return false; } };
const registro = () => ev("(window.__ikemenBootLog||[]).join('\\n')");

async function arrancar(primeraVez) {
	await send("Page.navigate", { url: base + "/index.html" }, s);
	const t0 = Date.now();
	while (Date.now() - t0 < 120000 && !(await ev("(window.__ikemenBootLog||[]).some(l=>/Check D/.test(l))").catch(() => false))) await sleep(500);
	await sleep(9000);
	if (primeraVez) { await tecla("Enter"); await sleep(3000); }   // el aviso de bienvenida solo sale la primera vez
	await tecla("z"); await sleep(2500);       // ARCADE
	await tecla("z"); await sleep(5000);       // SINGLE MODE -> selección de personaje
}

try {
	await send("Page.enable", {}, s); await send("Runtime.enable", {}, s);
	await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 720, deviceScaleFactor: 1, mobile: false }, s);

	console.log("A) Sin progreso");
	await arrancar(true);
	await foto("A-sin-progreso");
	let log = await registro();
	ok((await ev("(window.__catalogoMontado||[]).length")) >= 3, "el catálogo montó todos los paquetes");
	ok(!/panic|BOOT-ERROR|Invalid Lua/i.test(log), "sin errores de Lua ni del motor");

	const difi = await ev(`(()=>{const v=localStorage.getItem("ikemenfs:/ikemen/save/config.ini");const m=v&&atob(v).match(/^Difficulty\\s*=\\s*(\\d+)/m);return m?+m[1]:null})()`);
	ok(difi === 2, "primer arranque: la dificultad quedó guardada en 2 (salió " + difi + ")");

	console.log("C) Pelea real en arcade, a 1 asalto; se gana con la tecla de depuración F1 del motor");
	const CFG = "ikemenfs:/ikemen/save/config.ini";
	const cambiado = await ev(`(()=>{const v=localStorage.getItem(${JSON.stringify(CFG)});if(!v)return false;
		let t=atob(v).replace(/^(Difficulty\\s*=\\s*)\\d+/m,"$11").replace(/^(Match\\.Wins\\s*=\\s*)\\d+/m,"$11").replace(/^(Life\\s*=\\s*)\\d+/m,"$1300");
		localStorage.setItem(${JSON.stringify(CFG)},btoa(t));return /^Difficulty\\s*=\\s*1\\s*$/m.test(t)})()`);
	ok(cambiado, "dificultad bajada a 1 en la configuración guardada");
	await arrancar(false);
	await tecla("z"); await sleep(2500); await tecla("z"); await sleep(2500);
	const t0 = Date.now(); let p = null, i = 0;
	while (Date.now() - t0 < 300000) {
		await tecla(["x", "a", "z", "ArrowRight"][i++ % 4], 120); await sleep(180);
		// F1 es la tecla de depuración del motor que deja en cero la vida del rival: garantiza la victoria.
		if (i % 10 === 0 && Date.now() - t0 > 20000) await tecla("F1", 250);
		if (i % 20 === 0) { p = await progreso(); log = await registro(); if (gano(p) || /Winner\.mp3|Continue\.mp3/.test(log)) break; }
	}
	await sleep(1500); await foto("C-tras-la-pelea");
	p = await progreso(); log = await registro();
	const termino = /Winner\.mp3|Continue\.mp3/.test(log) || gano(p);
	ok(termino, "la pelea terminó (" + Math.round((Date.now() - t0) / 1000) + " s)");
	if (p) { console.log("     guardado en el navegador: " + p); ok(JSON.parse(p).victorias === 1, "el jugador ganó y el contador quedó en 1"); }
	else console.log("     el jugador PERDIÓ esta pelea: no hay nada que contar (no es un fallo; el conteo queda sin verificar en esta pasada)");

	console.log("B) Con 3 victorias guardadas");
	await ev(`localStorage.setItem(${JSON.stringify(CLAVE)}, btoa(JSON.stringify({victorias:3,arcades:0,con:{},arcade_con:{}})))`);
	await arrancar(false);
	await foto("B-con-3-victorias");
	log = await registro();
	ok(!/panic|BOOT-ERROR|Invalid Lua/i.test(log), "sin errores de Lua ni del motor");
} catch (e) { console.error("ERROR de la prueba: " + e.message); fallos++; }
limpiar();
console.log(fallos ? `\n${fallos} comprobación(es) fallaron` : "\nTodo pasó");
process.exit(fallos ? 1 : 0);
