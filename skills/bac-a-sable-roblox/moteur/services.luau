-- Services Roblox courants (version bac à sable).
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")
local fs = require("@lune/fs")
return function(B)
	local A, R, H, Mo = B.api, B.rapport, B.horloge, B.monde
	local DATA, TYPES = B.DATA, B.TYPES
	local M, G, S, EV = B.M, B.G, B.S, B.EV
	local CFrame, Vector3, Vector2, Enum, UDim2 = roblox.CFrame, roblox.Vector3, roblox.Vector2, B.Enum, roblox.UDim2
	local Signal = B.Signal

	------------------------------------------------------------------ RunService
	M.RunService = {
		IsServer = function()
			return not H.ctx().client
		end,
		IsClient = function()
			return H.ctx().client == true
		end,
		IsStudio = function()
			return B.reglages.studio == true
		end,
		IsRunning = function()
			return true
		end,
		IsRunMode = function()
			return false
		end,
		IsEdit = function()
			return false
		end,
		BindToRenderStep = function(self, nom, priorite, f)
			local ctx = H.ctx()
			if not ctx.client then
				error("BindToRenderStep can only be used on the client", 2)
			end
			ctx.rendu = ctx.rendu or {}
			ctx.rendu[nom] = { p = priorite or 0, f = f, script = H.scriptCourant() }
		end,
		UnbindFromRenderStep = function(self, nom)
			local ctx = H.ctx()
			if ctx.rendu then
				ctx.rendu[nom] = nil
			end
		end,
		BindToSimulation = function() end,
	}
	EV.RunService = {
		Heartbeat = true, Stepped = true, PostSimulation = true, PreSimulation = true, PreAnimation = true,
		RenderStepped = {
			_verif = function()
				if not H.ctx().client then
					error("RenderStepped event can only be used from local scripts", 3)
				end
			end,
		},
		PreRender = true,
	}

	------------------------------------------------------------------ étape d'une image
	local tweens = {}
	function B.etapeImage(dt)
		local rs = B.services.RunService
		local t = H.maintenant
		-- rendu côté clients
		for _, ctx in B.contextes do
			if ctx.client and not ctx.parti then
				if ctx.rendu then
					local liste = {}
					for _, v in ctx.rendu do
						liste[#liste + 1] = v
					end
					table.sort(liste, function(a, b)
						return a.p < b.p
					end)
					for _, v in liste do
						H.lancer(v.f, ctx, v.script, dt)
					end
				end
			end
		end
		B.emettre(rs, "RenderStepped", dt)
		B.emettre(rs, "PreRender", dt)
		B.emettre(rs, "PreAnimation", dt)
		B.emettre(rs, "Stepped", t, dt)
		B.emettre(rs, "PreSimulation", dt)
		B.joueurs.etape(dt)
		Mo.etapePhysique(dt)
		B.etapeTweens(dt)
		Mo.verifierContacts()
		B.emettre(rs, "PostSimulation", dt)
		B.emettre(rs, "Heartbeat", dt)
	end

	------------------------------------------------------------------ TweenService
	local function lisser(style, dir, a)
		local s = style and style.Name or "Quad"
		local function f(x)
			if s == "Linear" then
				return x
			elseif s == "Sine" then
				return 1 - math.cos(x * math.pi / 2)
			elseif s == "Quad" then
				return x * x
			elseif s == "Cubic" then
				return x ^ 3
			elseif s == "Quart" then
				return x ^ 4
			elseif s == "Quint" then
				return x ^ 5
			elseif s == "Exponential" then
				return x == 0 and 0 or 2 ^ (10 * x - 10)
			elseif s == "Circular" then
				return 1 - math.sqrt(1 - x * x)
			elseif s == "Back" then
				local c = 1.70158
				return (c + 1) * x ^ 3 - c * x * x
			elseif s == "Elastic" then
				if x == 0 or x == 1 then
					return x
				end
				return -(2 ^ (10 * x - 10)) * math.sin((x * 10 - 10.75) * (2 * math.pi) / 3)
			elseif s == "Bounce" then
				local function rebond(y)
					local n, d = 7.5625, 2.75
					if y < 1 / d then
						return n * y * y
					elseif y < 2 / d then
						y -= 1.5 / d
						return n * y * y + 0.75
					elseif y < 2.5 / d then
						y -= 2.25 / d
						return n * y * y + 0.9375
					end
					y -= 2.625 / d
					return n * y * y + 0.984375
				end
				return 1 - rebond(1 - x)
			end
			return x
		end
		local dn = dir and dir.Name or "Out"
		if dn == "In" then
			return f(a)
		elseif dn == "Out" then
			return 1 - f(1 - a)
		end
		if a < 0.5 then
			return f(2 * a) / 2
		end
		return 1 - f(2 - 2 * a) / 2
	end
	B.lisser = lisser
	local function interpoler(a, b, x)
		local t = typeof(a)
		if t == "number" then
			return a + (b - a) * x
		elseif t == "boolean" or t == "EnumItem" then
			return x >= 1 and b or a
		elseif t == "NumberRange" then
			return roblox.NumberRange.new(a.Min + (b.Min - a.Min) * x, a.Max + (b.Max - a.Max) * x)
		elseif t == "UDim" then
			return roblox.UDim.new(a.Scale + (b.Scale - a.Scale) * x, a.Offset + (b.Offset - a.Offset) * x)
		end
		local ok, v = pcall(function()
			return a:Lerp(b, x)
		end)
		if ok then
			return v
		end
		return x >= 1 and b or a
	end
	M.TweenService = {
		Create = function(self, inst, info, buts)
			if TYPES[inst] ~= "Instance" then
				error("TweenService:Create : premier argument doit être une Instance", 2)
			end
			if TYPES[info] ~= "TweenInfo" then
				error("Unable to cast value to TweenInfo", 2)
			end
			for k, v in buts do
				local r = B.resoudre(DATA[inst].classe, k)
				if not r or (r[1] ~= "p" and r[1] ~= "g") then
					error(string.format("TweenService:Create property named '%s' cannot be tweened due to type mismatch (property is a 'nil', but given type is '%s')", tostring(k), typeof(v)), 2)
				end
				local actuel = inst[k]
				if typeof(actuel) ~= typeof(v) and not (type(actuel) == "number" and type(v) == "number") then
					error(string.format("TweenService:Create property named '%s' cannot be tweened due to type mismatch (property is a '%s', but given type is '%s')", tostring(k), typeof(actuel), typeof(v)), 2)
				end
			end
			local tw = B.creer("Tween")
			local d = DATA[tw]
			d.props.Instance = inst
			d.props.TweenInfo = info
			d.props.PlaybackState = Enum.PlaybackState.Begin
			d.buts = buts
			d.ctx = H.ctx()
			return tw
		end,
		GetValue = function(self, a, style, dir)
			return lisser(style, dir, a)
		end,
		SmoothDamp = function(self, actuel, cible, vit, temps, maxi, dt)
			local x = math.min(1, (dt or 1 / 60) / math.max(temps or 0.1, 0.001))
			return interpoler(actuel, cible, x), vit
		end,
	}
	M.Tween = {
		Play = function(self)
			local d = DATA[self]
			if d.props.PlaybackState == Enum.PlaybackState.Playing then
				return
			end
			local inst = d.props.Instance
			if not d.pause then
				d.depart = {}
				for k in d.buts do
					d.depart[k] = inst[k]
				end
				d.ecoule = -(d.props.TweenInfo.DelayTime or 0)
				d.tour = 0
				d.sens = 1
			end
			d.pause = false
			d.props.PlaybackState = d.ecoule < 0 and Enum.PlaybackState.Delayed or Enum.PlaybackState.Playing
			tweens[self] = true
		end,
		Pause = function(self)
			local d = DATA[self]
			tweens[self] = nil
			d.pause = true
			d.props.PlaybackState = Enum.PlaybackState.Paused
		end,
		Cancel = function(self)
			local d = DATA[self]
			if tweens[self] then
				tweens[self] = nil
				d.props.PlaybackState = Enum.PlaybackState.Cancelled
				B.emettre(self, "Completed", Enum.PlaybackState.Cancelled)
			end
		end,
	}
	EV.Tween = { Completed = true }
	function B.etapeTweens(dt)
		for tw in table.clone(tweens) do
			local d = DATA[tw]
			local inst = d.props.Instance
			if not inst or DATA[inst].detruit then
				tweens[tw] = nil
				continue
			end
			local info = d.props.TweenInfo
			d.ecoule += dt
			if d.ecoule < 0 then
				continue
			end
			d.props.PlaybackState = Enum.PlaybackState.Playing
			local duree = math.max(info.Time or 1, 0)
			local a = duree > 0 and math.min(d.ecoule / duree, 1) or 1
			local x = lisser(info.EasingStyle, info.EasingDirection, d.sens == 1 and a or 1 - a)
			for k, but in d.buts do
				local ok, err = pcall(function()
					inst[k] = interpoler(d.depart[k], but, x)
				end)
				if not ok then
					R.erreur("tween", err, "")
					tweens[tw] = nil
				end
			end
			if a >= 1 then
				if info.Reverses and d.sens == 1 then
					d.sens = -1
					d.ecoule = 0
				else
					d.tour += 1
					local rc = info.RepeatCount or 0
					if rc < 0 or d.tour <= rc then
						d.sens = 1
						d.ecoule = 0
					else
						tweens[tw] = nil
						d.props.PlaybackState = Enum.PlaybackState.Completed
						B.emettre(tw, "Completed", Enum.PlaybackState.Completed)
					end
				end
			end
		end
	end

	------------------------------------------------------------------ Debris
	M.Debris = {
		AddItem = function(self, inst, t)
			H.task.delay(t or 10, function()
				if DATA[inst] and not DATA[inst].detruit then
					B.detruire(inst)
				end
			end)
		end,
	}
	M.Debris.addItem = M.Debris.AddItem

	------------------------------------------------------------------ CollectionService
	local function dansJeuTag(i)
		return B.dansJeu(i) and not DATA[i].detruit
	end
	local sigTag = { ajout = {}, retrait = {} }
	local function sig(t, tag)
		local s = sigTag[t][tag]
		if not s then
			s = Signal.nouveau(nil, tag)
			sigTag[t][tag] = s
		end
		return s
	end
	B.surTagAjoute = function(i, tag)
		if dansJeuTag(i) then
			sig("ajout", tag):Fire(i)
		end
	end
	B.surTagRetire = function(i, tag)
		if dansJeuTag(i) then
			sig("retrait", tag):Fire(i)
		end
	end
	table.insert(B.surEntreeMonde, function(inst)
		local function f(i)
			for tag in DATA[i].tags do
				if sigTag.ajout[tag] then
					sigTag.ajout[tag]:Fire(i)
				end
			end
		end
		f(inst)
		B.pourChaqueDescendant(inst, f)
	end)
	table.insert(B.surSortieMonde, function(inst)
		local function f(i)
			for tag in DATA[i].tags do
				if sigTag.retrait[tag] then
					sigTag.retrait[tag]:Fire(i)
				end
			end
		end
		f(inst)
		B.pourChaqueDescendant(inst, f)
	end)
	M.CollectionService = {
		GetTagged = function(self, tag)
			local t = {}
			for i in B.tags[tag] or {} do
				if dansJeuTag(i) and DATA[i].tags[tag] then
					local cache = false
					if H.ctx().client then
						local p = i
						while p do
							if B.cacheAuxClients[p] then
								cache = true
								break
							end
							p = DATA[p].parent
						end
					end
					if not cache then
						t[#t + 1] = i
					end
				end
			end
			return t
		end,
		GetInstanceAddedSignal = function(self, tag)
			return sig("ajout", tag)
		end,
		GetInstanceRemovedSignal = function(self, tag)
			return sig("retrait", tag)
		end,
		AddTag = function(self, i, tag)
			B.M.Instance.AddTag(i, tag)
		end,
		RemoveTag = function(self, i, tag)
			B.M.Instance.RemoveTag(i, tag)
		end,
		HasTag = function(self, i, tag)
			return DATA[i].tags[tag] == true
		end,
		GetTags = function(self, i)
			return B.M.Instance.GetTags(i)
		end,
		GetAllTags = function()
			local t = {}
			for k in B.tags do
				t[#t + 1] = k
			end
			return t
		end,
	}

	------------------------------------------------------------------ HttpService
	local function versJson(v, chemin)
		local t = typeof(v)
		if t == "table" then
			local c = {}
			for k, x in v do
				c[k] = versJson(x, chemin)
			end
			return c
		elseif t == "number" or t == "string" or t == "boolean" or t == "nil" then
			return v
		end
		return nil
	end
	M.HttpService = {
		JSONEncode = function(self, v)
			local ok, r = pcall(serde.encode, "json", versJson(v))
			if not ok then
				error("Can't convert to JSON", 2)
			end
			return r
		end,
		JSONDecode = function(self, s)
			local ok, r = pcall(serde.decode, "json", s)
			if not ok then
				error("Can't parse JSON", 2)
			end
			return r
		end,
		GenerateGUID = function(self, accolades)
			local g = string.gsub("xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx", "[xy]", function(c)
				local v = c == "x" and math.random(0, 15) or math.random(8, 11)
				return string.format("%X", v)
			end)
			if accolades == false then
				return g
			end
			return "{" .. g .. "}"
		end,
		UrlEncode = function(self, s)
			return (s:gsub("[^%w%-_%.~]", function(c)
				return string.format("%%%02X", string.byte(c))
			end))
		end,
		GetAsync = function()
			R.nonSimule("méthode", "HttpService", "GetAsync (Internet)", B.ouSuisJe())
			error("Http requests are not enabled. Enable via game settings", 2)
		end,
		PostAsync = function()
			R.nonSimule("méthode", "HttpService", "PostAsync (Internet)", B.ouSuisJe())
			error("Http requests are not enabled. Enable via game settings", 2)
		end,
		RequestAsync = function()
			R.nonSimule("méthode", "HttpService", "RequestAsync (Internet)", B.ouSuisJe())
			error("Http requests are not enabled. Enable via game settings", 2)
		end,
	}

	------------------------------------------------------------------ DataStoreService (en mémoire)
	local Magasin = { donnees = {}, appels = 0, appelsMinute = {} }
	B.magasin = Magasin
	if B.reglages.fichierDonnees and fs.isFile(B.reglages.fichierDonnees) then
		Magasin.donnees = serde.decode("json", fs.readFile(B.reglages.fichierDonnees))
	end
	function Magasin.sauver()
		-- écrit sur le disque à la fin seulement (les fichiers de Lune ne peuvent pas attendre dans un fil du jeu)
	end
	local function verifierStockable(v, chemin)
		local t = typeof(v)
		if t == "table" then
			if getmetatable(v) then
				error("Cannot store table with metatable in data store (" .. chemin .. ")", 4)
			end
			local n = #v
			for k, x in v do
				if type(k) ~= "string" and type(k) ~= "number" then
					error("Cannot store table with " .. typeof(k) .. " keys in data store (" .. chemin .. ")", 4)
				end
				if n > 0 and type(k) == "string" then
					error("Cannot store mixed tables in data store (" .. chemin .. ")", 4)
				end
				verifierStockable(x, chemin .. "." .. tostring(k))
			end
		elseif t ~= "number" and t ~= "string" and t ~= "boolean" and t ~= "nil" then
			error(string.format("Cannot store %s in data store. Data stores can only accept valid UTF-8 characters. (%s)", t, chemin), 4)
		elseif t == "number" and (v ~= v or v == math.huge or v == -math.huge) then
			error("Cannot store NaN or inf in data store (" .. chemin .. ")", 4)
		end
	end
	local function copie(v)
		if type(v) == "table" then
			local c = {}
			for k, x in v do
				c[k] = copie(x)
			end
			return c
		end
		return v
	end
	local function budget(nomMagasin, cle)
		Magasin.appels += 1
		local minute = math.floor(H.maintenant / 60)
		Magasin.appelsMinute[minute] = (Magasin.appelsMinute[minute] or 0) + 1
		local limite = 60 + 10 * math.max(#B.listeJoueurs(), 1)
		if Magasin.appelsMinute[minute] > limite then
			R.avertir(string.format("DataStore : plus de %d appels dans la même minute : Roblox mettrait les requêtes en file d'attente", limite), B.ouSuisJe())
		end
		if type(cle) ~= "string" and type(cle) ~= "number" then
			error("Argument 1 missing or nil (key)", 3)
		end
		cle = tostring(cle)
		if #cle > 50 then
			error("Key name exceeds the 50 character limit.", 3)
		end
		if H.ctx().client then
			error("DataStore can't be accessed from client", 3)
		end
		H.task.wait(B.reglages.delaiDataStore or 0.05)
		return cle
	end
	local function table_(nomMagasin)
		local t = Magasin.donnees[nomMagasin]
		if not t then
			t = {}
			Magasin.donnees[nomMagasin] = t
		end
		return t
	end
	local function infos()
		return B.objet("DataStoreKeyInfo", { Version = tostring(H.maintenant), CreatedTime = 0, UpdatedTime = 0, GetUserIds = function() return {} end, GetMetadata = function() return {} end })
	end
	local DS = {}
	M.GlobalDataStore = DS
	function DS.GetAsync(self, cle)
		local d = DATA[self]
		cle = budget(d.nomMagasin, cle)
		return copie(table_(d.nomMagasin)[cle]), infos()
	end
	function DS.SetAsync(self, cle, v)
		local d = DATA[self]
		cle = budget(d.nomMagasin, cle)
		verifierStockable(v, d.nomMagasin .. "/" .. cle)
		local taille = #serde.encode("json", v == nil and {} or { v })
		if taille > 4194304 then
			error("Value too large for data store", 2)
		end
		table_(d.nomMagasin)[cle] = copie(v)
		Magasin.sauver()
		return tostring(H.maintenant)
	end
	function DS.UpdateAsync(self, cle, f)
		local d = DATA[self]
		cle = budget(d.nomMagasin, cle)
		local ancien = copie(table_(d.nomMagasin)[cle])
		local nv = f(ancien, infos())
		if nv == nil then
			return ancien
		end
		verifierStockable(nv, d.nomMagasin .. "/" .. cle)
		table_(d.nomMagasin)[cle] = copie(nv)
		Magasin.sauver()
		return copie(nv), infos()
	end
	function DS.IncrementAsync(self, cle, n)
		local d = DATA[self]
		cle = budget(d.nomMagasin, cle)
		local t = table_(d.nomMagasin)
		local v = t[cle]
		if v ~= nil and type(v) ~= "number" then
			error("IncrementAsync: value is not a number", 2)
		end
		t[cle] = (v or 0) + (n or 1)
		Magasin.sauver()
		return t[cle]
	end
	function DS.RemoveAsync(self, cle)
		local d = DATA[self]
		cle = budget(d.nomMagasin, cle)
		local t = table_(d.nomMagasin)
		local v = t[cle]
		t[cle] = nil
		Magasin.sauver()
		return v
	end
	function DS.ListKeysAsync(self)
		return B.objet("DataStoreKeyPages", { IsFinished = true, GetCurrentPage = function() return {} end, AdvanceToNextPageAsync = function() end })
	end
	function DS.OnUpdate()
		return { Disconnect = function() end }
	end
	M.OrderedDataStore = {
		GetSortedAsync = function(self, croissant, taillePage)
			local d = DATA[self]
			budget(d.nomMagasin, "liste")
			local t = {}
			for k, v in table_(d.nomMagasin) do
				t[#t + 1] = { key = k, value = v }
			end
			table.sort(t, function(a, b)
				if croissant then
					return a.value < b.value
				end
				return a.value > b.value
			end)
			local page = {}
			for i = 1, math.min(#t, taillePage or 50) do
				page[i] = t[i]
			end
			return B.objet("DataStorePages", {
				IsFinished = true,
				GetCurrentPage = function()
					return page
				end,
				AdvanceToNextPageAsync = function() end,
			})
		end,
	}
	local magasins = {}
	local function obtenirMagasin(classe, nom, portee)
		local cle = classe .. ":" .. tostring(nom) .. ":" .. tostring(portee or "global")
		if not magasins[cle] then
			local m = B.creer(classe)
			DATA[m].props.Name = tostring(nom)
			DATA[m].nomMagasin = tostring(nom) .. (portee and ("/" .. portee) or "")
			magasins[cle] = m
		end
		return magasins[cle]
	end
	M.DataStoreService = {
		GetDataStore = function(self, nom, portee)
			if H.ctx().client then
				error("DataStoreService can't be accessed from client", 2)
			end
			return obtenirMagasin("DataStore", nom, portee)
		end,
		GetGlobalDataStore = function(self)
			return obtenirMagasin("DataStore", "_global")
		end,
		GetOrderedDataStore = function(self, nom, portee)
			return obtenirMagasin("OrderedDataStore", nom, portee)
		end,
		GetRequestBudgetForRequestType = function()
			return 100
		end,
	}

	------------------------------------------------------------------ MarketplaceService
	local passes = {} -- userId -> set
	B.passes = passes
	M.MarketplaceService = {
		UserOwnsGamePassAsync = function(self, userId, id)
			return passes[userId] and passes[userId][id] == true or false
		end,
		PlayerOwnsAsset = function()
			return false
		end,
		PlayerOwnsBundle = function()
			return false
		end,
		GetProductInfo = function(self, id, typ)
			return { Name = "Produit " .. tostring(id), PriceInRobux = 100, ProductId = id, AssetId = id, Description = "", IsForSale = true, Creator = { Name = "Créateur" } }
		end,
		PromptProductPurchase = function(self, joueur, id)
			R.journaliser(string.format("Fenêtre d'achat du produit %s ouverte pour %s", tostring(id), DATA[joueur].props.Name))
			if B.reglages.accepterAchats then
				H.task.delay(0.5, function()
					B.acheterProduit(joueur, id)
				end)
			end
		end,
		PromptGamePassPurchase = function(self, joueur, id)
			R.journaliser(string.format("Fenêtre d'achat du pass %s ouverte pour %s", tostring(id), DATA[joueur].props.Name))
			if B.reglages.accepterAchats then
				H.task.delay(0.5, function()
					B.acheterPass(joueur, id)
				end)
			end
		end,
		PromptPurchase = function(self, joueur, id)
			R.journaliser("Fenêtre d'achat d'objet " .. tostring(id))
		end,
		PromptPremiumPurchase = function() end,
		GetDeveloperProductsAsync = function()
			return B.objet("Pages", { IsFinished = true, GetCurrentPage = function() return {} end, AdvanceToNextPageAsync = function() end })
		end,
	}
	EV.MarketplaceService = { PromptGamePassPurchaseFinished = true, PromptProductPurchaseFinished = true, PromptPurchaseFinished = true }
	local numAchat = 0
	function B.acheterProduit(joueur, id)
		local mps = B.service("MarketplaceService")
		local f = DATA[mps].rappels and DATA[mps].rappels.ProcessReceipt
		numAchat += 1
		local recu = {
			PlayerId = DATA[joueur].props.UserId,
			ProductId = id,
			PurchaseId = "achat-" .. numAchat,
			CurrencySpent = 100,
			CurrencyType = Enum.CurrencyType.Robux,
			PlaceIdWherePurchased = 0,
		}
		if not f then
			R.avertir("Achat du produit " .. tostring(id) .. " : aucun ProcessReceipt n'est défini, Roblox rembourserait le joueur", "")
			table.insert(R.achats, { id = id, resultat = "pas de ProcessReceipt" })
			return nil
		end
		local ok, res = pcall(f, recu)
		if not ok then
			R.erreur("serveur · ProcessReceipt", res, "")
			table.insert(R.achats, { id = id, resultat = "erreur" })
			return nil
		end
		local accorde = res == Enum.ProductPurchaseDecision.PurchaseGranted
		table.insert(R.achats, { id = id, resultat = accorde and "accordé" or tostring(res) })
		if not accorde then
			R.avertir("ProcessReceipt n'a pas renvoyé PurchaseGranted pour le produit " .. tostring(id) .. " (" .. tostring(res) .. ")", "")
		end
		B.emettre(mps, "PromptProductPurchaseFinished", DATA[joueur].props.UserId, id, true)
		return accorde
	end
	function B.acheterPass(joueur, id)
		local uid = DATA[joueur].props.UserId
		passes[uid] = passes[uid] or {}
		passes[uid][id] = true
		local mps = B.service("MarketplaceService")
		B.emettre(mps, "PromptGamePassPurchaseFinished", joueur, id, true)
		table.insert(R.achats, { id = id, resultat = "pass acheté" })
	end

	------------------------------------------------------------------ entrées (UserInputService, ContextActionService)
	M.UserInputService = {
		IsKeyDown = function(self, k)
			local ctx = H.ctx()
			return ctx.touches and ctx.touches[k] == true or false
		end,
		GetKeysPressed = function(self)
			local t = {}
			for k in H.ctx().touches or {} do
				t[#t + 1] = B.joueurs.creerEntree(k, Enum.UserInputState.Begin)
			end
			return t
		end,
		IsMouseButtonPressed = function(self, b)
			local ctx = H.ctx()
			return ctx.boutons and ctx.boutons[b] == true or false
		end,
		GetMouseLocation = function()
			return Vector2.new(640, 360)
		end,
		GetMouseDelta = function()
			return Vector2.zero
		end,
		GetLastInputType = function()
			return Enum.UserInputType.Keyboard
		end,
		GetFocusedTextBox = function()
			return nil
		end,
		GetGamepadConnected = function()
			return false
		end,
		GetConnectedGamepads = function()
			return {}
		end,
		GetNavigationGamepads = function()
			return {}
		end,
		GetDeviceRotation = function()
			return nil
		end,
		GetStringForKeyCode = function(self, k)
			return k.Name
		end,
		GetImageForKeyCode = function()
			return ""
		end,
		IsGamepadButtonDown = function()
			return false
		end,
		GetGamepadState = function()
			return {}
		end,
	}
	G.UserInputService = {
		TouchEnabled = function()
			return B.reglages.mobile == true
		end,
		KeyboardEnabled = function()
			return B.reglages.mobile ~= true
		end,
		MouseEnabled = function()
			return B.reglages.mobile ~= true
		end,
		GamepadEnabled = function()
			return false
		end,
		AccelerometerEnabled = function()
			return false
		end,
		GyroscopeEnabled = function()
			return false
		end,
		VREnabled = function()
			return false
		end,
		PreferredInput = function()
			return B.reglages.mobile and Enum.PreferredInput.Touch or Enum.PreferredInput.KeyboardAndMouse
		end,
	}
	EV.UserInputService = { InputBegan = true, InputEnded = true, InputChanged = true, TouchTap = true, TouchStarted = true, TouchEnded = true, LastInputTypeChanged = true, JumpRequest = true, WindowFocused = true, WindowFocusReleased = true }

	local CAS = {}
	M.ContextActionService = CAS
	function CAS.BindAction(self, nom, f, bouton, ...)
		local ctx = H.ctx()
		ctx.actions = ctx.actions or {}
		ctx.actions[nom] = { f = f, entrees = { ... }, p = 0, script = H.scriptCourant() }
	end
	function CAS.BindActionAtPriority(self, nom, f, bouton, prio, ...)
		local ctx = H.ctx()
		ctx.actions = ctx.actions or {}
		ctx.actions[nom] = { f = f, entrees = { ... }, p = prio or 0, script = H.scriptCourant() }
	end
	function CAS.UnbindAction(self, nom)
		local ctx = H.ctx()
		if ctx.actions then
			ctx.actions[nom] = nil
		end
	end
	function CAS.UnbindAllActions(self)
		H.ctx().actions = {}
	end
	function CAS.GetButton()
		return nil
	end
	for _, n in { "SetTitle", "SetImage", "SetDescription", "SetPosition" } do
		CAS[n] = function() end
	end
	function CAS.GetBoundActionInfo(self, nom)
		local a = H.ctx().actions and H.ctx().actions[nom]
		return a and { priorityLevel = a.p } or {}
	end
	function CAS.GetAllBoundActionInfo(self)
		local t = {}
		for n, a in H.ctx().actions or {} do
			t[n] = { priorityLevel = a.p }
		end
		return t
	end

	-- appuie sur une touche ou un bouton pour un joueur (scénarios)
	function B.entree(ctx, cle, etat, typeEntree)
		local uis = B.service("UserInputService")
		local io = B.joueurs.creerEntree(cle, etat, typeEntree)
		ctx.touches = ctx.touches or {}
		ctx.boutons = ctx.boutons or {}
		local estBouton = typeEntree and typeEntree ~= Enum.UserInputType.Keyboard
		if etat == Enum.UserInputState.Begin then
			if estBouton then
				ctx.boutons[typeEntree] = true
			else
				ctx.touches[cle] = true
			end
		else
			if estBouton then
				ctx.boutons[typeEntree] = nil
			else
				ctx.touches[cle] = nil
			end
		end
		-- actions liées (ContextActionService), plus haute priorité d'abord
		local traite = false
		if ctx.actions then
			local liste = {}
			for n, a in ctx.actions do
				for _, e in a.entrees do
					if e == cle or e == typeEntree then
						liste[#liste + 1] = { n = n, a = a }
					end
				end
			end
			table.sort(liste, function(x, y)
				return x.a.p > y.a.p
			end)
			for _, x in liste do
				local resultat
				H.lancer(function()
					resultat = x.a.f(x.n, etat, io)
				end, ctx, x.a.script)
				traite = true
				if resultat ~= Enum.ContextActionResult.Pass then
					break
				end
			end
		end
		if etat == Enum.UserInputState.Begin then
			B.emettrePour(ctx, uis, "InputBegan", io, false)
		else
			B.emettrePour(ctx, uis, "InputEnded", io, false)
		end
		-- souris
		local souris = ctx.joueur and DATA[ctx.joueur].souris
		if souris and typeEntree == Enum.UserInputType.MouseButton1 then
			B.emettrePour(ctx, souris, etat == Enum.UserInputState.Begin and "Button1Down" or "Button1Up")
		elseif souris and typeEntree == Enum.UserInputType.MouseButton2 then
			B.emettrePour(ctx, souris, etat == Enum.UserInputState.Begin and "Button2Down" or "Button2Up")
		elseif souris and not estBouton and cle then
			local lettre = cle.Name:lower()
			if #lettre == 1 then
				B.emettrePour(ctx, souris, etat == Enum.UserInputState.Begin and "KeyDown" or "KeyUp", lettre)
			end
		end
		return traite
	end

	------------------------------------------------------------------ Caméra
	local function nouvelleCamera()
		local c = B.creer("Camera")
		local d = DATA[c]
		d.props.Name = "Camera"
		d.props.CFrame = CFrame.new(0, 20, 20)
		d.props.FieldOfView = 70
		return c
	end
	function B.cameraDe(ctx)
		if not ctx then
			return nil
		end
		if not ctx.camera then
			ctx.camera = nouvelleCamera()
		end
		return ctx.camera
	end
	G.Camera = {
		ViewportSize = function()
			return Vector2.new(1280, 720)
		end,
	}
	local function projeter(cam, p)
		local d = DATA[cam]
		local cf = d.props.CFrame or CFrame.identity
		local l = cf:PointToObjectSpace(p)
		local fov = math.rad(d.props.FieldOfView or 70)
		local f = 360 / math.tan(fov / 2)
		local devant = l.Z < 0
		local z = -l.Z
		if math.abs(z) < 1e-6 then
			z = 1e-6
		end
		local x = 640 + l.X / z * f
		local y = 360 - l.Y / z * f
		local visible = devant and x >= 0 and x <= 1280 and y >= 0 and y <= 720
		return Vector3.new(x, y, z), visible
	end
	local function rayon(cam, x, y, prof)
		local d = DATA[cam]
		local cf = d.props.CFrame or CFrame.identity
		local fov = math.rad(d.props.FieldOfView or 70)
		local f = 360 / math.tan(fov / 2)
		local dir = cf:VectorToWorldSpace(Vector3.new((x - 640) / f, -(y - 360) / f, -1)).Unit
		return roblox.Ray.new(cf.Position, dir * (prof or 1))
	end
	M.Camera = {
		WorldToViewportPoint = projeter,
		WorldToScreenPoint = projeter,
		ViewportPointToRay = rayon,
		ScreenPointToRay = rayon,
		GetPartsObscuringTarget = function()
			return {}
		end,
		Interpolate = function() end,
		GetRenderCFrame = function(self)
			return DATA[self].props.CFrame
		end,
		ZoomToExtents = function() end,
	}

	------------------------------------------------------------------ Son
	M.Sound = {
		Play = function(self)
			local d = DATA[self]
			d.props.Playing = true
			d.props.IsPlaying = true
			B.emettre(self, "Played", B.lire(self, "SoundId"))
			d.lecture = (d.lecture or 0) + 1
			local n = d.lecture
			local duree = (d.props.TimeLength and d.props.TimeLength > 0) and d.props.TimeLength or 1
			if not d.props.Looped then
				H.task.delay(duree / math.max(d.props.PlaybackSpeed or 1, 0.05), function()
					if d.lecture == n and not d.detruit then
						d.props.Playing = false
						d.props.IsPlaying = false
						B.emettre(self, "Ended", B.lire(self, "SoundId"))
					end
				end)
			end
		end,
		Stop = function(self)
			local d = DATA[self]
			d.props.Playing = false
			d.props.IsPlaying = false
			d.lecture = (d.lecture or 0) + 1
			B.emettre(self, "Stopped", B.lire(self, "SoundId"))
		end,
		Pause = function(self)
			DATA[self].props.Playing = false
			B.emettre(self, "Paused", B.lire(self, "SoundId"))
		end,
		Resume = function(self)
			DATA[self].props.Playing = true
			B.emettre(self, "Resumed", B.lire(self, "SoundId"))
		end,
	}
	EV.Sound = { Played = true, Ended = true, Stopped = true, Paused = true, Resumed = true, Loaded = true }
	G.Sound = {
		IsLoaded = function()
			return true
		end,
		TimeLength = function(i, d)
			return d.props.TimeLength or 1
		end,
	}
	M.SoundService = {
		PlayLocalSound = function(self, s)
			M.Sound.Play(s)
		end,
		SetListener = function() end,
		GetListener = function()
			return Enum.ListenerType.Camera, nil
		end,
	}
	M.ContentProvider = {
		PreloadAsync = function(self, liste, rappel)
			for _, x in liste or {} do
				if rappel then
					rappel(typeof(x) == "Instance" and B.lire(x, "Name") or tostring(x), Enum.AssetFetchStatus.Success)
				end
			end
		end,
	}
	G.ContentProvider = {
		RequestQueueSize = function()
			return 0
		end,
	}

	------------------------------------------------------------------ Texte, filtres, règles
	M.TextService = {
		GetTextSize = function(self, texte, taille, police, cadre)
			local l = #tostring(texte) * (taille or 14) * 0.5
			return Vector2.new(math.min(l, cadre and cadre.X or l), taille or 14)
		end,
		FilterStringAsync = function(self, texte)
			return B.objet("TextFilterResult", {
				GetNonChatStringForBroadcastAsync = function()
					return texte
				end,
				GetNonChatStringForUserAsync = function()
					return texte
				end,
				GetChatForUserAsync = function()
					return texte
				end,
			})
		end,
		GetTextBoundsAsync = function(self, params)
			return Vector2.new(#tostring(params.Text or "") * 7, params.Size or 14)
		end,
	}
	M.Chat = {
		FilterStringForBroadcast = function(self, t)
			return t
		end,
		FilterStringAsync = function(self, t)
			return t
		end,
		Chat = function() end,
	}
	M.PolicyService = {
		GetPolicyInfoForPlayerAsync = function()
			return { AreAdsAllowed = true, ArePaidRandomItemsRestricted = false, AllowedExternalLinkReferences = {}, IsPaidItemTradingAllowed = true, IsSubjectToChinaPolicies = false, IsContentSharingAllowed = true }
		end,
	}
	M.LocalizationService = {
		GetTranslatorForPlayerAsync = function()
			return B.objet("Translator", {
				LocaleId = "fr-ca",
				Translate = function(_, _, t)
					return t
				end,
				FormatByKey = function(_, k)
					return k
				end,
			})
		end,
		GetCountryRegionForPlayerAsync = function()
			return "CA"
		end,
	}
	M.BadgeService = {
		AwardBadge = function(self, uid, id)
			R.journaliser(string.format("Badge %s donné au joueur %s", tostring(id), tostring(uid)))
			return true
		end,
		UserHasBadgeAsync = function()
			return false
		end,
		GetBadgeInfoAsync = function(self, id)
			return { Name = "Badge " .. tostring(id), IsEnabled = true, Description = "" }
		end,
	}
	M.TeleportService = {
		Teleport = function(self, place, joueur)
			R.journaliser("Téléportation demandée vers la place " .. tostring(place))
		end,
		TeleportAsync = function(self, place, joueurs)
			R.journaliser("Téléportation demandée vers la place " .. tostring(place))
		end,
		TeleportToPlaceInstance = function(self, place)
			R.journaliser("Téléportation demandée vers la place " .. tostring(place))
		end,
		ReserveServer = function()
			return "serveur-reserve", "id"
		end,
		GetLocalPlayerTeleportData = function()
			return nil
		end,
		SetTeleportGui = function() end,
	}
	local abonnes = {}
	M.MessagingService = {
		PublishAsync = function(self, sujet, msg)
			for _, f in abonnes[sujet] or {} do
				H.task.defer(f, { Data = msg, Sent = H.maintenant })
			end
		end,
		SubscribeAsync = function(self, sujet, f)
			abonnes[sujet] = abonnes[sujet] or {}
			table.insert(abonnes[sujet], f)
			return { Disconnect = function() end }
		end,
	}
	M.PhysicsService = {
		RegisterCollisionGroup = function() end,
		UnregisterCollisionGroup = function() end,
		CollisionGroupSetCollidable = function() end,
		CollisionGroupsAreCollidable = function()
			return true
		end,
		IsCollisionGroupRegistered = function()
			return true
		end,
		GetRegisteredCollisionGroups = function()
			return {}
		end,
		CreateCollisionGroup = function()
			return 1
		end,
		SetPartCollisionGroup = function(self, p, g)
			p.CollisionGroup = g
		end,
		GetMaxCollisionGroups = function()
			return 32
		end,
	}
	M.PathfindingService = {
		CreatePath = function(self, params)
			local p = B.creer("Path")
			DATA[p].props.Status = Enum.PathStatus.NoPath
			return p
		end,
		FindPathAsync = function(self, a, b)
			local p = M.PathfindingService.CreatePath(self)
			M.Path.ComputeAsync(p, a, b)
			return p
		end,
	}
	M.Path = {
		ComputeAsync = function(self, a, b)
			local d = DATA[self]
			d.points = { B.typesExtra.etape(a), B.typesExtra.etape(a:Lerp(b, 0.5)), B.typesExtra.etape(b) }
			d.props.Status = Enum.PathStatus.Success
		end,
		GetWaypoints = function(self)
			return DATA[self].points or {}
		end,
		CheckOcclusionAsync = function()
			return -1
		end,
	}
	M.StarterGui = {
		SetCoreGuiEnabled = function() end,
		GetCoreGuiEnabled = function()
			return true
		end,
		SetCore = function() end,
		GetCore = function()
			return nil
		end,
	}
	M.GuiService = {
		GetGuiInset = function()
			return Vector2.new(0, 58), Vector2.zero
		end,
		IsTenFootInterface = function()
			return false
		end,
		AddSelectionParent = function() end,
	}
	M.Teams = {
		GetTeams = function(self)
			local t = {}
			for _, e in DATA[self].enfants do
				if DATA[e].classe == "Team" then
					t[#t + 1] = e
				end
			end
			return t
		end,
	}
	M.Team = {
		GetPlayers = function(self)
			local t = {}
			for _, j in B.listeJoueurs() do
				if DATA[j].props.Team == self then
					t[#t + 1] = j
				end
			end
			return t
		end,
	}
	M.Lighting = {
		GetMinutesAfterMidnight = function(self)
			local h = tonumber((tostring(B.lire(self, "TimeOfDay")):match("^(%d+)"))) or 14
			return h * 60
		end,
		SetMinutesAfterMidnight = function(self, m)
			self.ClockTime = (m / 60) % 24
		end,
		GetSunDirection = function()
			return Vector3.new(0.5, 0.7, 0.5).Unit
		end,
		GetMoonDirection = function()
			return Vector3.new(-0.5, 0.7, -0.5).Unit
		end,
	}
	M.DataModel = {
		GetService = function(self, nom)
			return B.service(nom, 2)
		end,
		FindService = function(self, nom)
			return B.services[nom]
		end,
		BindToClose = function(self, f)
			table.insert(B.fermeture, { f = f, ctx = H.ctx(), script = H.scriptCourant() })
		end,
		IsLoaded = function()
			return true
		end,
		GetJobsInfo = function()
			return {}
		end,
		Shutdown = function() end,
	}
	M.DataModel.getService = M.DataModel.GetService
	M.DataModel.service = M.DataModel.GetService
	EV.DataModel = { Loaded = true, Close = true }
	G.DataModel = {
		PlaceId = function()
			return B.reglages.placeId or 0
		end,
		GameId = function()
			return B.reglages.placeId or 0
		end,
		JobId = function()
			return "bac-a-sable"
		end,
		CreatorId = function()
			return 1
		end,
		PlaceVersion = function()
			return 1
		end,
		Workspace = function()
			return B.workspace
		end,
		Lighting = function()
			return B.services.Lighting
		end,
	}
	M.ProximityPromptService = {}
	M.MemoryStoreService = {
		GetSortedMap = function(self, nom)
			local donnees = {}
			return B.objet("MemoryStoreSortedMap", {
				GetAsync = function(_, k)
					return donnees[k]
				end,
				SetAsync = function(_, k, v)
					donnees[k] = v
					return true
				end,
				UpdateAsync = function(_, k, f)
					donnees[k] = f(donnees[k])
					return donnees[k]
				end,
				RemoveAsync = function(_, k)
					donnees[k] = nil
				end,
				GetRangeAsync = function()
					local t = {}
					for k, v in donnees do
						t[#t + 1] = { key = k, value = v }
					end
					return t
				end,
			})
		end,
		GetQueue = function(self, nom)
			local file = {}
			return B.objet("MemoryStoreQueue", {
				AddAsync = function(_, v)
					table.insert(file, v)
				end,
				ReadAsync = function(_, n)
					local t = {}
					for i = 1, math.min(n or 1, #file) do
						t[i] = file[i]
					end
					return t, "id"
				end,
				RemoveAsync = function()
					table.remove(file, 1)
				end,
			})
		end,
		GetHashMap = function(self, nom)
			return M.MemoryStoreService.GetSortedMap(self, nom)
		end,
	}

	------------------------------------------------------------------ interface (taille et position calculées)
	G.GuiBase2d = {
		AbsoluteSize = function(i, d)
			return B.tailleAbsolue(i)
		end,
		AbsolutePosition = function(i, d)
			return B.positionAbsolue(i)
		end,
		AbsoluteRotation = function()
			return 0
		end,
	}
	G.LayerCollector = {
		AbsoluteSize = function()
			return Vector2.new(1280, 720)
		end,
		AbsolutePosition = function()
			return Vector2.zero
		end,
	}
	function B.tailleAbsolue(i)
		local d = DATA[i]
		local p = d.parent
		local tp = Vector2.new(1280, 720)
		if p and A.estUn(DATA[p].classe, "GuiBase2d") then
			tp = B.tailleAbsolue(p)
		end
		if A.estUn(d.classe, "LayerCollector") then
			return Vector2.new(1280, 720)
		end
		local s = d.props.Size or UDim2.new()
		return Vector2.new(s.X.Scale * tp.X + s.X.Offset, s.Y.Scale * tp.Y + s.Y.Offset)
	end
	function B.positionAbsolue(i)
		local d = DATA[i]
		if A.estUn(d.classe, "LayerCollector") then
			return Vector2.zero
		end
		local p = d.parent
		local pp, tp = Vector2.zero, Vector2.new(1280, 720)
		if p and A.estUn(DATA[p].classe, "GuiBase2d") then
			pp, tp = B.positionAbsolue(p), B.tailleAbsolue(p)
		end
		local pos = d.props.Position or UDim2.new()
		local t = B.tailleAbsolue(i)
		local ap = d.props.AnchorPoint or Vector2.zero
		return pp + Vector2.new(pos.X.Scale * tp.X + pos.X.Offset, pos.Y.Scale * tp.Y + pos.Y.Offset) - Vector2.new(ap.X * t.X, ap.Y * t.Y)
	end
	M.GuiObject = {
		TweenPosition = function(self, pos, dir, style, temps, ecraser, rappel)
			local tw = M.TweenService.Create(nil, self, B.typesExtra.TweenInfo.new(temps or 1, style or Enum.EasingStyle.Quad, dir or Enum.EasingDirection.Out), { Position = pos })
			M.Tween.Play(tw)
			if rappel then
				B.signal(tw, "Completed"):Connect(rappel)
			end
			return true
		end,
		TweenSize = function(self, taille, dir, style, temps, ecraser, rappel)
			local tw = M.TweenService.Create(nil, self, B.typesExtra.TweenInfo.new(temps or 1, style or Enum.EasingStyle.Quad, dir or Enum.EasingDirection.Out), { Size = taille })
			M.Tween.Play(tw)
			if rappel then
				B.signal(tw, "Completed"):Connect(rappel)
			end
			return true
		end,
		TweenSizeAndPosition = function(self, taille, pos, dir, style, temps)
			local tw = M.TweenService.Create(nil, self, B.typesExtra.TweenInfo.new(temps or 1, style or Enum.EasingStyle.Quad, dir or Enum.EasingDirection.Out), { Size = taille, Position = pos })
			M.Tween.Play(tw)
			return true
		end,
	}
	EV.GuiButton = { Activated = true, MouseButton1Click = true, MouseButton1Down = true, MouseButton1Up = true, MouseButton2Click = true }
	EV.GuiObject = { MouseEnter = true, MouseLeave = true, InputBegan = true, InputEnded = true }
	EV.TextBox = { FocusLost = true, Focused = true }
	M.TextBox = {
		CaptureFocus = function() end,
		ReleaseFocus = function() end,
		IsFocused = function()
			return false
		end,
	}
	M.UIGridStyleLayout = {
		ApplyLayout = function() end,
	}
	G.UIListLayout = {
		AbsoluteContentSize = function(i, d)
			return Vector2.new(200, 200)
		end,
	}
	G.UIGridLayout = G.UIListLayout
	G.ScrollingFrame = {
		AbsoluteCanvasSize = function(i, d)
			return B.tailleAbsolue(i)
		end,
		AbsoluteWindowSize = function(i)
			return B.tailleAbsolue(i)
		end,
	}
	G.TextLabel = {
		TextBounds = function(i, d)
			return Vector2.new(#tostring(d.props.Text or "") * 7, d.props.TextSize or 14)
		end,
		TextFits = function()
			return true
		end,
	}
	G.TextButton = G.TextLabel
	G.TextBox = G.TextLabel

	-- maillages modifiables (EditableMesh) : on garde les sommets et les faces, rien n'est dessiné
	local function nouveauMaillage()
		local em = B.creer("EditableMesh")
		local d = DATA[em]
		d.v, d.c, d.a, d.n, d.uv, d.f = {}, {}, {}, {}, {}, {}
		d.nid = 0
		return em
	end
	local function id(d)
		d.nid += 1
		return d.nid
	end
	M.EditableMesh = {
		AddVertex = function(self, p)
			local d = DATA[self]
			local i = id(d)
			d.v[i] = p
			return i
		end,
		AddColor = function(self, c, a)
			local d = DATA[self]
			local i = id(d)
			d.c[i], d.a[i] = c, a or 1
			return i
		end,
		AddNormal = function(self, n)
			local d = DATA[self]
			local i = id(d)
			d.n[i] = n or Vector3.yAxis
			return i
		end,
		AddUV = function(self, uv)
			local d = DATA[self]
			local i = id(d)
			d.uv[i] = uv
			return i
		end,
		AddTriangle = function(self, a, b, c)
			local d = DATA[self]
			if not (d.v[a] and d.v[b] and d.v[c]) then
				error("AddTriangle: invalid vertex id", 2)
			end
			local i = id(d)
			d.f[i] = { a, b, c }
			return i
		end,
		SetPosition = function(self, i, p)
			local d = DATA[self]
			if not d.v[i] then
				error("SetPosition: invalid vertex id", 2)
			end
			d.v[i] = p
		end,
		GetPosition = function(self, i)
			return DATA[self].v[i]
		end,
		SetColor = function(self, i, c)
			DATA[self].c[i] = c
		end,
		GetColor = function(self, i)
			return DATA[self].c[i]
		end,
		SetColorAlpha = function(self, i, a)
			DATA[self].a[i] = a
		end,
		GetColorAlpha = function(self, i)
			return DATA[self].a[i]
		end,
		SetNormal = function(self, i, n)
			DATA[self].n[i] = n
		end,
		SetUV = function(self, i, uv)
			DATA[self].uv[i] = uv
		end,
		SetFaceColors = function() end,
		SetFaceNormals = function() end,
		SetFaceUVs = function() end,
		SetFaceVertices = function(self, f, l)
			DATA[self].f[f] = l
		end,
		GetVertices = function(self)
			local t = {}
			for i in DATA[self].v do
				t[#t + 1] = i
			end
			return t
		end,
		GetFaces = function(self)
			local t = {}
			for i in DATA[self].f do
				t[#t + 1] = i
			end
			return t
		end,
		GetFaceVertices = function(self, f)
			return DATA[self].f[f]
		end,
		RemoveFace = function(self, f)
			DATA[self].f[f] = nil
		end,
		RemoveUnused = function()
			return {}
		end,
		ResetNormal = function() end,
		Destroy = function(self)
			B.detruire(self)
		end,
		GetSize = function(self)
			local mn, mx = nil, nil
			for _, p in DATA[self].v do
				mn = mn and mn:Min(p) or p
				mx = mx and mx:Max(p) or p
			end
			return mn and (mx - mn) or Vector3.zero
		end,
		GetCenter = function(self)
			local mn, mx = nil, nil
			for _, p in DATA[self].v do
				mn = mn and mn:Min(p) or p
				mx = mx and mx:Max(p) or p
			end
			return mn and (mn + mx) / 2 or Vector3.zero
		end,
	}
	M.AssetService = {
		CreateEditableMesh = function()
			return nouveauMaillage()
		end,
		CreateEditableMeshAsync = function()
			return nouveauMaillage()
		end,
		CreateMeshPartAsync = function(self, contenu)
			local m = B.creer("MeshPart")
			local o = type(contenu) == "table" and rawget(contenu, "Object")
			if o and DATA[o] and DATA[o].v then
				local t = M.EditableMesh.GetSize(o)
				t = Vector3.new(math.max(t.X, 0.05), math.max(t.Y, 0.05), math.max(t.Z, 0.05))
				DATA[m].props.Size = t
				DATA[m].props.MeshSize = t
			end
			return m
		end,
		CreateEditableImage = function(self, opts)
			return B.creer("EditableImage")
		end,
	}

	-- effets visuels : acceptés sans rien dessiner
	M.ParticleEmitter = { Emit = function() end, Clear = function() end, FastForward = function() end }
	M.Trail = { Clear = function() end }
	M.Beam = { SetTextureOffset = function() end }
	M.Highlight = {}

	-- Terrain : les remplissages servent de sol approximatif (boîtes invisibles), rien n'est dessiné
	M.Terrain = {
		FillBlock = function(self, cf, taille, mat)
			Mo.ajouterTerrain(cf, taille, mat)
		end,
		FillBall = function(self, centre, rayon, mat)
			Mo.ajouterTerrain(CFrame.new(centre), Vector3.new(2 * rayon, 2 * rayon, 2 * rayon), mat, true)
		end,
		FillCylinder = function(self, cf, hauteur, rayon, mat)
			Mo.ajouterTerrain(cf, Vector3.new(2 * rayon, hauteur, 2 * rayon), mat)
		end,
		FillWedge = function(self, cf, taille, mat)
			Mo.ajouterTerrain(cf, taille, mat)
		end,
		FillCapsule = function(self, cf, rayon, longueur, mat)
			Mo.ajouterTerrain(cf, Vector3.new(2 * rayon, longueur + 2 * rayon, 2 * rayon), mat)
		end,
		FillRegion = function(self, region, res, mat)
			Mo.ajouterTerrain(region.CFrame, region.Size, mat)
		end,
		Clear = function()
			Mo.viderTerrain()
		end,
	}
	for _, n in { "ReplaceMaterial", "WriteVoxels", "PasteRegion", "SetMaterialColor" } do
		M.Terrain[n] = function()
			R.nonSimule("méthode", "Terrain", n .. " (relief non simulé)", B.ouSuisJe())
		end
	end
	M.Terrain.ReadVoxels = function()
		return {}, {}
	end
	M.Terrain.GetMaterialColor = function()
		return roblox.Color3.new(0.5, 0.5, 0.5)
	end
	M.Terrain.CellCenterToWorld = function(self, x, y, z)
		return Vector3.new(x * 4 + 2, y * 4 + 2, z * 4 + 2)
	end
	M.Terrain.WorldToCell = function(self, p)
		return Vector3.new(p.X // 4, p.Y // 4, p.Z // 4)
	end
end
