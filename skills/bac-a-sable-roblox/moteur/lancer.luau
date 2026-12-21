-- Bac à sable Roblox : exécute le code Luau d'un jeu sans Roblox Studio.
-- lune run lancer.luau -- <place.rbxl | projet.project.json> [options]
local fs = require("@lune/fs")
local process = require("@lune/process")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")

local args = process.args
local reglages = { hz = 30, accepterAchats = true, latence = 1 / 30, dureeAnimation = 1, delaiDataStore = 0.05 }
local place, scenario, sortie
local modeAuto, tricheur = false, false
local limiteReelle = 600
local i = 1
while i <= #args do
	local a = args[i]
	if a == "--scenario" then
		scenario = args[i + 1]
		i += 1
	elseif a == "--rapport" then
		sortie = args[i + 1]
		i += 1
	elseif a == "--donnees" then
		reglages.fichierDonnees = args[i + 1]
		i += 1
	elseif a == "--hz" then
		reglages.hz = tonumber(args[i + 1]) or 30
		i += 1
	elseif a == "--duree" then
		reglages.dureeLibre = tonumber(args[i + 1])
		i += 1
	elseif a == "--limite" then
		limiteReelle = tonumber(args[i + 1]) or 600
		i += 1
	elseif a == "--seul" then
		reglages.seul = args[i + 1]
		i += 1
	elseif a == "--immediat" then
		reglages.immediat = true
	elseif a == "--auto" then
		modeAuto = true
	elseif a == "--tricheur" then
		tricheur = true
	elseif a == "--bavard" then
		reglages.bavard = true
	elseif a == "--prints" then
		reglages.prints = true
	elseif a == "--mobile" then
		reglages.mobile = true
	elseif a == "--studio" then
		reglages.studio = true
	elseif a == "--refuser-achats" then
		reglages.accepterAchats = false
	elseif a == "--" then
		-- séparateur
	elseif not place then
		place = a
	end
	i += 1
end
if not place then
	print("Usage : bas <place.rbxl | projet.project.json> [--scenario fichier.luau] [--auto] [--tricheur] [--rapport fichier.md]")
	print("        [--donnees sauvegarde.json] [--duree s] [--hz n] [--mobile] [--studio] [--bavard] [--prints]")
	process.exit(1)
end
if not scenario then
	modeAuto = true
end

local dossierMoteur = (debug.info(1, "s") :: string):match("^(.*)/[^/]*$") or "."
local B = {
	dossier = process.env.BAS_DOSSIER or (dossierMoteur .. "/.."),
	reglages = reglages,
	TYPES = setmetatable({}, { __mode = "k" }),
	rojo = process.env.BAS_ROJO or "rojo",
	dossierTravail = process.env.BAS_TRAVAIL or "/tmp",
}
for _, m in { "api", "enum", "rapport", "horloge", "signal", "instance", "methodes", "types", "monde", "reseau", "joueurs", "services", "execution", "chargeur", "scenario" } do
	require("./" .. m)(B)
end
local exploration = require("./exploration")(B)
local R, H, DATA = B.rapport, B.horloge, B.DATA

------------------------------------------------------------------ le DataModel et ses services
B.game = B.creer("DataModel")
DATA[B.game].props.Name = (place:match("([^/]+)$") or "Jeu"):gsub("%..*$", "")
local essentiels = {
	"Workspace", "Players", "Lighting", "ReplicatedFirst", "ReplicatedStorage", "ServerScriptService", "ServerStorage",
	"StarterGui", "StarterPack", "StarterPlayer", "Teams", "SoundService", "Chat", "TextChatService", "LocalizationService",
	"RunService", "TweenService", "UserInputService", "ContextActionService", "CollectionService", "HttpService",
	"DataStoreService", "MarketplaceService", "Debris", "ProximityPromptService", "PathfindingService", "PhysicsService",
	"TextService", "BadgeService", "TeleportService", "MessagingService", "PolicyService", "GuiService", "ContentProvider",
	"MemoryStoreService", "GroupService", "SocialService", "VoiceChatService", "AvatarEditorService", "StarterPlayer",
}
for _, n in essentiels do
	if not B.services[n] then
		local s = B.creer(n)
		B.services[n] = s
		if n == "Workspace" then
			B.workspace = s
		end
		B.definirParent(s, B.game)
	end
end
B.cacheAuxClients[B.services.ServerStorage] = true
B.cacheAuxClients[B.services.ServerScriptService] = true
local terrain = B.creer("Terrain")
DATA[terrain].props.Name = "Terrain"
B.definirParent(terrain, B.workspace)

