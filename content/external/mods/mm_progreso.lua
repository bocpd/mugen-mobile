-- mm_progreso.lua -- progreso y desbloqueos de MUGEN MOBILE (versión simple).
--
-- El motor carga solo todos los .lua de external/mods/. Este módulo NO cambia
-- los scripts del motor: envuelve dos funciones suyas para enterarse de cuándo
-- gana el jugador, y guarda la cuenta en save/mm_progreso.json. En el
-- navegador, la carpeta save/ se copia sola al almacenamiento del teléfono.
--
-- Las reglas de desbloqueo NO están aquí: son datos, en el meta.json de cada
-- personaje ("condicion"). web/catalogo.js las convierte en el parámetro
-- 'unlock = mm_ok(...)' de select.def, que el motor evalúa al entrar a un modo
-- y al volver al menú principal.
--
-- Límite conocido: el progreso vive en el teléfono. Se pierde si se borran los
-- datos del navegador y quien sepa puede editarlo.

mm = mm or {}
local RUTA = 'save/mm_progreso.json'

local function cargar()
	local t = nil
	if fileExists(RUTA) then
		local ok, r = pcall(jsonDecode, RUTA)
		if ok and type(r) == 'table' then t = r end
	end
	t = t or {}
	t.victorias = tonumber(t.victorias) or 0   -- peleas ganadas contra la máquina
	t.arcades = tonumber(t.arcades) or 0       -- veces que se terminó el modo arcade
	if type(t.con) ~= 'table' then t.con = {} end              -- victorias por personaje
	if type(t.arcade_con) ~= 'table' then t.arcade_con = {} end -- arcades terminados por personaje
	return t
end

mm.p = cargar()

-- Dificultad de la máquina (1 = muy fácil, 8 = muy difícil). El motor trae 5 y
-- Fer la encontró demasiado difícil en el teléfono (2026-12-18). Se baja UNA
-- sola vez por teléfono; después manda lo que el jugador elija en Opciones.
local DIFICULTAD_INICIAL = 2
if tonumber(mm.p.dificultad_puesta) ~= DIFICULTAD_INICIAL then
	local ok, err = pcall(function()
		modifyGameOption('Options.Difficulty', DIFICULTAD_INICIAL)
		saveGameOption(getCommandLineValue('-config'))
	end)
	if ok then
		mm.p.dificultad_puesta = DIFICULTAD_INICIAL
		pcall(jsonEncode, mm.p, RUTA)
		print('mm_progreso: dificultad inicial = ' .. DIFICULTAD_INICIAL)
	else
		print('mm_progreso: no se pudo bajar la dificultad: ' .. tostring(err))
	end
end

local function guardar()
	local ok, err = pcall(jsonEncode, mm.p, RUTA)
	if not ok then print('mm_progreso: no se pudo guardar: ' .. tostring(err)) end
end

-- id del personaje que lleva el jugador 1 (la carpeta: "kfm720/kfm720.def" -> "kfm720")
local function idJugador()
	local ok, id = pcall(function()
		local d = start.f_getCharData(start.p[1].t_selected[1].ref)
		return tostring(d.char):lower():match('^([^/\\]+)')
	end)
	if ok then return id end
	return nil
end

-- Modos donde ganar no cuenta: contra otra persona, práctica, o sin jugar.
local function modoCuenta(modo)
	modo = (modo or ''):lower()
	for _, p in ipairs({'versus', 'training', 'watch', 'demo', 'netplay', 'randomtest'}) do
		if modo:find(p, 1, true) then return false end
	end
	return modo ~= ''
end

-- 1) Cada pelea terminada.
local f_game = start.f_game
start.f_game = function(...)
	local r = f_game(...)
	pcall(function()
		if getWinnerTeam() == 1 and modoCuenta(gameMode()) then
			mm.p.victorias = mm.p.victorias + 1
			local id = idJugador()
			if id then mm.p.con[id] = (tonumber(mm.p.con[id]) or 0) + 1 end
			guardar()
			print('mm_progreso: victorias=' .. mm.p.victorias)
		end
	end)
	return r
end

-- 2) Modo arcade terminado (el motor llama a computeRanking al acabar un modo).
local f_ranking = computeRanking
computeRanking = function(modo, ...)
	local cleared, place = f_ranking(modo, ...)
	pcall(function()
		if cleared and modo == 'arcade' then
			mm.p.arcades = mm.p.arcades + 1
			local id = idJugador()
			if id then mm.p.arcade_con[id] = (tonumber(mm.p.arcade_con[id]) or 0) + 1 end
			guardar()
			print('mm_progreso: arcades=' .. mm.p.arcades)
		end
	end)
	return cleared, place
end

-- Condiciones que entiende meta.json:
--   victorias N            ganar N peleas contra la máquina
--   victorias_con ID N     ganar N peleas usando el personaje ID
--   arcade [N]             terminar el modo arcade (N veces; 1 si no se dice)
--   arcade_con ID          terminar el modo arcade usando el personaje ID
function mm_ok(tipo, a, b)
	local p = mm.p
	if tipo == 'victorias' then return p.victorias >= (tonumber(a) or 1) end
	if tipo == 'victorias_con' then return (tonumber(p.con[tostring(a):lower()]) or 0) >= (tonumber(b) or 1) end
	if tipo == 'arcade' then return p.arcades >= (tonumber(a) or 1) end
	if tipo == 'arcade_con' then return (tonumber(p.arcade_con[tostring(a):lower()]) or 0) >= (tonumber(b) or 1) end
	print('mm_progreso: condición desconocida: ' .. tostring(tipo))
	return false
end
