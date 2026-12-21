-- Communication serveur <-> clients : RemoteEvent, RemoteFunction, UnreliableRemoteEvent, Bindables.
-- Les messages arrivent à l'image suivante (latence simulée) et sont copiés comme sur le vrai réseau.
return function(B)
	local A, R, H = B.api, B.rapport, B.horloge
	local DATA, TYPES = B.DATA, B.TYPES
	local M, G, S, EV = B.M, B.G, B.S, B.EV
	local Re = {}
	B.reseau = Re
	Re.compteurs = { versServeur = 0, versClient = 0, invocations = 0 }
	Re.parRemote = {}
	Re.motsConnus = {} -- premiers arguments texte vus pour chaque Remote (pour le tricheur)

	local function compter(remote, sens)
		local n = B.nomComplet(remote)
		local c = Re.parRemote[n]
		if not c then
			c = { serveur = 0, client = 0 }
			Re.parRemote[n] = c
		end
		c[sens] += 1
	end

	-- copie des arguments comme le réseau Roblox
	local function copier(v, destCtx, nomRemote, profondeur)
		local t = TYPES[v]
		if t == "Instance" then
			local createur = DATA[v].ctxCreateur
			if createur and destCtx ~= createur then
				R.avertir(string.format("Remote %s : une Instance créée par un script client arrive nil (le serveur et les autres joueurs ne la connaissent pas)", nomRemote), B.ouSuisJe())
				return nil
			end
			if DATA[v].detruit or not B.dansJeu(v) then
				if destCtx and destCtx.client then
					R.avertir(string.format("Remote %s : une Instance hors du jeu (pas dans le DataModel) arrive nil chez le client", nomRemote), B.ouSuisJe())
					return nil
				end
			end
			if destCtx and destCtx.client then
				local p = v
				while p do
					if B.cacheAuxClients[p] then
						R.avertir(string.format("Remote %s : une Instance de ServerStorage/ServerScriptService arrive nil chez le client", nomRemote), B.ouSuisJe())
						return nil
					end
					p = DATA[p].parent
				end
			end
			return v
		end
		local tv = type(v)
		if tv == "function" then
			R.avertir(string.format("Remote %s : une fonction ne peut pas passer par le réseau (elle arrive nil)", nomRemote), B.ouSuisJe())
			return nil
		elseif tv == "thread" then
			return nil
		elseif tv == "table" and not t then
			if (profondeur or 0) > 30 then
				error("Remote " .. nomRemote .. " : table trop profonde ou circulaire", 0)
			end
			if getmetatable(v) ~= nil then
				R.avertir(string.format("Remote %s : la métatable d'une table est perdue en passant par le réseau", nomRemote), B.ouSuisJe())
			end
			local n = #v
			local aCles, aIndices = false, n > 0
			for k in v do
				if type(k) ~= "number" or k < 1 or k > n or k % 1 ~= 0 then
					aCles = true
				end
			end
			if aCles and aIndices then
				R.avertir(string.format("Remote %s : table mixte (liste + clés) : une partie des données est perdue", nomRemote), B.ouSuisJe())
			end
			local c = {}
			for k, x in v do
				local kk = k
				if type(k) ~= "string" and type(k) ~= "number" then
					if TYPES[k] == "Instance" then
						R.avertir(string.format("Remote %s : une Instance comme clé de table devient du texte", nomRemote), B.ouSuisJe())
					end
					kk = tostring(k)
				elseif aCles and type(k) == "number" then
					kk = tostring(k)
				end
				c[kk] = copier(x, destCtx, nomRemote, (profondeur or 0) + 1)
			end
			return c
		end
		return v
	end
	local function copierArgs(destCtx, nomRemote, ...)
		local n = select("#", ...)
		local args = { ... }
		local res = {}
		for i = 1, n do
			res[i] = copier(args[i], destCtx, nomRemote)
		end
		return res, n
	end
	Re.copierArgs = copierArgs

	local function exigerClient(nom)
		local ctx = H.ctx()
		if not ctx.client then
			error(nom .. " can only be called from the client", 3)
		end
		return ctx
	end
	local function exigerServeur(nom)
		local ctx = H.ctx()
		if ctx.client then
			error(nom .. " can only be called from the server", 3)
		end
		return ctx
	end
	local function verifServeurSeul(evenement)
		return {
			_verif = function(s)
				if H.ctx().client then
					error(evenement .. " can only be used on the server", 3)
				end
			end,
		}
	end
	local function verifClientSeul(evenement)
		return {
			_verif = function(s)
				if not H.ctx().client then
					error(evenement .. " can only be used on the client", 3)
				end
			end,
		}
	end
	local latence = function()
		return B.reglages.latence or (1 / 60)
	end

	-- RemoteEvent (et UnreliableRemoteEvent)
	local RE = {}
	for _, classe in { "RemoteEvent", "UnreliableRemoteEvent" } do
		M[classe] = RE
		EV[classe] = { OnServerEvent = verifServeurSeul("OnServerEvent"), OnClientEvent = verifClientSeul("OnClientEvent") }
	end
	function RE.FireServer(self, ...)
		local ctx = exigerClient("FireServer")
		local nom = B.nomComplet(self)
		local args, n = copierArgs(B.ctxServeur, nom, ...)
		local joueur = ctx.joueur
		local premier = select(1, ...)
		if type(premier) == "string" and #premier < 60 and not R.phaseTricheur then
			Re.motsConnus[self] = Re.motsConnus[self] or {}
			Re.motsConnus[self][premier] = true
		end
		Re.compteurs.versServeur += 1
		compter(self, "serveur")
		H.task.delay(latence(), function()
			if DATA[joueur].parent == nil then
				return
			end
			B.emettrePour(B.ctxServeur, self, "OnServerEvent", joueur, table.unpack(args, 1, n))
		end)
	end
	local function versClient(self, joueur, ...)
		if not B.estUn(joueur, "Player") then
			error("FireClient: player argument must be a Player object", 3)
		end
		local ctx = B.ctxDeJoueur(joueur)
		if not ctx then
			return
		end
		local nom = B.nomComplet(self)
		local args, n = copierArgs(ctx, nom, ...)
		Re.compteurs.versClient += 1
		compter(self, "client")
		H.task.delay(latence(), function()
			if ctx.parti then
				return
			end
			ctx.recus = ctx.recus or {}
			local l = ctx.recus[self]
			if not l then
				l = {}
				ctx.recus[self] = l
			end
			if #l < 5000 then
				table.insert(l, table.pack(table.unpack(args, 1, n)))
			end
			B.emettrePour(ctx, self, "OnClientEvent", table.unpack(args, 1, n))
		end)
	end
	function RE.FireClient(self, joueur, ...)
		exigerServeur("FireClient")
		if joueur == nil then
			error("FireClient: player argument must be a Player object", 2)
		end
		versClient(self, joueur, ...)
	end
	function RE.FireAllClients(self, ...)
		exigerServeur("FireAllClients")
		for _, j in B.listeJoueurs() do
			versClient(self, j, ...)
		end
	end

	-- RemoteFunction
	local RF = {}
	M.RemoteFunction = RF
	B.surCreation.RemoteFunction = function(inst, d)
		d.attenteServeur = {}
		d.surRappel = function(i, cle, f)
			if cle == "OnServerInvoke" and f then
				local att = d.attenteServeur
				d.attenteServeur = {}
				for _, w in att do
					H.reprendre(w)
				end
			end
		end
	end
	function RF.InvokeServer(self, ...)
		local ctx = exigerClient("InvokeServer")
		local d = DATA[self]
		local nom = B.nomComplet(self)
		local args, n = copierArgs(B.ctxServeur, nom, ...)
		Re.compteurs.invocations += 1
		compter(self, "serveur")
		local co = coroutine.running()
		H.task.wait(latence())
		while not (d.rappels and d.rappels.OnServerInvoke) do
			table.insert(d.attenteServeur, co)
			if not d.avertiAttente then
				d.avertiAttente = true
				H.lancer(function()
					H.task.wait(5)
					if not (d.rappels and d.rappels.OnServerInvoke) then
						R.avertir(string.format("RemoteFunction %s : InvokeServer attend, mais aucun script serveur n'a posé OnServerInvoke", nom), B.ouSuisJe())
					end
				end, B.ctxServeur)
			end
			coroutine.yield()
		end
		local f = d.rappels.OnServerInvoke
		local fini, res, nres, err = false, nil, 0, nil
		H.lancer(function()
			local r = table.pack(pcall(f, ctx.joueur, table.unpack(args, 1, n)))
			if r[1] then
				res = { table.unpack(r, 2, r.n) }
				nres = r.n - 1
			else
				err = r[2]
				R.erreur("serveur · OnServerInvoke de " .. nom, r[2], debug.traceback())
			end
			fini = true
			H.task.wait(latence())
			H.reprendre(co)
		end, B.ctxServeur, nil)
		if not fini or true then
			coroutine.yield()
		end
		if err then
			error(err, 2)
		end
		local copie, nc = copierArgs(ctx, nom, table.unpack(res or {}, 1, nres))
		return table.unpack(copie, 1, nc)
	end
	function RF.InvokeClient(self, joueur, ...)
		exigerServeur("InvokeClient")
		local ctx = B.ctxDeJoueur(joueur)
		local d = DATA[self]
		local nom = B.nomComplet(self)
		R.avertir("InvokeClient utilisé sur " .. nom .. " : un joueur qui quitte ou triche peut bloquer le serveur", B.ouSuisJe())
		local args, n = copierArgs(ctx, nom, ...)
		local co = coroutine.running()
		local res, nres = {}, 0
		H.task.wait(latence())
		local f = d.rappelsClient and d.rappelsClient[ctx]
		if not f then
			return nil
		end
		H.lancer(function()
			local r = table.pack(pcall(f, table.unpack(args, 1, n)))
			if r[1] then
				res, nres = { table.unpack(r, 2, r.n) }, r.n - 1
			else
				R.erreur(ctx.nom .. " · OnClientInvoke de " .. nom, r[2], "")
			end
			H.task.wait(latence())
			H.reprendre(co)
		end, ctx, nil)
		coroutine.yield()
		return table.unpack(res, 1, nres)
	end
	-- OnClientInvoke : un rappel par client
	S.RemoteFunction = {
		OnClientInvoke = function(i, d, f)
			d.rappelsClient = d.rappelsClient or {}
			d.rappelsClient[H.ctx()] = f
		end,
		OnServerInvoke = function(i, d, f)
			if H.ctx().client then
				error("OnServerInvoke can only be set on the server", 3)
			end
			d.rappels = d.rappels or {}
			d.rappels.OnServerInvoke = f
			d.surRappel(i, "OnServerInvoke", f)
		end,
	}

	-- Bindables (même machine, immédiat)
	M.BindableEvent = {
		Fire = function(self, ...)
			local nom = B.nomComplet(self)
			local args, n = copierArgs(nil, nom, ...)
			B.emettre(self, "Event", table.unpack(args, 1, n))
		end,
	}
	EV.BindableEvent = { Event = true }
	M.BindableFunction = {
		Invoke = function(self, ...)
			local d = DATA[self]
			local f = d.rappels and d.rappels.OnInvoke
			while not f do
				H.task.wait()
				f = d.rappels and d.rappels.OnInvoke
			end
			return f(...)
		end,
	}
	return Re
end