------------------------------------------------------------------ chargement
local debutReel = os.clock()
local okCharge, nb = pcall(B.chargeur.charger, place)
if not okCharge then
	print("Impossible de charger " .. place .. " :\n" .. tostring(nb))
	process.exit(2)
end
DATA[B.terrain or terrain].props.Name = "Terrain"
-- un seul Terrain : celui de la place s'il y en a un
for _, e in table.clone(DATA[B.workspace].enfants) do
	if e ~= terrain and DATA[e].classe == "Terrain" then
		B.detruire(terrain)
		break
	end
end
do
	-- relief déjà sculpté dans la place : le bac à sable ne sait pas le lire
	local t = B.G.Workspace.Terrain(B.workspace, DATA[B.workspace])
	local grille = t and DATA[t].props.SmoothGrid
	if grille and #tostring(grille) > 64 then
		B.rapport.avertir("La place contient du relief sculpté (Terrain) : il n'existe pas dans le bac à sable, les personnages qui marchent dessus tombent", "")
	end
end
local sp = B.services.StarterPlayer
for _, n in { "StarterPlayerScripts", "StarterCharacterScripts" } do
	if not B.M.Instance.FindFirstChild(sp, n) then
		local c = B.creer(n)
		DATA[c].props.Name = n
		B.definirParent(c, sp)
	end
end
if tostring(B.lire(B.workspace, "SignalBehavior")):find("Immediate") then
	reglages.immediat = true
end
local nbInstances = 0
B.pourChaqueDescendant(B.game, function()
	nbInstances += 1
end)
local nbScripts = { Script = 0, LocalScript = 0, ModuleScript = 0 }
B.pourChaqueDescendant(B.game, function(e)
	local c = DATA[e].classe
	if nbScripts[c] then
		nbScripts[c] += 1
	end
end)
local tempsChargement = os.clock() - debutReel
print(string.format("Chargé : %d objets (%d Script, %d LocalScript, %d ModuleScript) en %.1f s", nbInstances, nbScripts.Script, nbScripts.LocalScript, nbScripts.ModuleScript, tempsChargement))

------------------------------------------------------------------ exécution
local sourceScenario = scenario and fs.readFile(scenario)
if sourceScenario then
	local dossierScenario = scenario:match("^(.*)/[^/]*$") or "."
	for chemin in sourceScenario:gmatch('S%.fichier%("([^"]+)"%)') do
		local reel = chemin:sub(1, 1) == "/" and chemin or (dossierScenario .. "/" .. chemin)
		local ok, t = pcall(fs.readFile, reel)
		if ok then
			B.scenario.fichiers[chemin] = t
		end
	end
end
local finScenario = false
local erreurScenario
local function corpsScenario()
	R.phase = "Démarrage du serveur"
	B.execution.demarrerServeur()
	if scenario then
		local source = sourceScenario
		local env = setmetatable({ S = B.scenario, workspace = B.workspace, game = B.game, RaycastParams = B.typesExtra.RaycastParams, B = B, roblox = roblox, Vector3 = roblox.Vector3, CFrame = roblox.CFrame, Enum = B.Enum, Color3 = roblox.Color3 }, { __index = _G })
		local f = luau.load(source, { debugName = scenario:match("([^/]+)$"), environment = env })
		f()
	else
		exploration.explorer(reglages.dureeLibre or 20)
	end
	if tricheur then
		exploration.tricheur()
	end
	B.scenario.phase("Fermeture du serveur")
	B.scenario.fermer()
end
local co = coroutine.create(function()
	local ok, err = pcall(corpsScenario)
	if not ok then
		erreurScenario = err
	end
	finScenario = true
end)
-- le scénario agit comme le serveur pour les règles d'accès
H.ctxDe[co] = B.ctxServeur
H.reprendre(co)
local arret = nil
while not finScenario do
	H.avancerJusqua(H.maintenant + 0.5)
	if os.clock() - debutReel > limiteReelle then
		arret = string.format("arrêté après %d s de vrai temps (limite)", limiteReelle)
		break
	end
	if H.maintenant > 3600 then
		arret = "arrêté après 1 h de temps de jeu simulé"
		break
	end
end
local dureeReelle = os.clock() - debutReel
if reglages.fichierDonnees then
	fs.writeFile(reglages.fichierDonnees, serde.encode("json", B.magasin.donnees, true))
end

------------------------------------------------------------------ rapport
local L = {}
local function ligne(s)
	table.insert(L, s or "")
