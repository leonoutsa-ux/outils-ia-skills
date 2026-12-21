-- Le cœur : l'arbre d'Instances (propriétés, enfants, événements, attributs, étiquettes).
local roblox = require("@lune/roblox")
return function(B)
	local A, R, H = B.api, B.rapport, B.horloge
	local Signal = B.Signal
	local TYPES = B.TYPES
	local DATA = {}
	B.DATA = DATA
	local M, G, S, EV = {}, {}, {}, {}
	B.M, B.G, B.S, B.EV = M, G, S, EV
	local Inst = {} -- métatable des instances
	B.ProtoInstance = Inst
	local Enum = B.Enum
	local VIDE = table.freeze({})

	-- contextes clients ne voient pas ces conteneurs
	B.cacheAuxClients = setmetatable({}, { __mode = "k" })
	-- Chaque joueur peut changer le monde chez lui seulement (comme dans Roblox) :
	-- ces changements locaux sont des « ombres » rangées par contexte client.
	B.nbOmbres = 0
	B.nbCreesClient = 0
	local function enfantsVisibles(d, inst)
		local ctx = H.ctx()
		local client = ctx and ctx.client
		if client and B.cacheAuxClients[inst] then
			return VIDE
		end
		if B.nbOmbres == 0 and B.nbCreesClient == 0 then
			return d.enfants
		end
		local liste = d.enfants
		local res = nil
		for i, e in liste do
			local de = DATA[e]
			local garder = true
			if de.ctxCreateur and de.ctxCreateur ~= ctx then
				garder = false
			elseif client and de.ombres then
				local o = de.ombres[ctx]
				if o and o.aParent and o.parent ~= inst then
					garder = false
				end
			end
			if not garder and not res then
				res = table.move(liste, 1, i - 1, 1, {})
			elseif garder and res then
				res[#res + 1] = e
			end
		end
		local ajouts = client and d.ajouts and d.ajouts[ctx]
		if ajouts and next(ajouts) then
			res = res or table.clone(liste)
			for e in ajouts do
				res[#res + 1] = e
			end
		end
		return res or liste
	end
	B.enfantsVisibles = enfantsVisibles

	-- résolution d'un membre (mise en cache par classe)
	local resolu = {}
	local function chercherTable(T, classe, cle)
		for _, n in A.chaine(classe) do
			local t = T[n]
			if t and t[cle] ~= nil then
				return t[cle]
			end
		end
		return nil
	end
	local function resoudre(classe, cle)
		local rc = resolu[classe]
		if not rc then
			rc = {}
			resolu[classe] = rc
		end
		local r = rc[cle]
		if r ~= nil then
			return r
		end
		local g = chercherTable(G, classe, cle)
		local m = chercherTable(M, classe, cle)
		local mb = A.membre(classe, cle)
		if g then
			r = { "g", g }
		elseif m then
			r = { "m", m }
		elseif mb and mb[1] == "p" then
			r = { "p", mb[2] }
		elseif mb and mb[1] == "f" then
			-- alias en minuscule d'une méthode connue (findFirstChild, clone...)
			local maj = cle:sub(1, 1):upper() .. cle:sub(2)
			local m2 = maj ~= cle and chercherTable(M, classe, maj)
			if m2 then
				r = { "m", m2 }
			else
				local nomClasse = mb[3]
				r = {
					"m",
					function(self, ...)
						R.nonSimule("méthode", nomClasse, cle, B.ouSuisJe())
						return nil
					end,
				}
			end
		elseif mb and mb[1] == "e" then
			r = { "e", mb[3] }
		elseif mb and mb[1] == "c" then
			r = { "c" }
		else
			r = false
		end
		rc[cle] = r
		return r
	end
	B.resoudre = resoudre

	function B.signal(inst, nom)
		local d = DATA[inst]
		local s = d.sig[nom]
		if not s then
			local classeDef = A.membre(d.classe, nom)
			classeDef = classeDef and classeDef[3] or d.classe
			local implemente = chercherTable(EV, d.classe, nom)
			s = Signal.nouveau(inst, nom)
			if not implemente then
				s._surConnexion = function()
					R.nonSimule("événement", classeDef, nom, B.ouSuisJe())
				end
			elseif type(implemente) == "table" then
				for k, v in implemente do
					s[k] = v
				end
			end
			d.sig[nom] = s
			if B.surNouveauSignal then
				B.surNouveauSignal(inst, nom, s)
			end
		end
		return s
	end
	-- déclenche un événement seulement si quelqu'un écoute
	function B.emettre(inst, nom, ...)
		local d = DATA[inst]
		local s = d and d.sig[nom]
		if s then
			s:Fire(...)
		end
	end
	function B.emettrePour(ctx, inst, nom, ...)
		local d = DATA[inst]
		local s = d and d.sig[nom]
		if s then
			s:FirePour(ctx, ...)
		end
	end

	function B.nomComplet(inst)
		local morceaux = {}
		local i = inst
		while i do
			local d = DATA[i]
			if not d or d.classe == "DataModel" then
				break
			end
			table.insert(morceaux, 1, d.props.Name)
			i = d.parent
		end
		return table.concat(morceaux, ".")
	end
	function B.ouSuisJe()
		local s = H.scriptCourant()
		return s and B.nomComplet(s) or ""
	end

	-- lecture brute d'une propriété (valeur posée ou défaut)
	local function brut(d, cle)
		local v = d.props[cle]
		if v ~= nil then
			return v
		end
		return A.defauts(d.classe)[cle]
	end
	B.lire = function(inst, cle)
		return brut(DATA[inst], cle)
	end

	local function convertirEnum(nomEnum, v)
		local okE, e = pcall(function()
			return (Enum :: any)[nomEnum]
		end)
		if not okE or not e then
			return v
		end
		if typeof(v) == "EnumItem" then
			return v
		end
		if type(v) == "string" then
			local ok, it = pcall(function()
				return e[v]
			end)
			if ok and it then
				return it
			end
		elseif type(v) == "number" then
			local ok, it = pcall(function()
				return e:FromValue(v)
			end)
			if ok and it then
				return it
			end
		end
		error(string.format("Invalid value for enum %s", nomEnum), 4)
	end

	local typesNum = { int = true, int64 = true, float = true, double = true }
	local function verifierType(info, cle, v, classe)
		local t, cat = info[1], info[2]
		if v == nil then
			if cat == "Class" then
				return nil
			end
			error(string.format("Unable to assign property %s. Property is not nullable", cle), 4)
		end
		if cat == "Primitive" then
			if typesNum[t] then
				local n = tonumber(v)
				if n == nil then
					error(string.format("Unable to assign property %s. number expected, got %s", cle, typeof(v)), 4)
				end
				if t == "int" or t == "int64" then
					n = math.floor(n)
				end
				return n
			elseif t == "bool" then
				return not not v
			elseif t == "string" then
				if type(v) == "number" then
					return tostring(v)
				end
				if type(v) ~= "string" then
					error(string.format("Unable to assign property %s. string expected, got %s", cle, typeof(v)), 4)
				end
			end
			return v
		elseif cat == "Enum" then
			return convertirEnum(t, v)
		elseif cat == "Class" then
			if TYPES[v] ~= "Instance" then
				error(string.format("Unable to assign property %s. Object expected, got %s", cle, typeof(v)), 4)
			end
			return v
		elseif cat == "DataType" then
			local tv = typeof(v)
			if (t == "Content" or t == "ContentId") and (type(v) == "string" or tv == "Content") then
				return v
			end
			if tv ~= t and not (t == "Content") and not (t == "ContentId") then
				error(string.format("Unable to assign property %s. %s expected, got %s", cle, t, tv), 4)
			end
			return v
		end
		return v
	end

	-- écriture d'une propriété + événements Changed
	local function ecrire(inst, cle, v)
		local d = DATA[inst]
		local avant = d.props[cle]
		if avant == nil then
			avant = A.defauts(d.classe)[cle]
		end
		d.props[cle] = v
		if avant ~= v then
			if d.sig.Changed then
				if d.estValeur then
					if cle == "Value" then
						d.sig.Changed:Fire(v)
					end
				else
					d.sig.Changed:Fire(cle)
				end
			end
			local ps = d.psig and d.psig[cle]
			if ps then
				ps:Fire()
			end
			if d.surChange then
				d.surChange(inst, cle, v, avant)
			end
		end
	end
	B.ecrire = ecrire

	local function ombreLue(d)
		local ctx = H.ctx()
		return ctx and ctx.client and d.ombres[ctx] or nil
	end
	B.ombreLue = ombreLue
	-- valeur d'une propriété vue depuis le contexte courant
	function B.vue(d, cle)
		if d.ombres then
			local o = ombreLue(d)
			if o then
				local v = o.props[cle]
				if v ~= nil then
					return v
				end
			end
		end
		return brut(d, cle)
	end
	Inst.__index = function(inst, cle)
		local d = DATA[inst]
		if d.ombres then
			local o = ombreLue(d)
			if o then
				if cle == "Parent" and o.aParent then
					return o.parent
				end
				local v = o.props[cle]
				if v ~= nil then
					return v
				end
			end
		end
		if cle == "Name" then
			return d.props.Name
		elseif cle == "Parent" then
			local p = d.parent
			if p and B.cacheAuxClients[p] then
				local ctx = H.ctx()
				if ctx and ctx.client then
					return nil
				end
			end
			return p
		elseif cle == "ClassName" then
			return d.classe
		end
		local r = resoudre(d.classe, cle)
		if r then
			local k = r[1]
			if k == "p" then
				return brut(d, cle)
			elseif k == "m" then
				return r[2]
			elseif k == "g" then
				return r[2](inst, d)
			elseif k == "e" then
				return B.signal(inst, cle)
			elseif k == "c" then
				return d.rappels and d.rappels[cle]
			end
		end
		if type(cle) == "string" then
			for _, e in enfantsVisibles(d, inst) do
				if DATA[e].props.Name == cle then
					return e
				end
			end
		end
		error(string.format("%s is not a valid member of %s \"%s\"", tostring(cle), d.classe, B.nomComplet(inst)), 2)
	end

	Inst.__newindex = function(inst, cle, v)
		local d = DATA[inst]
		local ctx = H.ctx()
		if ctx and ctx.client and not B.partage(inst, d, ctx, cle) then
			B.ecrireOmbre(inst, d, ctx, cle, v)
			return
		end
		if d.verrouille and cle == "Parent" then
			error(string.format("The Parent property of %s is locked, current parent: NULL, new parent %s", d.props.Name, v and DATA[v] and DATA[v].props.Name or "NULL"), 2)
		end
		if cle == "Parent" then
			if v ~= nil and TYPES[v] ~= "Instance" then
				error("Unable to assign property Parent. Object expected, got " .. typeof(v), 2)
			end
			B.definirParent(inst, v)
			return
		elseif cle == "Name" then
			v = tostring(v)
			ecrire(inst, "Name", v)
			return
		end
		local setter = chercherTable(S, d.classe, cle)
		if setter then
			setter(inst, d, v)
			return
		end
		local r = resoudre(d.classe, cle)
		if r and r[1] == "p" then
			local info = r[2]
			if info[3] == 1 then
				error(string.format("Unable to assign property %s. Property is read only", cle), 2)
			end
			ecrire(inst, cle, verifierType(info, cle, v, d.classe))
			return
		elseif r and r[1] == "c" then
			d.rappels = d.rappels or {}
			d.rappels[cle] = v
			if d.surRappel then
				d.surRappel(inst, cle, v)
			end
			return
		elseif r and r[1] == "g" then
			error(string.format("Unable to assign property %s. Property is read only", cle), 2)
		end
		error(string.format("%s is not a valid member of %s \"%s\"", tostring(cle), d.classe, B.nomComplet(inst)), 2)
	end
	Inst.__tostring = function(inst)
		return DATA[inst].props.Name
	end
	Inst.__metatable = "The metatable is locked"

	-- création
	local surCreation = {}
	B.surCreation = surCreation -- surCreation[classe] = function(inst, d)
	function B.creer(classe)
		local inst = setmetatable({}, Inst)
		local d = { classe = classe, props = { Name = classe }, enfants = {}, sig = {}, attrs = {}, tags = {} }
		DATA[inst] = d
		local ctxC = B.horloge and B.horloge.ctx()
		if ctxC and ctxC.client then
			d.ctxCreateur = ctxC
			B.nbCreesClient += 1
		end
		TYPES[inst] = "Instance"
		d.estValeur = A.estUn(classe, "ValueBase")
		for _, n in A.chaine(classe) do
			local f = surCreation[n]
			if f then
				f(inst, d)
			end
		end
		return inst
	end

	-- changement de parent avec tous les événements
	local function estDescendantDe(i, a)
		local p = DATA[i].parent
		while p do
			if p == a then
				return true
			end
			p = DATA[p].parent
		end
		return false
	end
	B.estDescendantDe = estDescendantDe
	local function pourChaqueDescendant(inst, f)
		for _, e in DATA[inst].enfants do
			f(e)
			pourChaqueDescendant(e, f)
		end
	end
	B.pourChaqueDescendant = pourChaqueDescendant

	B.surEntreeMonde = {} -- appelées quand une instance entre dans game
	B.surSortieMonde = {}
	function B.dansJeu(inst)
		local i = inst
		while i do
			if i == B.game then
				return true
			end
			i = DATA[i].parent
		end
		return false
	end

	function B.definirParent(inst, nouveau)
		local d = DATA[inst]
		local ancien = d.parent
		if ancien == nouveau then
			return
		end
		if nouveau == inst or (nouveau and estDescendantDe(nouveau, inst)) then
			error(string.format("Attempt to set parent of %s to %s would result in circular reference", B.nomComplet(inst), B.nomComplet(nouveau)), 3)
		end
		local etaitDansJeu = B.dansJeu(inst)
		if ancien then
			local da = DATA[ancien]
			-- DescendantRemoving sur les ancêtres
			local a = ancien
			while a do
				local s = DATA[a].sig.DescendantRemoving
				if s then
					s:Fire(inst)
					pourChaqueDescendant(inst, function(e)
						s:Fire(e)
					end)
				end
				a = DATA[a].parent
			end
			local i = table.find(da.enfants, inst)
			if i then
				table.remove(da.enfants, i)
			end
		end
		d.parent = nouveau
		if nouveau then
			table.insert(DATA[nouveau].enfants, inst)
		end
		local estDansJeu = B.dansJeu(inst)
		if etaitDansJeu and not estDansJeu then
			for _, f in B.surSortieMonde do
				f(inst)
			end
		end
		if ancien then
			B.emettre(ancien, "ChildRemoved", inst)
		end
		-- AncestryChanged sur l'instance et ses descendants
		B.emettre(inst, "AncestryChanged", inst, nouveau)
		pourChaqueDescendant(inst, function(e)
			B.emettre(e, "AncestryChanged", inst, nouveau)
		end)
		if d.sig.Changed and not d.estValeur then
			d.sig.Changed:Fire("Parent")
		end
		if d.psig and d.psig.Parent then
			d.psig.Parent:Fire()
		end
		if nouveau then
			B.emettre(nouveau, "ChildAdded", inst)
			local a = nouveau
			while a do
				local s = DATA[a].sig.DescendantAdded
				if s then
					s:Fire(inst)
					pourChaqueDescendant(inst, function(e)
						s:Fire(e)
					end)
				end
				a = DATA[a].parent
			end
		end
		if estDansJeu and not etaitDansJeu then
			for _, f in B.surEntreeMonde do
				f(inst)
			end
		end
		if B.surReparentage then
			B.surReparentage(inst, ancien, nouveau)
		end
	end

	function B.detruire(inst)
		local d = DATA[inst]
		if d.detruit then
			return
		end
		B.emettre(inst, "Destroying")
		for _, e in table.clone(d.enfants) do
			B.detruire(e)
		end
		d.verrouille = false
		B.definirParent(inst, nil)
		d.verrouille = true
		d.detruit = true
		if d.surDestruction then
			d.surDestruction(inst, d)
		end
		for _, s in d.sig do
			s:ToutDeconnecter()
		end
		if d.psig then
			for _, s in d.psig do
				s:ToutDeconnecter()
			end
		end
		if d.asig then
			for _, s in d.asig do
				s:ToutDeconnecter()
			end
		end
	end

	function B.cloner(inst, table_)
		local correspondance = table_ or {}
		local function copier(i)
			local d = DATA[i]
			if d.props.Archivable == false then
				return nil
			end
			local n = B.creer(d.classe)
			local dn = DATA[n]
			for k, v in d.props do
				dn.props[k] = v
			end
			for k, v in d.attrs do
				dn.attrs[k] = v
			end
			for k in d.tags do
				dn.tags[k] = true
				B.ajouterTag(n, k)
			end
			dn.source = d.source
			dn.rappels = nil
			if d.copierExtra then
				d.copierExtra(i, n)
			end
			correspondance[i] = n
			for _, e in d.enfants do
				local c = copier(e)
				if c then
					dn.enfants[#dn.enfants + 1] = c
					DATA[c].parent = n
				end
			end
			return n
		end
		local racine = copier(inst)
		-- remettre les références internes (soudures, PrimaryPart, ObjectValue...)
		for ancien, neuf in correspondance do
			local dn = DATA[neuf]
			for k, v in dn.props do
				if TYPES[v] == "Instance" and correspondance[v] then
					dn.props[k] = correspondance[v]
				end
			end
		end
		for _, neuf in correspondance do
			local dn = DATA[neuf]
			if dn.apresClone then
				dn.apresClone(neuf, dn)
			end
		end
		return racine
	end

	-- étiquettes (CollectionService)
	B.tags = {} -- nom -> set
	function B.ajouterTag(inst, tag)
		local t = B.tags[tag]
		if not t then
			t = {}
			B.tags[tag] = t
		end
		t[inst] = true
		DATA[inst].tags[tag] = true
	end

	------------------------------------------------------------------ ce qu'un client peut changer pour tout le monde
	local function dansPersoDe(inst, joueur)
		local perso = joueur and DATA[joueur].props.Character
		if not perso then
			return false
		end
		return inst == perso or estDescendantDe(inst, perso)
	end
	local physique = { CFrame = true, Position = true, Orientation = true, Rotation = true, AssemblyLinearVelocity = true, Velocity = true, AssemblyAngularVelocity = true }
	function B.partage(inst, d, ctx, cle)
		if d.ctxCreateur == ctx then
			return true
		end
		local j = ctx.joueur
		if not j then
			return true
		end
		-- son interface, ses scripts, son sac : personne d'autre ne les voit
		local p = inst
		while p do
			local dp = DATA[p]
			if dp.parent == j and (dp.classe == "PlayerGui" or dp.classe == "PlayerScripts" or dp.classe == "Backpack") then
				return true
			end
			p = dp.parent
		end
		-- son personnage : le mouvement est envoyé au serveur (le client en est propriétaire), le reste non
		if dansPersoDe(inst, j) then
			if A.estUn(d.classe, "BasePart") then
				return physique[cle] == true or cle == "Parent"
			end
			if d.classe == "Humanoid" then
				return cle ~= "Health" and cle ~= "MaxHealth"
			end
			return cle ~= "Value"
		end
		return false
	end
	local avertis = {}
	local function avertirLocal(inst, d, ctx, quoi)
		local k = quoi .. B.nomComplet(inst)
		if avertis[k] then
			return
		end
		avertis[k] = true
		R.avertir(string.format("Un script client change %s de %s : seul ce joueur le voit, le serveur et les autres joueurs non", quoi, B.nomComplet(inst)), B.ouSuisJe() .. " [" .. ctx.nom .. "]")
	end
	B.avertirLocal = avertirLocal
	local function ombre(d, ctx)
		d.ombres = d.ombres or {}
		local o = d.ombres[ctx]
		if not o then
			o = { props = {}, attrs = {} }
			d.ombres[ctx] = o
			B.nbOmbres += 1
		end
		return o
	end
	B.ombre = ombre
	function B.ecrireOmbre(inst, d, ctx, cle, v)
		local o = ombre(d, ctx)
		if cle == "Parent" then
			if v ~= nil and TYPES[v] ~= "Instance" then
				error("Unable to assign property Parent. Object expected, got " .. typeof(v), 3)
			end
			local ancien
			if o.aParent then
				ancien = o.parent
			else
				ancien = d.parent
			end
			if ancien == v then
				return
			end
			if ancien and DATA[ancien].ajouts and DATA[ancien].ajouts[ctx] then
				DATA[ancien].ajouts[ctx][inst] = nil
			end
			if v == d.parent then
				o.aParent = false
				o.parent = nil
			else
				o.aParent = true
				o.parent = v
				if v then
					local dv = DATA[v]
					dv.ajouts = dv.ajouts or {}
					dv.ajouts[ctx] = dv.ajouts[ctx] or {}
					dv.ajouts[ctx][inst] = true
				end
			end
			if ancien then
				B.emettrePour(ctx, ancien, "ChildRemoved", inst)
			end
			B.emettrePour(ctx, inst, "AncestryChanged", inst, v)
			if v then
				B.emettrePour(ctx, v, "ChildAdded", inst)
			end
			return
		end
		local r = resoudre(d.classe, cle)
		local valeur = v
		if cle == "Name" then
			valeur = tostring(v)
		elseif r and r[1] == "p" then
			if r[2][3] == 1 then
				error(string.format("Unable to assign property %s. Property is read only", cle), 3)
			end
			valeur = verifierType(r[2], cle, v, d.classe)
		elseif r and r[1] == "g" and A.estUn(d.classe, "BasePart") and (cle == "Position" or cle == "Orientation" or cle == "Rotation") then
			local cf = B.vue(d, "CFrame") or roblox.CFrame.identity
			if cle == "Position" then
				valeur = cf.Rotation + v
			else
				valeur = roblox.CFrame.new(cf.Position) * roblox.CFrame.fromOrientation(math.rad(v.X), math.rad(v.Y), math.rad(v.Z))
			end
			cle = "CFrame"
		elseif r and r[1] == "c" then
			d.rappels = d.rappels or {}
			d.rappels[cle] = v
			return
		elseif not r then
			error(string.format("%s is not a valid member of %s \"%s\"", tostring(cle), d.classe, B.nomComplet(inst)), 3)
		end
		local avant = B.vue(d, cle)
		o.props[cle] = valeur
		if d.estValeur and cle == "Value" then
			avertirLocal(inst, d, ctx, "Value")
		elseif d.classe == "Humanoid" and (cle == "Health" or cle == "MaxHealth") then
			avertirLocal(inst, d, ctx, cle)
		end
		if avant ~= valeur then
			local s = d.sig.Changed
			if s then
				if d.estValeur then
					if cle == "Value" then
						s:FirePour(ctx, valeur)
					end
				else
					s:FirePour(ctx, cle)
				end
			end
			local ps = d.psig and d.psig[cle]
			if ps then
				ps:FirePour(ctx)
			end
		end
	end

	function B.estUn(inst, classe)
		local d = DATA[inst]
		return d ~= nil and A.estUn(d.classe, classe)
	end
	return Inst
end
