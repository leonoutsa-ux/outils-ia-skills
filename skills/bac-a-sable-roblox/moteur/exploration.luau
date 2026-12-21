-- Scénario automatique : un joueur curieux qui touche à tout, puis un tricheur qui envoie n'importe quoi.
local roblox = require("@lune/roblox")
return function(B)
	local S, R = B.scenario, B.rapport
	local DATA, A, M = B.DATA, B.api, B.M
	local Vector3 = roblox.Vector3
	local E = {}

	function E.explorer(duree)
		S.phase("Démarrage du serveur")
		S.attendre(2)
		S.phase("Arrivée de deux joueurs")
		local a = S.connecter("Testeur1")
		local b = S.connecter("Testeur2")
		S.attendre(5)
		S.verifier(a:personnage() ~= nil, "Testeur1 a un personnage après 5 s")
		S.verifier(a:vie() > 0, "Testeur1 est en vie à l'arrivée")

		S.phase("Clic sur les boutons de l'interface")
		local vus, clics = {}, 0
		for tour = 1, 2 do
			for _, bt in a:boutons() do
				if not vus[bt] and clics < 40 then
					vus[bt] = true
					clics += 1
					a:cliquer(bt)
					S.attendre(0.3)
				end
			end
		end

		S.phase("Touches du clavier et clics")
		for _, t in { "E", "Q", "R", "F", "Z", "X", "C", "V", "G", "T", "1", "2", "3", "4", "5", "espace", "maj", "clic", "clic", "clic" } do
			a:touche(t, 0.15)
			S.attendre(0.3)
		end

		S.phase("Outils")
		for _, o in a:outils() do
			a:equiper(DATA[o].props.Name)
			for _ = 1, 3 do
				a:activer()
				S.attendre(0.4)
			end
		end

		S.phase("PNJ et invites (ProximityPrompt, ClickDetector)")
		local n = 0
		for _, p in S.tous("ProximityPrompt", B.workspace) do
			if n >= 30 then
				break
			end
			n += 1
			a:parler(p)
			S.attendre(0.5)
		end
		for _, c in S.tous("ClickDetector", B.workspace) do
			if n >= 45 then
				break
			end
			n += 1
			a:parler(c)
		end

		S.phase("Promenade (contacts Touched)")
		local cibles = {}
		for _, p in S.tous("BasePart", B.workspace) do
			local d = DATA[p]
			if d.sig.Touched and #cibles < 12 then
				cibles[#cibles + 1] = p
			end
		end
		for _, c in cibles do
			a:teleporter(c)
			S.attendre(0.5)
		end
		if a:vie() > 0 then
			a:aller(a:position() + Vector3.new(30, 0, 0), 4)
		end

		S.phase("Combat : Testeur2 prend des coups et meurt")
		if b:racine() and a:racine() then
			b:teleporter(a:position() + Vector3.new(0, 0, -6))
			a:viser(b:racine())
			for _ = 1, 5 do
				a:touche("clic")
				S.attendre(0.4)
			end
		end
		b:degats(30)
		S.attendre(0.5)
		b:mourir()
		S.attendre(0.5)
		S.verifier(b:vie() == 0, "Testeur2 est mort après des dégâts mortels")
		S.verifier(b:attendreReapparition(15), "Testeur2 réapparaît après sa mort")

		S.phase("Temps libre")
		S.attendre(duree or 20)

		S.phase("Départ et retour d'un joueur (sauvegarde)")
		b:quitter()
		S.attendre(3)
		local b2 = S.connecter("Testeur2")
		S.attendre(4)
		S.verifier(b2:personnage() ~= nil, "Testeur2 revient et a un personnage")
		return a, b2
	end

	-- valeurs bizarres envoyées par un faux client à chaque RemoteEvent / RemoteFunction
	function E.tricheur()
		S.phase("Tricheur : valeurs bizarres envoyées aux Remotes")
		local t = S.connecter("Tricheur")
		S.attendre(2)
		local bizarres = {
			{},
			{ nil },
			{ "texte bizarre" },
			{ -1 },
			{ 1e308 },
			{ 0 / 0 },
			{ {} },
			{ { a = { b = { c = 1 } } } },
			{ B.workspace },
			{ true, false, "x", 999999 },
		}
		local remotes = {}
		for _, r in S.tous("RemoteEvent") do
			if DATA[r].sig.OnServerEvent and DATA[r].sig.OnServerEvent:aDesEcouteurs() then
				remotes[#remotes + 1] = r
			end
		end
		local fonctions = {}
		for _, r in S.tous("RemoteFunction") do
			if DATA[r].rappels and DATA[r].rappels.OnServerInvoke then
				fonctions[#fonctions + 1] = r
			end
		end
		local avant = #R.ordreErreurs
		R.phaseTricheur = true
		local envois = 0
		for _, r in remotes do
			for _, args in bizarres do
				t:envoyer(r, table.unpack(args, 1, 4))
				envois += 1
			end
			-- les mots que le vrai jeu envoie (« M1 », « Acheter »...) suivis de valeurs bizarres
			for mot in B.reseau.motsConnus[r] or {} do
				for _, args in bizarres do
					t:envoyer(r, mot, table.unpack(args, 1, 4))
					envois += 1
				end
			end
			S.attendre(0.2)
		end
		for _, r in fonctions do
			for _, args in bizarres do
				t:demander(r, table.unpack(args, 1, 4))
			end
		end
		S.attendre(2)
		R.phaseTricheur = false
		R.tricheur = { remotes = #remotes, fonctions = #fonctions, erreurs = #R.ordreErreurs - avant, envois = envois }
		t:quitter()
	end
	return E
end