end
local nomJeu = DATA[B.game].props.Name
ligne("# Bac à sable Roblox : " .. nomJeu)
ligne()
ligne(string.format("- Fichier : `%s`", place))
ligne(string.format("- Scénario : %s%s", scenario and ("`" .. scenario .. "`") or "exploration automatique", tricheur and " + tricheur" or ""))
ligne(string.format("- %d objets, %d scripts lancés ; %.0f s de jeu simulées en %.1f s", nbInstances, B.execution.scriptsLances, H.maintenant, dureeReelle))
ligne(string.format("- Réseau : %d messages client→serveur, %d serveur→client, %d RemoteFunction", B.reseau.compteurs.versServeur, B.reseau.compteurs.versClient, B.reseau.compteurs.invocations))
ligne(string.format("- DataStore : %d appels ; prints : %d", B.magasin.appels, R.prints))
if arret then
	ligne("- **Arrêt : " .. arret .. "**")
end
if erreurScenario then
	ligne("- **Le scénario lui-même a planté :** " .. R.nettoyer(erreurScenario))
end
ligne()
ligne(string.format("## Erreurs (%d)", #R.ordreErreurs))
if #R.ordreErreurs == 0 then
	ligne("Aucune.")
end
for n, e in R.ordreErreurs do
	ligne(string.format("%d. **%s**%s", n, e.message, e.nb > 1 and string.format(" (×%d)", e.nb) or ""))
	ligne(string.format("   - où : %s, à %s, pendant « %s »", e.contexte, e.t, table.concat(e.phases, " », « ")))
	if e.trace and e.trace ~= "" then
		ligne("   - pile : " .. e.trace)
	end
end
ligne()
ligne(string.format("## Avertissements (%d)", #R.ordreAvert))
if #R.ordreAvert == 0 then
	ligne("Aucun.")
end
for _, a in R.ordreAvert do
	ligne(string.format("- %s%s%s", a.message, a.nb > 1 and string.format(" (×%d)", a.nb) or "", a.source ~= "" and (" — " .. a.source) or ""))
	if #a.phases > 0 then
		ligne("  - pendant : " .. table.concat(a.phases, ", "))
	end
end
ligne()
ligne(string.format("## Vérifications du scénario (%d)", #R.verifs))
local echecs = 0
for _, v in R.verifs do
	if not v.ok then
		echecs += 1
	end
	ligne(string.format("- %s %s", v.ok and "✅" or "❌", v.texte))
end
if R.tricheur then
	ligne()
	ligne("## Tricheur")
	ligne(string.format("%d RemoteEvent et %d RemoteFunction ont reçu %d envois de valeurs bizarres ; %d nouvelles erreurs serveur (voir les erreurs pendant « Tricheur »).", R.tricheur.remotes, R.tricheur.fonctions, R.tricheur.envois, R.tricheur.erreurs))
end
if #R.achats > 0 then
	ligne()
	ligne("## Achats simulés")
	for _, a in R.achats do
		ligne(string.format("- produit/pass %s : %s", tostring(a.id), a.resultat))
	end
end
ligne()
ligne(string.format("## API non simulées rencontrées (%d)", #R.ordreNonSimule))
ligne("Le jeu les a utilisées ; le bac à sable les accepte sans les reproduire (résultat vide ou nul).")
for _, n in R.ordreNonSimule do
	ligne(string.format("- %s%s%s", n.cle, n.nb > 1 and string.format(" (×%d)", n.nb) or "", n.source ~= "" and (" — " .. n.source) or ""))
end
ligne()
ligne("## Journal")
for k, j in R.journal do
	if k > 400 then
		ligne("… (" .. (#R.journal - 400) .. " lignes de plus)")
		break
	end
	ligne("- " .. j)
end
local texte = table.concat(L, "\n")
sortie = sortie or (B.dossierTravail .. "/rapport-" .. nomJeu .. ".md")
fs.writeFile(sortie, texte)

print(string.format("%.0f s de jeu simulées en %.1f s", H.maintenant, dureeReelle))
print(string.format("Erreurs : %d   Avertissements : %d   Vérifications ratées : %d/%d   API non simulées : %d", #R.ordreErreurs, #R.ordreAvert, echecs, #R.verifs, #R.ordreNonSimule))
for n, e in R.ordreErreurs do
	if n > 15 then
		print("  …")
		break
	end
	print(string.format("  ✗ %s%s  [%s]", e.message, e.nb > 1 and string.format(" (×%d)", e.nb) or "", e.contexte))
end
if erreurScenario then
	print("Le scénario a planté : " .. tostring(erreurScenario))
end
if arret then
	print("Arrêt : " .. arret)
end
print("Rapport complet : " .. sortie)
process.exit(0)
