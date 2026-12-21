-- Horloge simulée : le temps n'avance que quand le bac à sable le décide (aucune vraie attente).
-- Chaque fil (coroutine) appartient à un contexte : le serveur ou un client (un joueur).
return function(B)
	local R = B.rapport
	local H = { maintenant = 0, hz = B.reglages.hz or 60, frame = 0 }
	B.horloge = H
	local tas = {}
	local seq = 0
	local ctxDe = setmetatable({}, { __mode = "k" })
	local scriptDe = setmetatable({}, { __mode = "k" })
	local annules = setmetatable({}, { __mode = "k" })
	H.ctxDe, H.scriptDe = ctxDe, scriptDe
	H.scriptsMorts = setmetatable({}, { __mode = "k" })

	local function avant(a, b)
		if a.t ~= b.t then
			return a.t < b.t
		end
		return a.s < b.s
	end
	local function pousser(e)
		table.insert(tas, e)
		local i = #tas
		while i > 1 do
			local p = i // 2
			if avant(tas[i], tas[p]) then
				tas[i], tas[p] = tas[p], tas[i]
				i = p
			else
				break
			end
		end
	end
	local function sortir()
		local n = #tas
		if n == 0 then
			return nil
		end
		local haut = tas[1]
		tas[1] = tas[n]
		tas[n] = nil
		n -= 1
		local i = 1
		while true do
			local g, d, m = i * 2, i * 2 + 1, i
			if g <= n and avant(tas[g], tas[m]) then
				m = g
			end
			if d <= n and avant(tas[d], tas[m]) then
				m = d
			end
			if m == i then
				break
			end
			tas[i], tas[m] = tas[m], tas[i]
			i = m
		end
		return haut
	end
	function H.enAttente()
		return #tas
	end

	function H.planifier(t, co, ...)
		seq += 1
		pousser({ t = t, s = seq, co = co, args = table.pack(...) })
	end

	function H.ctx()
		local co = coroutine.running()
		return ctxDe[co] or B.ctxServeur
	end
	function H.scriptCourant()
		return scriptDe[coroutine.running()]
	end

	-- événements différés (comportement par défaut de Roblox : SignalBehavior = Deferred)
	local differes = {}
	local profondeur = 0
	local enVidage = false
	function H.differer(f)
		table.insert(differes, f)
	end
	function H.vider()
		if enVidage then
			return
		end
		enVidage = true
		local n = 0
		local i = 1
		while i <= #differes do
			local f = differes[i]
			differes[i] = false
			i += 1
			f()
			n += 1
			if n > 200000 then
				R.avertir("Plus de 200 000 événements différés d'affilée : boucle d'événements infinie ?", "")
				break
			end
		end
		table.clear(differes)
		enVidage = false
	end
	function H.reprendre(co, ...)
		if annules[co] or coroutine.status(co) ~= "suspended" then
			return
		end
		local s = scriptDe[co]
		if s and H.scriptsMorts[s] then
			return
		end
		profondeur += 1
		local ok, err = coroutine.resume(co, ...)
		profondeur -= 1
		if profondeur == 0 and #differes > 0 then
			H.vider()
		end
		if not ok then
			local ctx = ctxDe[co]
			local nom = (ctx and ctx.nom or "serveur")
			if s then
				nom ..= " · " .. B.nomComplet(s)
			end
			R.erreur(nom, err, debug.traceback(co))
		end
	end

	-- lance une fonction dans un nouveau fil, dans le contexte donné (ou celui du fil courant)
	function H.lancer(f, ctx, script, ...)
		local co = coroutine.create(f)
		ctxDe[co] = ctx or H.ctx()
		scriptDe[co] = script or H.scriptCourant()
		H.reprendre(co, ...)
		return co
	end
	function H.adopter(co)
		if not ctxDe[co] then
			ctxDe[co] = H.ctx()
			scriptDe[co] = H.scriptCourant()
		end
		return co
	end

	local function pasMin()
		return 1 / H.hz
	end

	-- bibliothèque task
	local task = {}
	function task.spawn(f, ...)
		if type(f) == "thread" then
			H.adopter(f)
			H.reprendre(f, ...)
			return f
		end
		return H.lancer(f, nil, nil, ...)
	end
	function task.defer(f, ...)
		local co = type(f) == "thread" and H.adopter(f) or H.adopter(coroutine.create(f))
		H.planifier(H.maintenant, co, ...)
		return co
	end
	function task.delay(t, f, ...)
		local co = type(f) == "thread" and H.adopter(f) or H.adopter(coroutine.create(f))
		H.planifier(H.maintenant + math.max(tonumber(t) or 0, 0), co, ...)
		return co
	end
	function task.wait(t)
		local co = coroutine.running()
		local debut = H.maintenant
		H.planifier(H.maintenant + math.max(tonumber(t) or 0, pasMin()), co)
		coroutine.yield()
		return H.maintenant - debut
	end
	function task.cancel(co)
		annules[co] = true
		pcall(coroutine.close, co)
	end
	function task.synchronize() end
	function task.desynchronize() end
	H.task = task

	-- anciennes fonctions Roblox
	function H.wait(t)
		local d = task.wait(math.max(tonumber(t) or 0, 0.03))
		return d, H.maintenant
	end
	function H.spawn(f)
		task.delay(0, function()
			f(H.maintenant, H.maintenant)
		end)
	end
	function H.delay(t, f)
		task.delay(t, function()
			f(H.maintenant, H.maintenant)
		end)
	end

	-- attendre depuis un scénario ou le moteur
	function H.attendre(d)
		return task.wait(d)
	end

	-- fait avancer le temps jusqu'à tFin en traitant fils en attente et images (frames)
	H.prochaineImage = 1 / H.hz
	function H.avancerJusqua(tFin)
		while true do
			local e = tas[1]
			local img = H.prochaineImage
			if e and e.t <= img and e.t <= tFin then
				sortir()
				if e.t > H.maintenant then
					H.maintenant = e.t
				end
				H.reprendre(e.co, table.unpack(e.args, 1, e.args.n))
			elseif img <= tFin then
				H.maintenant = img
				H.frame += 1
				H.prochaineImage = (H.frame + 1) / H.hz
				B.etapeImage(1 / H.hz)
				H.vider()
			else
				if tFin > H.maintenant then
					H.maintenant = tFin
				end
				break
			end
		end
	end
	return H
end
