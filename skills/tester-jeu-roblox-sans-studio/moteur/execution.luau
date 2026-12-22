-- Exécution des scripts : un environnement par script, require par contexte, démarrage automatique.
local roblox = require("@lune/roblox")
local luau = require("@lune/luau")
return function(B)
	local A, R, H = B.api, B.rapport, B.horloge
	local DATA, TYPES = B.DATA, B.TYPES
	local X = {}
	B.execution = X
	X.scriptsLances = 0
	X.parScript = {}

	B.contextes = {}
	local function nouveauContexte(nom, client, joueur)
		local ctx = { nom = nom, client = client, joueur = joueur, G = {}, shared = {}, modules = {}, enCours = {}, lances = {} }
		table.insert(B.contextes, ctx)
		return ctx
	end
	B.ctxServeur = nouveauContexte("serveur", false)
	function B.nouveauContexteClient(joueur)
		return nouveauContexte("client " .. DATA[joueur].props.Name, true, joueur)
	end

	------------------------------------------------------------------ services
	B.services = {}
	function B.service(nom, niveau)
		local s = B.services[nom]
		if s then
			return s
		end
		if not A.existe(nom) or not A.estService(nom) then
			error(string.format("'%s' is not a valid Service name", tostring(nom)), (niveau or 1) + 1)
		end
		s = B.creer(nom)
		B.services[nom] = s
		B.definirParent(s, B.game)
		return s
	end

	------------------------------------------------------------------ environnement des scripts
	local standard = {
		"assert", "error", "getmetatable", "ipairs", "next", "pairs", "pcall", "rawequal", "rawget", "rawlen", "rawset",
		"select", "setmetatable", "tonumber", "tostring", "type", "unpack", "xpcall", "gcinfo", "newproxy",
		"math", "string", "table", "bit32", "utf8", "buffer", "vector",
	}
	local base = {}
	for _, n in standard do
		base[n] = (_G :: any)[n]
	end
	-- getfenv/setfenv ne sont pas utiles ici
	base.getfenv = function()
		return {}
	end
	base.setfenv = function() end

	local function typeof_(v)
		local t = TYPES[v]
		if t then
			return t
		end
		return typeof(v)
	end
	X.typeof = typeof_

	local crCreate, crWrap = coroutine.create, coroutine.wrap
	local coroutineEnv = table.clone(coroutine)
	coroutineEnv.create = function(f)
		local co = crCreate(f)
		H.adopter(co)
		return co
	end
	coroutineEnv.wrap = function(f)
		local co = coroutineEnv.create(f)
		return function(...)
			local r = table.pack(coroutine.resume(co, ...))
			if not r[1] then
				error(r[2], 2)
			end
			return table.unpack(r, 2, r.n)
		end
	end

	local debutReel = os.time()
	B.debutReel = debutReel
	local osEnv = {
		time = function(t)
			if t then
				return os.time(t)
			end
			return math.floor(debutReel + H.maintenant)
		end,
		clock = function()
			return H.maintenant
		end,
		date = function(f, t)
			return os.date(f, t or math.floor(debutReel + H.maintenant))
		end,
		difftime = os.difftime,
	}
	local debugEnv = {
		traceback = debug.traceback,
		info = debug.info,
		profilebegin = function() end,
		profileend = function() end,
		setmemorycategory = function() end,
		resetmemorycategory = function() end,
		dumpcodesize = function() end,
	}

	local types = B.typesExtra
	local communs = {
		Vector3 = roblox.Vector3, Vector2 = roblox.Vector2, Vector3int16 = roblox.Vector3int16, Vector2int16 = roblox.Vector2int16,
		CFrame = roblox.CFrame, Color3 = roblox.Color3, BrickColor = roblox.BrickColor, UDim = roblox.UDim, UDim2 = roblox.UDim2,
		Rect = roblox.Rect, Ray = roblox.Ray, NumberRange = roblox.NumberRange, NumberSequence = roblox.NumberSequence,
		NumberSequenceKeypoint = roblox.NumberSequenceKeypoint, ColorSequence = roblox.ColorSequence,
		ColorSequenceKeypoint = roblox.ColorSequenceKeypoint, PhysicalProperties = roblox.PhysicalProperties,
		Region3 = roblox.Region3, Region3int16 = roblox.Region3int16, Faces = roblox.Faces, Axes = roblox.Axes, Font = roblox.Font,
		Enum = B.Enum,
		Content = setmetatable({
			fromObject = function(o)
				return B.objet("Content", { SourceType = B.Enum.ContentSourceType.Object, Object = o, Uri = nil })
			end,
		}, { __index = roblox.Content }),
		TweenInfo = types.TweenInfo, RaycastParams = types.RaycastParams, OverlapParams = types.OverlapParams, Random = types.Random,
		DateTime = types.DateTime, Instance = types.Instance, PathWaypoint = types.PathWaypoint,
		task = H.task, wait = H.wait, spawn = H.spawn, delay = H.delay, Delay = H.delay, Spawn = H.spawn, Wait = H.wait,
		tick = function()
			return debutReel + H.maintenant
		end,
		time = function()
			return H.maintenant
		end,
		elapsedTime = function()
			return H.maintenant
		end,
		ElapsedTime = function()
			return H.maintenant
		end,
		typeof = typeof_,
		coroutine = coroutineEnv,
		os = osEnv,
		debug = debugEnv,
		settings = function()
			return setmetatable({}, { __index = function() return setmetatable({}, { __index = function() return 1 end, __newindex = function() end }) end })
		end,
		UserSettings = function()
			return setmetatable({}, {
				__index = function(_, k)
					if k == "GetService" then
						return function()
							return setmetatable({}, { __index = function() return Enum and 1 end, __newindex = function() end })
						end
					end
					return nil
				end,
			})
		end,
		version = function()
			return "0.700.0.0"
		end,
		printidentity = function() end,
		stats = function()
			return B.service("Stats")
		end,
		PluginManager = function()
			return nil
		end,
	}
	local Enum = B.Enum

	local function texte(...)
		local n = select("#", ...)
		local t = {}
		for i = 1, n do
			local v = select(i, ...)
			t[i] = tostring(v)
		end
		return table.concat(t, " ")
	end

	local function nouvelEnvironnement(script, ctx)
		local env = {}
		for k, v in base do
			env[k] = v
		end
		for k, v in communs do
			env[k] = v
		end
		env.script = script
		env.game = B.game
		env.Game = B.game
		env.workspace = B.workspace
		env.Workspace = B.workspace
		env.shared = ctx.shared
		env._G = ctx.G
		env.print = function(...)
			R.prints += 1
			local ligne = texte(...)
			if B.reglages.bavard or B.reglages.prints then
				print(string.format("    [%s] %s", ctx.nom, ligne))
			end
			if #R.journal < 5000 and B.reglages.garderPrints then
				R.journaliser(ctx.nom .. " print: " .. ligne)
			end
		end
		env.warn = function(...)
			R.avertir(texte(...), (script and B.nomComplet(script) or "") .. " [" .. ctx.nom .. "]")
		end
		env.require = function(m)
			return X.require(m, ctx)
		end
		return env
	end

	------------------------------------------------------------------ compilation (mise en cache par texte source)
	local cacheCompil = {}
	local function compiler(source, nom)
		local c = cacheCompil[source]
		if c ~= nil then
			return c, nil
		end
		local ok, octets = pcall(luau.compile, source)
		if not ok then
			return nil, octets
		end
		cacheCompil[source] = octets
		return octets, nil
	end
	local function charger(script, ctx)
		local d = DATA[script]
		local source = d.props.Source or d.source or ""
		local nom = B.nomComplet(script)
		local octets, err = compiler(source, nom)
		if not octets then
			return nil, err
		end
		local ok, f = pcall(luau.load, octets, { debugName = nom, environment = nouvelEnvironnement(script, ctx) })
		if not ok then
			return nil, f
		end
		return f, nil
	end

	------------------------------------------------------------------ require
	function X.require(m, ctx)
		if type(m) == "number" then
			R.nonSimule("require", "require", "module par numéro d'asset (" .. tostring(m) .. ")", B.ouSuisJe())
			error("require(assetId) n'est pas simulé (asset " .. tostring(m) .. ")", 2)
		end
		if type(m) == "string" then
			R.nonSimule("require", "require", "require par chemin texte", B.ouSuisJe())
			error("require par chemin texte non simulé : " .. m, 2)
		end
		if TYPES[m] ~= "Instance" or DATA[m].classe ~= "ModuleScript" then
			error("Attempted to call require with invalid argument(s).", 2)
		end
		local cache = ctx.modules
		local r = cache[m]
		if r then
			if r.erreur then
				error("Requested module experienced an error while loading", 2)
			end
			return r.valeur
		end
		if ctx.enCours[m] then
			error("Requested module was required recursively", 2)
		end
		ctx.enCours[m] = true
		local f, err = charger(m, ctx)
		if not f then
			ctx.enCours[m] = nil
			cache[m] = { erreur = true }
			R.erreur(ctx.nom .. " · " .. B.nomComplet(m), err, "")
			error("Requested module experienced an error while loading", 2)
		end
		local res = table.pack(pcall(f))
		ctx.enCours[m] = nil
		if not res[1] then
			cache[m] = { erreur = true }
			R.erreur(ctx.nom .. " · " .. B.nomComplet(m), res[2], debug.traceback())
			error("Requested module experienced an error while loading", 2)
		end
		if res.n ~= 2 then
			cache[m] = { erreur = true }
			R.erreur(ctx.nom .. " · " .. B.nomComplet(m), "Module code did not return exactly one value", "")
			error("Module code did not return exactly one value", 2)
		end
		cache[m] = { valeur = res[2] }
		return res[2]
	end

	------------------------------------------------------------------ lancement des scripts
	function X.lancerScript(script, ctx)
		local d = DATA[script]
		local cle = script
		if ctx.lances[cle] then
			return
		end
		ctx.lances[cle] = true
		local f, err = charger(script, ctx)
		X.scriptsLances += 1
		local nom = B.nomComplet(script)
		X.parScript[nom] = ctx.nom
		if not f then
			R.erreur(ctx.nom .. " · " .. nom, err, "")
			return
		end
		H.lancer(f, ctx, script)
	end

	local function actif(d)
		if d.props.Disabled == true then
			return false
		end
		if d.props.Enabled == false then
			return false
		end
		return true
	end
	local function contexteRunContext(d)
		local rc = d.props.RunContext
		if rc == Enum.RunContext.Client then
			return "client"
		elseif rc == Enum.RunContext.Server then
			return "serveur"
		end
		return nil
	end
	-- à quel contexte appartient un script placé à cet endroit ?
	local function joueurProprio(i)
		local p = DATA[i].parent
		local precedent = i
		while p do
			local dp = DATA[p]
			if dp.classe == "Player" then
				local nomEnfant = DATA[precedent].classe
				if nomEnfant == "PlayerGui" or nomEnfant == "Backpack" or nomEnfant == "PlayerScripts" then
					return p
				end
				return nil
			end
			if dp.classe == "Model" and B.workspace then
				for _, j in B.listeJoueurs() do
					if DATA[j].props.Character == p then
						return j
					end
				end
			end
			precedent = p
			p = dp.parent
		end
		return nil
	end
	local function dansService(i, nomService)
		local s = B.services[nomService]
		return s and B.estDescendantDe(i, s)
	end
	function X.examiner(i)
		local d = DATA[i]
		if not d or d.detruit then
			return
		end
		local classe = d.classe
		if classe ~= "Script" and classe ~= "LocalScript" then
			return
		end
		if not actif(d) then
			return
		end
		if dansService(i, "StarterPlayer") or dansService(i, "StarterGui") or dansService(i, "StarterPack") or dansService(i, "ServerStorage") then
			return
		end
		if classe == "Script" then
			local rc = contexteRunContext(d)
			if rc == "client" then
				for _, ctx in B.contextes do
					if ctx.client and not ctx.parti and (dansService(i, "Workspace") or dansService(i, "ReplicatedStorage") or dansService(i, "ReplicatedFirst")) then
						X.lancerScript(i, ctx)
					end
				end
				return
			end
			if rc == "serveur" or dansService(i, "Workspace") or dansService(i, "ServerScriptService") then
				if rc == "serveur" or not dansService(i, "ReplicatedStorage") then
					X.lancerScript(i, B.ctxServeur)
				end
			end
			return
		end
		-- LocalScript
		local j = joueurProprio(i)
		if j then
			local ctx = DATA[j].ctx
			if ctx and not ctx.parti then
				X.lancerScript(i, ctx)
			end
		elseif dansService(i, "ReplicatedFirst") then
			for _, ctx in B.contextes do
				if ctx.client and not ctx.parti then
					X.lancerScript(i, ctx)
				end
			end
		end
	end
	function X.examinerArbre(i)
		X.examiner(i)
		for _, e in DATA[i].enfants do
			X.examinerArbre(e)
		end
	end
	-- un script qui arrive dans le jeu (cloné, déplacé) démarre tout seul
	table.insert(B.surEntreeMonde, function(i)
		if X.actif then
			X.examinerArbre(i)
		end
	end)
	local ancien = B.surReparentage
	B.surReparentage = function(i, a, n)
		if ancien then
			ancien(i, a, n)
		end
		if X.actif and n and B.dansJeu(i) then
			X.examinerArbre(i)
		end
	end
	-- un script détruit s'arrête
	for _, c in { "Script", "LocalScript" } do
		B.surCreation[c] = function(inst, d)
			d.surDestruction = function()
				H.scriptsMorts[inst] = true
			end
		end
	end

	function X.demarrerServeur()
		X.actif = true
		local ordre = { "Workspace", "ServerScriptService" }
		for _, n in ordre do
			local s = B.services[n]
			if s then
				X.examinerArbre(s)
			end
		end
		for _, n in { "ReplicatedStorage", "ReplicatedFirst", "Lighting", "SoundService", "Teams" } do
			local s = B.services[n]
			if s then
				X.examinerArbre(s)
			end
		end
	end
	function B.demarrerClient(ctx)
		local rf = B.services.ReplicatedFirst
		if rf then
			X.examinerArbre(rf)
		end
		for _, n in { "Workspace", "ReplicatedStorage" } do
			local s = B.services[n]
			if s then
				X.examinerArbre(s)
			end
		end
	end
	function B.arreterContexte(ctx)
		for s in ctx.lances do
			if DATA[s] and not DATA[s].detruit and joueurProprio(s) == ctx.joueur then
				H.scriptsMorts[s] = true
			end
		end
	end

	B.fermeture = {}
	function X.fermer()
		R.journaliser("Fermeture du serveur (BindToClose)")
		local restants = #B.fermeture
		for _, b in B.fermeture do
			H.lancer(function()
				b.f()
				restants -= 1
			end, b.ctx, b.script)
		end
		return function()
			return restants <= 0
		end
	end
	return X
end
