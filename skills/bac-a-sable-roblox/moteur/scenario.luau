-- Outils pour écrire des scénarios de test (se connecter, marcher, parler, attaquer, acheter...).
local roblox = require("@lune/roblox")
return function(B)
	local A, R, H, Mo = B.api, B.rapport, B.horloge, B.monde
	local DATA, M = B.DATA, B.M
	local Vector3, CFrame, Enum = roblox.Vector3, roblox.CFrame, B.Enum
	local S = {}
	B.scenario = S
	local I = M.Instance

	function S.attendre(s)
		H.task.wait(s or 1)
	end
	function S.journal(t)
		R.journaliser("SCÉNARIO : " .. tostring(t))
	end
	function S.verifier(ok, texte)
		R.verifier(ok, texte)
		return ok
	end
	function S.temps()
		return H.maintenant
	end
	-- trouve une Instance par chemin ("ReplicatedStorage.Remotes.Attaque") ou par nom n'importe où
	function S.trouver(chemin)
		if B.TYPES[chemin] == "Instance" then
			return chemin
		end
		local morceaux = {}
		for m in tostring(chemin):gmatch("[^%.]+") do
			morceaux[#morceaux + 1] = m
		end
		local i = B.game
		for k, morceau in morceaux do
			local suivant = I.FindFirstChild(i, morceau)
			if not suivant and i == B.game then
				suivant = B.services[morceau] or S.chercher(morceau)
			end
			if not suivant then
				return k == 1 and S.chercher(chemin) or nil
			end
			i = suivant
		end
		return i
	end
	function S.chercher(nom, classe)
		local trouve
		local function f(x)
			if trouve then
				return
			end
			for _, e in DATA[x].enfants do
				local d = DATA[e]
				if d.props.Name == nom and (not classe or A.estUn(d.classe, classe)) then
					trouve = e
					return
				end
				f(e)
			end
		end
		f(B.game)
		return trouve
	end
	function S.tous(classe, racine)
		local t = {}
		B.pourChaqueDescendant(racine or B.game, function(e)
			if A.estUn(DATA[e].classe, classe) then
				t[#t + 1] = e
			end
		end)
		return t
	end
	function S.serveur(f, ...)
		local res
		local args = table.pack(...)
		local co = coroutine.running()
		local fini = false
		H.lancer(function()
			res = table.pack(pcall(f, table.unpack(args, 1, args.n)))
			fini = true
			H.reprendre(co)
		end, B.ctxServeur)
		if not fini then
			coroutine.yield()
		end
		if not res[1] then
			R.erreur("scénario (serveur)", res[2], "")
			return nil
		end
		return table.unpack(res, 2, res.n)
	end
	function S.fermer(maxi)
		local fini = B.execution.fermer()
		local t = 0
		while not fini() and t < (maxi or 30) do
			S.attendre(0.5)
			t += 0.5
		end
		if not fini() then
			R.avertir("BindToClose : la fermeture n'est pas finie après 30 s (Roblox couperait la sauvegarde)", "")
		end
	end
	-- fichiers lus avant le départ (repérés dans le texte du scénario : S.fichier("chemin"))
	S.fichiers = {}
	function S.fichier(chemin)
		local t = S.fichiers[chemin]
		if not t then
			error("Fichier non préchargé : " .. tostring(chemin) .. " (écrire S.fichier(\"chemin\") en toutes lettres)", 2)
		end
		return t
	end
	function S.evaluer(source, nom)
		local luau = require("@lune/luau")
		return luau.load(source, { debugName = nom or "texte" })()
	end
	function S.require(m)
		return B.execution.require(S.trouver(m), B.ctxServeur)
	end
	function S.creer(classe, props, parent)
		local i = B.typesExtra.Instance.new(classe)
		for k, v in props or {} do
			i[k] = v
		end
		if parent then
			i.Parent = S.trouver(parent)
		end
		return i
	end
	function S.pnj(nom, position, parent, vie)
		local m = B.joueurs.construireR15(nom, CFrame.new(position))
		local h = I.FindFirstChildOfClass(m, "Humanoid")
		h.MaxHealth = vie or 100
		h.Health = vie or 100
		m.Parent = parent and S.trouver(parent) or B.workspace
		return m, h
	end
	function S.phase(nom)
		R.phase = nom
		R.journaliser("— " .. nom .. " —")
	end

	local function position(cible)
		if typeof(cible) == "Vector3" then
			return cible
		end
		if typeof(cible) == "CFrame" then
			return cible.Position
		end
		local i = S.trouver(cible)
		if not i then
			error("Cible introuvable : " .. tostring(cible), 3)
		end
		local d = DATA[i]
		if A.estUn(d.classe, "BasePart") then
			return d.props.CFrame.Position
		elseif A.estUn(d.classe, "Model") then
			return M.Model.GetPivot(i).Position
		elseif d.classe == "Attachment" then
			return B.G.Attachment.WorldPosition(i, d)
		end
		local p = d.parent
		while p do
			local dp = DATA[p]
			if A.estUn(dp.classe, "BasePart") then
				return dp.props.CFrame.Position
			elseif A.estUn(dp.classe, "Model") then
				return M.Model.GetPivot(p).Position
			elseif dp.classe == "Attachment" then
				return B.G.Attachment.WorldPosition(p, dp)
			end
			p = dp.parent
		end
		error("Pas de position pour : " .. B.nomComplet(i), 3)
	end
	S.position = position

	------------------------------------------------------------------ joueurs simulés
	local Joueur = {}
	Joueur.__index = Joueur
	function S.connecter(nom, options)
		local j = B.joueurs.connecter(nom, options)
		local o = setmetatable({ joueur = j, nom = nom, ctx = DATA[j].ctx }, Joueur)
		S.attendre(0.2)
		return o
	end
	function Joueur:personnage()
		return DATA[self.joueur].props.Character
	end
	function Joueur:racine()
		local p = self:personnage()
		return p and I.FindFirstChild(p, "HumanoidRootPart")
	end
	function Joueur:humanoide()
		local p = self:personnage()
		return p and I.FindFirstChildOfClass(p, "Humanoid")
	end
	function Joueur:vie()
		local h = self:humanoide()
		return h and B.lire(h, "Health") or 0
	end
	function Joueur:position()
		local r = self:racine()
		return r and DATA[r].props.CFrame.Position
	end
	function Joueur:teleporter(cible)
		local r = self:racine()
		if not r then
			return
		end
		local p = position(cible)
		Mo.deplacer(r, CFrame.new(p + Vector3.new(0, 3, 0)))
		S.attendre(0.1)
	end
	-- marche jusqu'à la cible (vitesse du Humanoid), en déclenchant les Touched en chemin
	function Joueur:aller(cible, delaiMax)
		local h = self:humanoide()
		if not h then
			return false
		end
		local p = position(cible)
		M.Humanoid.MoveTo(h, p)
		local t = 0
		local maxi = delaiMax or 30
		while DATA[h].cible and t < maxi do
			S.attendre(0.1)
			t += 0.1
			-- MoveTo de Roblox s'arrête à 8 s : on relance
			if not DATA[h].cible and (self:position() - p).Magnitude > 2 and t < maxi then
				M.Humanoid.MoveTo(h, p)
			end
		end
		return self:position() and (Vector3.new(self:position().X, 0, self:position().Z) - Vector3.new(p.X, 0, p.Z)).Magnitude < 3
	end
	function Joueur:approcher(cible, distance)
		local p = position(cible)
		local moi = self:position() or p
		local dir = Vector3.new(moi.X - p.X, 0, moi.Z - p.Z)
		if dir.Magnitude < 0.1 then
			dir = Vector3.new(0, 0, 1)
		end
		self:teleporter(p + dir.Unit * (distance or 4))
	end
	-- parle à un PNJ : déclenche son ProximityPrompt (ou ClickDetector)
	function Joueur:parler(cible, nomInvite)
		local i = S.trouver(cible)
		if not i then
			R.verifier(false, self.nom .. " : PNJ introuvable « " .. tostring(cible) .. " »")
			return false
		end
		local invite
		if DATA[i].classe == "ProximityPrompt" then
			invite = i
		else
			for _, e in I.GetDescendants(i) do
				local d = DATA[e]
				if d.classe == "ProximityPrompt" and (not nomInvite or d.props.Name == nomInvite or d.props.ActionText == nomInvite) then
					invite = e
					break
				end
			end
		end
		if invite then
			pcall(function()
				self:approcher(invite, 3)
			end)
			local ok = B.joueurs.declencherInvite(self.joueur, invite)
			S.attendre(0.3)
			return ok
		end
		local cd = DATA[i].classe == "ClickDetector" and i or I.FindFirstChildWhichIsA(i, "ClickDetector", true)
		if cd then
			pcall(function()
				self:approcher(cd, 3)
			end)
			B.emettre(cd, "MouseClick", self.joueur)
			S.attendre(0.3)
			return true
		end
		R.verifier(false, self.nom .. " : « " .. B.nomComplet(i) .. " » n'a ni ProximityPrompt ni ClickDetector")
		return false
	end
	-- interface
	local function visible(e)
		local i = e
		while i do
			local d = DATA[i]
			if A.estUn(d.classe, "GuiObject") and d.props.Visible == false then
				return false
			end
			if A.estUn(d.classe, "LayerCollector") and d.props.Enabled == false then
				return false
			end
			if d.classe == "PlayerGui" then
				return true
			end
			i = d.parent
		end
		return true
	end
	S.visible = visible
	-- regarde le jeu avec les yeux de ce joueur (ce qu'il a créé ou changé chez lui)
	function Joueur:vue(f, ...)
		local co = coroutine.running()
		local avant = H.ctxDe[co]
		H.ctxDe[co] = self.ctx
		local r = table.pack(pcall(f, ...))
		H.ctxDe[co] = avant
		if not r[1] then
			error(r[2], 2)
		end
		return table.unpack(r, 2, r.n)
	end
	function Joueur:gui()
		return I.FindFirstChildOfClass(self.joueur, "PlayerGui")
	end
	function Joueur:boutons(tous)
		return self:vue(function()
			return self:_boutons(tous)
		end)
	end
	function Joueur:_boutons(tous)
		local t = {}
		local pg = self:gui()
		if not pg then
			return t
		end
		for _, e in I.GetDescendants(pg) do
			if A.estUn(DATA[e].classe, "GuiButton") and (tous or visible(e)) then
				t[#t + 1] = e
			end
		end
		return t
	end
	function Joueur:textes()
		return self:vue(function()
			return self:_textes()
		end)
	end
	function Joueur:_textes()
		local t = {}
		local pg = self:gui()
		if not pg then
			return t
		end
		for _, e in I.GetDescendants(pg) do
			local d = DATA[e]
			if (d.classe == "TextLabel" or d.classe == "TextButton") and visible(e) and (d.props.Text or "") ~= "" then
				t[#t + 1] = d.props.Text
			end
		end
		return t
	end
	function Joueur:voitTexte(motif)
		for _, t in self:textes() do
			if tostring(t):lower():find(motif:lower(), 1, true) then
				return true
			end
		end
		return false
	end
	function Joueur:cliquer(nomOuTexte)
		local bouton
		if B.TYPES[nomOuTexte] == "Instance" then
			bouton = nomOuTexte
		else
			for _, b in self:boutons(true) do
				local d = DATA[b]
				if d.props.Name == nomOuTexte or self:vue(function() return b.Text end) == nomOuTexte then
					bouton = b
					if self:vue(visible, b) then
						break
					end
				end
			end
		end
		if not bouton then
			R.verifier(false, self.nom .. " : bouton introuvable « " .. tostring(nomOuTexte) .. " »")
			return false
		end
		if not self:vue(visible, bouton) then
			R.journaliser(self.nom .. " clique sur un bouton invisible : " .. B.nomComplet(bouton))
		end
		local ctx = self.ctx
		B.emettrePour(ctx, bouton, "MouseButton1Down", 640, 360)
		B.emettrePour(ctx, bouton, "MouseButton1Up", 640, 360)
		B.emettrePour(ctx, bouton, "MouseButton1Click")
		B.emettrePour(ctx, bouton, "Activated", B.joueurs.creerEntree(Enum.KeyCode.Unknown, Enum.UserInputState.End, Enum.UserInputType.MouseButton1), 1)
		S.attendre(0.2)
		return true
	end
	function Joueur:ecrire(nomBoite, texte)
		for _, e in self:vue(I.GetDescendants, self:gui()) do
			if DATA[e].classe == "TextBox" and DATA[e].props.Name == nomBoite then
				B.ecrire(e, "Text", texte)
				B.emettrePour(self.ctx, e, "FocusLost", true)
				S.attendre(0.1)
				return true
			end
		end
		return false
	end
	-- clavier et souris
	local function codeTouche(t)
		if typeof(t) == "EnumItem" then
			return t, nil
		end
		local noms = { ["1"] = "One", ["2"] = "Two", ["3"] = "Three", ["4"] = "Four", ["5"] = "Five", ["6"] = "Six", ["7"] = "Seven", ["8"] = "Eight", ["9"] = "Nine", ["0"] = "Zero", [" "] = "Space", espace = "Space", maj = "LeftShift", shift = "LeftShift", ctrl = "LeftControl" }
		local n = noms[t] or t
		if n == "clic" or n == "MouseButton1" then
			return nil, Enum.UserInputType.MouseButton1
		elseif n == "clicdroit" or n == "MouseButton2" then
			return nil, Enum.UserInputType.MouseButton2
		end
		if #n == 1 then
			n = n:upper()
		end
		return (Enum.KeyCode :: any)[n], nil
	end
	function Joueur:touche(t, duree)
		local k, typ = codeTouche(t)
		if typ then
			B.entree(self.ctx, Enum.KeyCode.Unknown, Enum.UserInputState.Begin, typ)
			S.attendre(duree or 0.1)
			B.entree(self.ctx, Enum.KeyCode.Unknown, Enum.UserInputState.End, typ)
		else
			B.entree(self.ctx, k, Enum.UserInputState.Begin, Enum.UserInputType.Keyboard)
			S.attendre(duree or 0.1)
			B.entree(self.ctx, k, Enum.UserInputState.End, Enum.UserInputType.Keyboard)
		end
		S.attendre(0.05)
	end
	function Joueur:viser(cible)
		local souris = M.Player.GetMouse(self.joueur)
		local d = DATA[souris]
		local p = position(cible)
		d.hit = CFrame.new(p)
		local i = B.TYPES[cible] == "Instance" and cible or (type(cible) == "string" and S.trouver(cible)) or nil
		if i and A.estUn(DATA[i].classe, "Model") then
			i = DATA[i].props.PrimaryPart or I.FindFirstChildWhichIsA(i, "BasePart", true)
		end
		d.cible = i
		local r = self:racine()
		if r then
			local moi = DATA[r].props.CFrame.Position
			local cam = B.cameraDe(self.ctx)
			DATA[cam].props.CFrame = CFrame.lookAt(moi + Vector3.new(0, 4, 10), p)
			if (Vector3.new(p.X, moi.Y, p.Z) - moi).Magnitude > 0.1 then
				Mo.deplacer(r, CFrame.lookAt(moi, Vector3.new(p.X, moi.Y, p.Z)))
			end
		end
		B.emettrePour(self.ctx, souris, "Move")
	end
	function Joueur:clic(cible)
		if cible then
			self:viser(cible)
		end
		self:touche("clic")
	end
	-- outils
	function Joueur:outils()
		local t = {}
		local sac = I.FindFirstChildOfClass(self.joueur, "Backpack")
		for _, e in sac and DATA[sac].enfants or {} do
			if DATA[e].classe == "Tool" then
				t[#t + 1] = e
			end
		end
		return t
	end
	function Joueur:equiper(nom)
		local h = self:humanoide()
		for _, o in self:outils() do
			if not nom or DATA[o].props.Name == nom then
				M.Humanoid.EquipTool(h, o)
				S.attendre(0.2)
				return o
			end
		end
		R.verifier(false, self.nom .. " : outil introuvable « " .. tostring(nom) .. " »")
		return nil
	end
	function Joueur:activer()
		local p = self:personnage()
		local outil = p and I.FindFirstChildOfClass(p, "Tool")
		if outil then
			B.emettre(outil, "Activated")
			S.attendre(0.05)
			B.emettre(outil, "Deactivated")
		end
		self:touche("clic")
	end
	-- réseau direct (comme un client, ou comme un tricheur)
	local function remote(nom, classe)
		if B.TYPES[nom] == "Instance" then
			return nom
		end
		local r = S.trouver(nom)
		if r and A.estUn(DATA[r].classe, classe) then
			return r
		end
		return S.chercher(nom, classe)
	end
	function Joueur:client(f, ...)
		local res
		local args = table.pack(...)
		local co = coroutine.running()
		local fini = false
		H.lancer(function()
			res = table.pack(pcall(f, table.unpack(args, 1, args.n)))
			fini = true
			H.reprendre(co)
		end, self.ctx)
		if not fini then
			coroutine.yield()
		end
		if not res[1] then
			R.erreur("scénario (" .. self.ctx.nom .. ")", res[2], "")
			return nil
		end
		return table.unpack(res, 2, res.n)
	end
	-- note tout ce que ce joueur reçoit sur un RemoteEvent : renvoie une liste { {args...}, ... }
	function Joueur:espionner(nom)
		local r = remote(nom, "RemoteEvent")
		if not r then
			R.verifier(false, "RemoteEvent introuvable : " .. tostring(nom))
			return {}
		end
		self.ctx.recus = self.ctx.recus or {}
		local l = self.ctx.recus[r]
		if not l then
			l = {}
			self.ctx.recus[r] = l
		end
		return l
	end
	function S.contient(liste, valeur)
		for _, x in liste do
			if x[1] == valeur then
				return true
			end
		end
		return false
	end
	function Joueur:envoyer(nom, ...)
		local r = remote(nom, "BaseRemoteEvent") or remote(nom, "RemoteEvent")
		if not r then
			R.verifier(false, "RemoteEvent introuvable : " .. tostring(nom))
			return
		end
		self:client(function(...)
			M.RemoteEvent.FireServer(r, ...)
		end, ...)
		S.attendre(0.1)
	end
	function Joueur:demander(nom, ...)
		local r = remote(nom, "RemoteFunction")
		if not r then
			R.verifier(false, "RemoteFunction introuvable : " .. tostring(nom))
			return nil
		end
		return self:client(function(...)
			return M.RemoteFunction.InvokeServer(r, ...)
		end, ...)
	end
	-- vie, mort, achats, chat
	function Joueur:degats(n)
		local h = self:humanoide()
		if h then
			S.serveur(function()
				M.Humanoid.TakeDamage(h, n)
			end)
		end
	end
	function Joueur:mourir()
		local h = self:humanoide()
		if h then
			S.serveur(function()
				h.Health = 0
			end)
		end
	end
	function Joueur:attendreReapparition(maxi)
		local avant = self:personnage()
		local t = 0
		while self:personnage() == avant and t < (maxi or 15) do
			S.attendre(0.25)
			t += 0.25
		end
		return self:personnage() ~= avant
	end
	function Joueur:acheterProduit(id)
		return S.serveur(function()
			return B.acheterProduit(self.joueur, id)
		end)
	end
	function Joueur:acheterPass(id)
		S.serveur(function()
			B.acheterPass(self.joueur, id)
		end)
		S.attendre(0.2)
	end
	function Joueur:dire(texte)
		B.emettre(self.joueur, "Chatted", texte)
		S.attendre(0.1)
	end
	function Joueur:quitter()
		B.joueurs.quitter(self.joueur)
		S.attendre(0.2)
	end
	function Joueur:stat(nom)
		local ls = I.FindFirstChild(self.joueur, "leaderstats")
		local v = ls and I.FindFirstChild(ls, nom)
		if v then
			return B.lire(v, "Value")
		end
		return self.joueur:GetAttribute(nom)
	end
	S.Joueur = Joueur
	return S
end
