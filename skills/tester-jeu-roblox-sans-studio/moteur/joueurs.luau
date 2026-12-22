-- Joueurs simulés : Player, personnage R15 approximatif, Humanoid, animations, outils, entrées clavier/souris.
local roblox = require("@lune/roblox")
return function(B)
	local A, R, H, Mo = B.api, B.rapport, B.horloge, B.monde
	local DATA, TYPES = B.DATA, B.TYPES
	local M, G, S, EV = B.M, B.G, B.S, B.EV
	local CFrame, Vector3, Vector2, Enum = roblox.CFrame, roblox.Vector3, roblox.Vector2, B.Enum
	local J = { liste = {} }
	B.joueurs = J
	local prochainId = 1000

	function B.listeJoueurs()
		local t = {}
		for _, e in DATA[B.services.Players].enfants do
			if DATA[e].classe == "Player" then
				t[#t + 1] = e
			end
		end
		return t
	end
	function B.ctxDeJoueur(j)
		return DATA[j] and DATA[j].ctx
	end
	local function creerIn(classe, props, parent)
		local i = B.creer(classe)
		local d = DATA[i]
		for k, v in props or {} do
			d.props[k] = v
		end
		if parent then
			B.definirParent(i, parent)
		end
		return i
	end
	B.creerIn = creerIn

	------------------------------------------------------------------ personnage R15
	local morceaux = {
		{ "LowerTorso", Vector3.new(2, 0.4, 1), Vector3.new(0, -0.75, 0), "HumanoidRootPart", "Root" },
		{ "UpperTorso", Vector3.new(2, 1.6, 1), Vector3.new(0, 0.25, 0), "LowerTorso", "Waist" },
		{ "Head", Vector3.new(1.2, 1.2, 1.2), Vector3.new(0, 1.65, 0), "UpperTorso", "Neck" },
		{ "LeftUpperArm", Vector3.new(1, 1.2, 1), Vector3.new(-1.5, 0.45, 0), "UpperTorso", "LeftShoulder" },
		{ "LeftLowerArm", Vector3.new(1, 1, 1), Vector3.new(-1.5, -0.65, 0), "LeftUpperArm", "LeftElbow" },
		{ "LeftHand", Vector3.new(1, 0.3, 1), Vector3.new(-1.5, -1.3, 0), "LeftLowerArm", "LeftWrist" },
		{ "RightUpperArm", Vector3.new(1, 1.2, 1), Vector3.new(1.5, 0.45, 0), "UpperTorso", "RightShoulder" },
		{ "RightLowerArm", Vector3.new(1, 1, 1), Vector3.new(1.5, -0.65, 0), "RightUpperArm", "RightElbow" },
		{ "RightHand", Vector3.new(1, 0.3, 1), Vector3.new(1.5, -1.3, 0), "RightLowerArm", "RightWrist" },
		{ "LeftUpperLeg", Vector3.new(1, 1.2, 1), Vector3.new(-0.5, -1.55, 0), "LowerTorso", "LeftHip" },
		{ "LeftLowerLeg", Vector3.new(1, 1, 1), Vector3.new(-0.5, -2.5, 0), "LeftUpperLeg", "LeftKnee" },
		{ "LeftFoot", Vector3.new(1, 0.3, 1), Vector3.new(-0.5, -3.1, 0), "LeftLowerLeg", "LeftAnkle" },
		{ "RightUpperLeg", Vector3.new(1, 1.2, 1), Vector3.new(0.5, -1.55, 0), "LowerTorso", "RightHip" },
		{ "RightLowerLeg", Vector3.new(1, 1, 1), Vector3.new(0.5, -2.5, 0), "RightUpperLeg", "RightKnee" },
		{ "RightFoot", Vector3.new(1, 0.3, 1), Vector3.new(0.5, -3.1, 0), "RightLowerLeg", "RightAnkle" },
	}
	local attaches = {
		HumanoidRootPart = { "RootRigAttachment", "RootAttachment" },
		Head = { "HairAttachment", "HatAttachment", "FaceFrontAttachment", "FaceCenterAttachment", "NeckRigAttachment" },
		UpperTorso = { "BodyFrontAttachment", "BodyBackAttachment", "NeckAttachment", "LeftCollarAttachment", "RightCollarAttachment", "WaistRigAttachment" },
		LowerTorso = { "WaistCenterAttachment", "WaistFrontAttachment", "WaistBackAttachment" },
		RightHand = { "RightGripAttachment", "RightWristRigAttachment" },
		LeftHand = { "LeftGripAttachment", "LeftWristRigAttachment" },
		RightUpperArm = { "RightShoulderAttachment" },
		LeftUpperArm = { "LeftShoulderAttachment" },
		RightFoot = { "RightFootAttachment" },
		LeftFoot = { "LeftFootAttachment" },
	}
	function J.construireR15(nom, cf)
		local modele = creerIn("Model", { Name = nom })
		local hrp = creerIn("Part", { Name = "HumanoidRootPart", Size = Vector3.new(2, 2, 1), CFrame = cf, Transparency = 1, CanCollide = false }, modele)
		DATA[hrp].amortir = true
		local parts = { HumanoidRootPart = hrp }
		for _, m in morceaux do
			local p = creerIn("MeshPart", { Name = m[1], Size = m[2], CFrame = cf * CFrame.new(m[3]), CanCollide = false }, modele)
			parts[m[1]] = p
		end
		for _, m in morceaux do
			local p0, p1 = parts[m[4]], parts[m[1]]
			local c0 = DATA[p0].props.CFrame:ToObjectSpace(DATA[p1].props.CFrame)
			creerIn("Motor6D", { Name = m[5], Part0 = p0, Part1 = p1, C0 = c0, C1 = CFrame.identity }, p1)
		end
		for nomPart, liste in attaches do
			for _, a in liste do
				local pos = Vector3.zero
				if a:find("Grip") then
					pos = Vector3.new(0, -0.15, 0)
				elseif a:find("Hat") or a:find("Hair") then
					pos = Vector3.new(0, 0.6, 0)
				elseif a:find("Front") then
					pos = Vector3.new(0, 0, -0.5)
				elseif a:find("Back") then
					pos = Vector3.new(0, 0, 0.5)
				end
				creerIn("Attachment", { Name = a, CFrame = CFrame.new(pos) }, parts[nomPart])
			end
		end
		local hum = creerIn("Humanoid", { RigType = Enum.HumanoidRigType.R15, HipHeight = 2, DisplayName = nom }, modele)
		creerIn("Animator", {}, hum)
		DATA[modele].props.PrimaryPart = hrp
		return modele
	end

	function J.pointApparition(joueur)
		local ws = B.workspace
		local choix = {}
		B.pourChaqueDescendant(ws, function(e)
			local d = DATA[e]
			if d.classe == "SpawnLocation" and d.props.Enabled ~= false then
				choix[#choix + 1] = e
			end
		end)
		if #choix > 0 then
			local sp = choix[(J.compteSpawn or 0) % #choix + 1]
			J.compteSpawn = (J.compteSpawn or 0) + 1
			local d = DATA[sp]
			local s = d.props.Size or Vector3.new(12, 1, 12)
			local base = d.props.CFrame and d.props.CFrame.Position or d.props.Position or Vector3.new(0, 0, 0)
			return CFrame.new(base + Vector3.new(0, s.Y / 2 + 3.1, 0))
		end
		-- pas de SpawnLocation : on cherche le sol sous (0, 500, 0)
		local persos = {}
		for _, j in B.listeJoueurs() do
			local c = DATA[j].props.Character
			if c then
				persos[#persos + 1] = c
			end
		end
		local r = Mo.raycast(Vector3.new(0, 500, 0), Vector3.new(0, -1000, 0), B.typesExtra.RaycastParams.new({ FilterDescendantsInstances = persos, RespectCanCollide = true }))
		if r then
			return CFrame.new(r.Position + Vector3.new(0, 3.1, 0))
		end
		return CFrame.new(0, 5, 0)
	end

	local function clonerDans(source, dest)
		if not source then
			return
		end
		for _, e in table.clone(DATA[source].enfants) do
			local c = B.cloner(e)
			if c then
				B.definirParent(c, dest)
			end
		end
	end

	function J.chargerPersonnage(joueur)
		local dj = DATA[joueur]
		local ancien = dj.props.Character
		if ancien then
			B.emettre(joueur, "CharacterRemoving", ancien)
			B.detruire(ancien)
		end
		local cf = J.pointApparition(joueur)
		local sp = B.services.StarterPlayer
		local modeleDepart = sp and B.M.Instance.FindFirstChild(sp, "StarterCharacter")
		local perso
		if modeleDepart then
			perso = B.cloner(modeleDepart)
			DATA[perso].props.Name = dj.props.Name
			if not B.M.Instance.FindFirstChildOfClass(perso, "Humanoid") then
				R.avertir("StarterCharacter sans Humanoid", "")
			end
			M.Model.PivotTo(perso, cf)
		else
			perso = J.construireR15(dj.props.Name, cf)
		end
		-- scripts de personnage
		local scp = sp and B.M.Instance.FindFirstChild(sp, "StarterCharacterScripts")
		clonerDans(scp, perso)
		-- sac à dos
		local sac = B.M.Instance.FindFirstChildOfClass(joueur, "Backpack")
		if sac then
			B.M.Instance.ClearAllChildren(sac)
			clonerDans(B.services.StarterPack, sac)
		end
		-- interface
		local pg = B.M.Instance.FindFirstChildOfClass(joueur, "PlayerGui")
		if pg then
			for _, e in table.clone(DATA[pg].enfants) do
				if DATA[e].props.ResetOnSpawn ~= false and A.estUn(DATA[e].classe, "LayerCollector") then
					B.detruire(e)
				end
			end
			for _, e in DATA[B.services.StarterGui].enfants do
				local de = DATA[e]
				local deja = de.props.ResetOnSpawn == false and dj.guiUnique and dj.guiUnique[e]
				if not deja then
					local c = B.cloner(e)
					if c then
						B.definirParent(c, pg)
					end
					if de.props.ResetOnSpawn == false then
						dj.guiUnique = dj.guiUnique or {}
						dj.guiUnique[e] = true
					end
				end
			end
		end
		B.ecrire(joueur, "Character", perso)
		B.definirParent(perso, B.workspace)
		local cam = B.cameraDe(dj.ctx)
		if cam then
			local hum = B.M.Instance.FindFirstChildOfClass(perso, "Humanoid")
			DATA[cam].props.CameraSubject = hum
			DATA[cam].props.CFrame = cf * CFrame.new(0, 5, 12)
		end
		B.emettre(joueur, "CharacterAdded", perso)
		H.task.delay(0.05, function()
			if DATA[joueur].props.Character == perso then
				B.emettre(joueur, "CharacterAppearanceLoaded", perso)
			end
		end)
		R.journaliser(string.format("%s apparaît en %s", dj.props.Name, tostring(cf.Position)))
		return perso
	end

	------------------------------------------------------------------ connexion / départ
	function J.connecter(nom, options)
		options = options or {}
		J.ids = J.ids or {}
		if not J.ids[nom] then
			prochainId += 1
			J.ids[nom] = prochainId
		end
		local players = B.services.Players
		local joueur = B.creer("Player")
		local dj = DATA[joueur]
		dj.props.Name = nom
		dj.props.DisplayName = options.nomAffiche or nom
		dj.props.UserId = options.userId or J.ids[nom]
		dj.props.AccountAge = 365
		local ctx = B.nouveauContexteClient(joueur)
		dj.ctx = ctx
		creerIn("Backpack", { Name = "Backpack" }, joueur)
		creerIn("StarterGear", { Name = "StarterGear" }, joueur)
		creerIn("PlayerGui", { Name = "PlayerGui" }, joueur)
		local ps = creerIn("PlayerScripts", { Name = "PlayerScripts" }, joueur)
		J.liste[nom] = joueur
		B.definirParent(joueur, players)
		B.emettre(players, "PlayerAdded", joueur)
		R.journaliser(nom .. " rejoint la partie (UserId " .. dj.props.UserId .. ")")
		-- scripts du joueur (ReplicatedFirst puis StarterPlayerScripts)
		B.demarrerClient(ctx)
		local sp = B.services.StarterPlayer
		clonerDans(sp and B.M.Instance.FindFirstChild(sp, "StarterPlayerScripts"), ps)
		local auto = B.lire(players, "CharacterAutoLoads")
		if auto ~= false then
			J.chargerPersonnage(joueur)
		end
		return joueur
	end

	function J.quitter(joueur)
		local dj = DATA[joueur]
		if not dj or dj.parti then
			return
		end
		dj.parti = true
		R.journaliser(dj.props.Name .. " quitte la partie")
		B.emettre(B.services.Players, "PlayerRemoving", joueur)
		local perso = dj.props.Character
		if perso then
			B.emettre(joueur, "CharacterRemoving", perso)
			B.detruire(perso)
		end
		dj.ctx.parti = true
		B.arreterContexte(dj.ctx)
		J.liste[dj.props.Name] = nil
		B.detruire(joueur)
	end

	------------------------------------------------------------------ Players / Player
	M.Players = {
		GetPlayers = function(self)
			return B.listeJoueurs()
		end,
		GetPlayerFromCharacter = function(self, perso)
			for _, j in B.listeJoueurs() do
				if DATA[j].props.Character == perso and perso ~= nil then
					return j
				end
			end
			return nil
		end,
		GetPlayerByUserId = function(self, id)
			for _, j in B.listeJoueurs() do
				if DATA[j].props.UserId == id then
					return j
				end
			end
			return nil
		end,
		GetUserIdFromNameAsync = function(self, nom)
			local j = J.liste[nom]
			return j and DATA[j].props.UserId or 1
		end,
		GetNameFromUserIdAsync = function(self, id)
			for _, j in B.listeJoueurs() do
				if DATA[j].props.UserId == id then
					return DATA[j].props.Name
				end
			end
			return "Joueur" .. tostring(id)
		end,
		GetUserThumbnailAsync = function(self, id)
			return "rbxthumb://type=AvatarHeadShot&id=" .. tostring(id) .. "&w=150&h=150", true
		end,
		GetHumanoidDescriptionFromUserId = function()
			return B.creer("HumanoidDescription")
		end,
		GetHumanoidDescriptionFromOutfitId = function()
			return B.creer("HumanoidDescription")
		end,
		CreateHumanoidModelFromDescription = function(self, desc, rig)
			local m = J.construireR15("Player", CFrame.new(0, 3.1, 0))
			if desc then
				local c = B.cloner(desc)
				B.definirParent(c, B.M.Instance.FindFirstChildOfClass(m, "Humanoid"))
			end
			return m
		end,
		CreateHumanoidModelFromUserId = function(self, id)
			return J.construireR15("Player", CFrame.new(0, 3.1, 0))
		end,
	}
	M.Players.CreateHumanoidModelFromDescriptionAsync = M.Players.CreateHumanoidModelFromDescription
	M.Players.CreateHumanoidModelFromUserIdAsync = M.Players.CreateHumanoidModelFromUserId
	EV.Players = { PlayerAdded = true, PlayerRemoving = true }
	G.Players = {
		LocalPlayer = function()
			local ctx = H.ctx()
			return ctx.client and ctx.joueur or nil
		end,
	}
	local function serveurSeul(nom)
		if H.ctx().client then
			error(nom .. " can only be called by the backend server", 3)
		end
	end
	M.Player = {
		LoadCharacter = function(self)
			serveurSeul("LoadCharacter")
			J.chargerPersonnage(self)
		end,
		LoadCharacterAsync = function(self)
			serveurSeul("LoadCharacter")
			J.chargerPersonnage(self)
		end,
		Kick = function(self, msg)
			R.journaliser(string.format("%s est expulsé (Kick) : %s", DATA[self].props.Name, tostring(msg or "")))
			R.avertir("Un joueur a été expulsé (Kick) : " .. tostring(msg or ""), B.ouSuisJe())
			H.task.defer(function()
				J.quitter(self)
			end)
		end,
		GetMouse = function(self)
			local d = DATA[self]
			if not d.souris then
				d.souris = B.creer("PlayerMouse")
				DATA[d.souris].props.Name = "Mouse"
				DATA[d.souris].joueur = self
			end
			return d.souris
		end,
		IsInGroup = function()
			return false
		end,
		GetRankInGroup = function()
			return 0
		end,
		GetRoleInGroup = function()
			return "Guest"
		end,
		IsFriendsWith = function()
			return false
		end,
		GetFriendsOnline = function()
			return {}
		end,
		GetJoinData = function()
			return { LaunchData = "", TeleportData = nil }
		end,
		HasAppearanceLoaded = function()
			return true
		end,
		DistanceFromCharacter = function(self, pos)
			local perso = DATA[self].props.Character
			local hrp = perso and B.M.Instance.FindFirstChild(perso, "HumanoidRootPart")
			if not hrp then
				return 0
			end
			return (DATA[hrp].props.CFrame.Position - pos).Magnitude
		end,
		GetNetworkPing = function()
			return 0.05
		end,
		RequestStreamAroundAsync = function() end,
		ClearCharacterAppearance = function() end,
		GetUnder13 = function()
			return false
		end,
	}
	EV.Player = { CharacterAdded = true, CharacterRemoving = true, CharacterAppearanceLoaded = true, Chatted = true }

	------------------------------------------------------------------ Humanoid
	local humanoides = {}
	J.humanoides = humanoides
	local function persoDe(hum)
		return DATA[hum].parent
	end
	local function racineDe(hum)
		local p = persoDe(hum)
		if not p then
			return nil
		end
		return B.M.Instance.FindFirstChild(p, "HumanoidRootPart") or DATA[p].props.PrimaryPart
	end
	local function changerEtat(hum, d, etat)
		local avant = d.etat or Enum.HumanoidStateType.Running
		if avant == etat then
			return
		end
		if avant == Enum.HumanoidStateType.Dead then
			return
		end
		d.etat = etat
		B.emettre(hum, "StateChanged", avant, etat)
	end
	local function mourir(hum, d)
		if d.mort then
			return
		end
		d.mort = true
		changerEtat(hum, d, Enum.HumanoidStateType.Dead)
		B.emettre(hum, "Died")
		local perso = persoDe(hum)
		local nom = perso and DATA[perso].props.Name or "?"
		R.journaliser(nom .. " meurt")
		local joueur = perso and M.Players.GetPlayerFromCharacter(B.services.Players, perso)
		if joueur and B.lire(B.services.Players, "CharacterAutoLoads") ~= false then
			local delai = B.lire(B.services.Players, "RespawnTime") or 5
			H.task.delay(delai, function()
				if DATA[joueur].props.Character == perso and not DATA[joueur].parti then
					J.chargerPersonnage(joueur)
				end
			end)
		end
	end
	B.surCreation.Humanoid = function(inst, d)
		humanoides[inst] = true
		d.etat = Enum.HumanoidStateType.Running
		d.props.Health = 100
		d.props.MaxHealth = 100
		d.surDestruction = function()
			humanoides[inst] = nil
		end
	end
	S.Humanoid = {
		Health = function(i, d, v)
			v = tonumber(v)
			if not v then
				error("Unable to assign property Health. number expected", 3)
			end
			if v ~= v then
				R.avertir("Humanoid.Health reçoit NaN (calcul de dégâts cassé ?)", B.ouSuisJe())
				v = 0
			end
			local maxi = d.props.MaxHealth or 100
			v = math.clamp(v, 0, maxi)
			if d.mort then
				B.ecrire(i, "Health", v)
				return
			end
			local avant = d.props.Health or maxi
			B.ecrire(i, "Health", v)
			if v ~= avant then
				B.emettre(i, "HealthChanged", v)
			end
			if v <= 0 then
				mourir(i, d)
			end
		end,
		MaxHealth = function(i, d, v)
			B.ecrire(i, "MaxHealth", math.max(tonumber(v) or 100, 0))
			if (d.props.Health or 100) > d.props.MaxHealth then
				S.Humanoid.Health(i, d, d.props.MaxHealth)
			end
		end,
		Jump = function(i, d, v)
			B.ecrire(i, "Jump", v and true or false)
			if v and not d.mort and not d.enSaut and not d.enLAir then
				d.enSaut = true
				d.vy = d.props.UseJumpPower == false and math.sqrt(2 * 196.2 * (d.props.JumpHeight or 7.2)) or (d.props.JumpPower or 50)
				d.enLAir = true
				B.emettre(i, "Jumping", true)
				changerEtat(i, d, Enum.HumanoidStateType.Jumping)
				H.task.delay(0.1, function()
					changerEtat(i, d, Enum.HumanoidStateType.Freefall)
				end)
				H.task.delay(0.2, function()
					d.enSaut = false
					B.ecrire(i, "Jump", false)
				end)
			end
		end,
	}
	G.Humanoid = {
		RootPart = function(i, d)
			return racineDe(i)
		end,
		MoveDirection = function(i, d)
			return d.direction or Vector3.zero
		end,
		FloorMaterial = function(i, d)
			if d.enLAir or not d.sol then
				return Enum.Material.Air
			end
			return B.lire(d.sol, "Material") or Enum.Material.Plastic
		end,
		SeatPart = function()
			return nil
		end,
		Torso = function(i, d)
			local p = persoDe(i)
			return p and (B.M.Instance.FindFirstChild(p, "UpperTorso") or B.M.Instance.FindFirstChild(p, "Torso"))
		end,
	}
	EV.Humanoid = {
		Died = true, HealthChanged = true, StateChanged = true, MoveToFinished = true, Running = true, Jumping = true,
		AnimationPlayed = true, Touched = true, FreeFalling = false, Seated = false,
	}
	M.Humanoid = {
		TakeDamage = function(self, n)
			local d = DATA[self]
			local p = persoDe(self)
			if p and B.M.Instance.FindFirstChildOfClass(p, "ForceField") then
				return
			end
			S.Humanoid.Health(self, d, (d.props.Health or 100) - (tonumber(n) or 0))
		end,
		MoveTo = function(self, pos, part)
			local d = DATA[self]
			d.cible = pos
			d.ciblePart = part
			d.debutMarche = H.maintenant
			B.emettre(self, "Running", d.props.WalkSpeed or 16)
		end,
		Move = function(self, dir)
			local d = DATA[self]
			d.cible = nil
			d.direction = (dir.Magnitude > 0) and dir.Unit or Vector3.zero
		end,
		GetState = function(self)
			return DATA[self].etat or Enum.HumanoidStateType.Running
		end,
		ChangeState = function(self, etat)
			local d = DATA[self]
			if etat == Enum.HumanoidStateType.Dead then
				S.Humanoid.Health(self, d, 0)
				return
			end
			changerEtat(self, d, etat)
		end,
		SetStateEnabled = function(self, etat, oui)
			local d = DATA[self]
			d.etatsCoupes = d.etatsCoupes or {}
			d.etatsCoupes[etat] = not oui
		end,
		GetStateEnabled = function(self, etat)
			local d = DATA[self]
			return not (d.etatsCoupes and d.etatsCoupes[etat])
		end,
		EquipTool = function(self, outil)
			local p = persoDe(self)
			if p and outil then
				outil.Parent = p
			end
		end,
		UnequipTools = function(self)
			local p = persoDe(self)
			if not p then
				return
			end
			local joueur = M.Players.GetPlayerFromCharacter(B.services.Players, p)
			for _, e in table.clone(DATA[p].enfants) do
				if DATA[e].classe == "Tool" then
					local sac = joueur and B.M.Instance.FindFirstChildOfClass(joueur, "Backpack")
					B.definirParent(e, sac)
				end
			end
		end,
		LoadAnimation = function(self, anim)
			local an = B.M.Instance.FindFirstChildOfClass(self, "Animator")
			if not an then
				an = creerIn("Animator", {}, self)
			end
			return M.Animator.LoadAnimation(an, anim)
		end,
		GetPlayingAnimationTracks = function(self)
			local an = B.M.Instance.FindFirstChildOfClass(self, "Animator")
			return an and M.Animator.GetPlayingAnimationTracks(an) or {}
		end,
		AddAccessory = function(self, acc)
			local p = persoDe(self)
			if p then
				acc.Parent = p
			end
		end,
		GetAccessories = function(self)
			local p = persoDe(self)
			local t = {}
			if p then
				for _, e in DATA[p].enfants do
					if DATA[e].classe == "Accessory" then
						t[#t + 1] = e
					end
				end
			end
			return t
		end,
		RemoveAccessories = function(self)
			for _, a in M.Humanoid.GetAccessories(self) do
				B.detruire(a)
			end
		end,
		GetLimb = function()
			return Enum.Limb.Unknown
		end,
		BuildRigFromAttachments = function() end,
		GetAppliedDescription = function()
			return B.creer("HumanoidDescription")
		end,
		GetMoveVelocity = function(self)
			return (DATA[self].direction or Vector3.zero) * (DATA[self].props.WalkSpeed or 16)
		end,
	}
	-- gravité simplifiée des personnages : ils tombent jusqu'au sol (rayon vers le bas), sautent, atterrissent
	local GRAVITE = 196.2
	local function graviteHumanoide(hum, d, hrp, dh, dt)
		if dh.props.Anchored then
			d.vy = 0
			return
		end
		local perso = persoDe(hum)
		local cf = dh.props.CFrame
		-- une vitesse verticale donnée par le jeu (projection, saut) passe dans la chute
		local v = dh.vitesse
		if v and math.abs(v.Y) > 0.01 then
			d.vy = v.Y
			dh.vitesse = Vector3.new(v.X, 0, v.Z)
		end
		local vy = d.vy or 0
		local hauteur = (d.props.HipHeight or 2) + ((dh.props.Size and dh.props.Size.Y) or 2) / 2
		local params = B.typesExtra.RaycastParams.new({ FilterDescendantsInstances = { perso }, RespectCanCollide = true })
		local descente = math.max(0, -vy * dt)
		local r = Mo.raycast(cf.Position + Vector3.new(0, 1, 0), Vector3.new(0, -(1 + hauteur + descente + 0.2), 0), params)
		if r and vy <= 0 then
			local yCible = r.Position.Y + hauteur
			if math.abs(cf.Position.Y - yCible) > 0.01 then
				Mo.deplacer(hrp, cf + Vector3.new(0, yCible - cf.Position.Y, 0))
			end
			if d.enLAir then
				d.enLAir = false
				changerEtat(hum, d, Enum.HumanoidStateType.Landed)
				changerEtat(hum, d, Enum.HumanoidStateType.Running)
			end
			d.vy = 0
			d.sol = r.Instance
			return
		end
		d.sol = nil
		if not r and not d.enLAir then
			d.enLAir = true
			changerEtat(hum, d, Enum.HumanoidStateType.Freefall)
			B.emettre(hum, "FreeFalling", true)
		end
		vy -= GRAVITE * dt
		if vy < -300 then
			vy = -300
		end
		d.vy = vy
		Mo.deplacer(hrp, cf + Vector3.new(0, vy * dt, 0))
		if cf.Position.Y < (B.lire(B.workspace, "FallenPartsDestroyHeight") or -500) then
			R.journaliser((perso and DATA[perso].props.Name or "?") .. " tombe dans le vide")
			S.Humanoid.Health(hum, d, 0)
		end
	end
	J.gravite = true

	-- marche des Humanoid à chaque image
	function J.etape(dt)
		for hum in humanoides do
			local d = DATA[hum]
			if d.detruit or d.mort then
				continue
			end
			local hrp = racineDe(hum)
			if not hrp or not Mo.parts[hrp] then
				continue
			end
			local dh = DATA[hrp]
			if J.gravite and B.reglages.gravite ~= false then
				graviteHumanoide(hum, d, hrp, dh, dt)
			end
			local vit = d.props.WalkSpeed or 16
			local cf = dh.props.CFrame
			if d.cible then
				local cible = d.cible
				if d.ciblePart and DATA[d.ciblePart] then
					cible = DATA[d.ciblePart].props.CFrame * cible
				end
				local ecart = Vector3.new(cible.X - cf.Position.X, 0, cible.Z - cf.Position.Z)
				local dist = ecart.Magnitude
				if dist < 0.5 or vit <= 0 then
					d.cible = nil
					d.direction = Vector3.zero
					B.emettre(hum, "MoveToFinished", dist < 0.5)
					B.emettre(hum, "Running", 0)
				elseif H.maintenant - (d.debutMarche or 0) > 8 then
					d.cible = nil
					d.direction = Vector3.zero
					B.emettre(hum, "MoveToFinished", false)
				else
					local pas = math.min(dist, vit * dt)
					local dir = ecart / dist
					d.direction = dir
					local p = cf.Position + dir * pas
					p = Vector3.new(p.X, cf.Position.Y + (cible.Y - cf.Position.Y) * math.min(1, pas / dist), p.Z)
					Mo.deplacer(hrp, CFrame.lookAt(p, p + dir))
				end
			elseif d.direction and d.direction.Magnitude > 0 and vit > 0 then
				local p = cf.Position + d.direction * vit * dt
				Mo.deplacer(hrp, CFrame.lookAt(p, p + d.direction))
			end
		end
	end

	------------------------------------------------------------------ Animator / AnimationTrack
	local function dureeAnim()
		return B.reglages.dureeAnimation or 1
	end
	M.Animator = {
		LoadAnimation = function(self, anim)
			if not anim or not B.estUn(anim, "Animation") then
				error("Unable to cast value to Object", 2)
			end
			local id = B.lire(anim, "AnimationId")
			if id == nil or id == "" then
				R.avertir("Animation chargée sans AnimationId : " .. B.nomComplet(anim), B.ouSuisJe())
			end
			local piste = B.creer("AnimationTrack")
			local dp = DATA[piste]
			dp.props.Name = DATA[anim].props.Name
			dp.props.Animation = anim
			dp.props.Length = dureeAnim()
			dp.animateur = self
			dp.marqueurs = {}
			local da = DATA[self]
			da.pistes = da.pistes or {}
			table.insert(da.pistes, piste)
			return piste
		end,
		GetPlayingAnimationTracks = function(self)
			local t = {}
			for _, p in DATA[self].pistes or {} do
				if DATA[p].props.IsPlaying then
					t[#t + 1] = p
				end
			end
			return t
		end,
		StepAnimations = function() end,
		ApplyJointVelocities = function() end,
	}
	EV.Animator = { AnimationPlayed = true }
	local Piste = {}
	M.AnimationTrack = Piste
	EV.AnimationTrack = { Stopped = true, Ended = true, DidLoop = true, KeyframeReached = true }
	function Piste.Play(self, fondu, poids, vitesse)
		local d = DATA[self]
		d.lecture = (d.lecture or 0) + 1
		local num = d.lecture
		if vitesse then
			d.props.Speed = vitesse
		end
		d.props.IsPlaying = true
		d.props.TimePosition = 0
		B.emettre(d.animateur, "AnimationPlayed", self)
		local hum = d.animateur and DATA[d.animateur].parent
		if hum and DATA[hum].classe == "Humanoid" then
			B.emettre(hum, "AnimationPlayed", self)
		end
		local vit = math.max(d.props.Speed or 1, 0.05)
		local duree = (d.props.Length or 1) / vit
		-- repères (GetMarkerReachedSignal) : déclenchés à mi-animation
		H.task.delay(duree * 0.5, function()
			if d.lecture ~= num or not d.props.IsPlaying then
				return
			end
			for nom, s in d.marqueurs do
				s:Fire(nom)
			end
			B.emettre(self, "KeyframeReached", "Hit")
		end)
		local function finir()
			if d.lecture ~= num or not d.props.IsPlaying then
				return
			end
			if d.props.Looped then
				B.emettre(self, "DidLoop")
				H.task.delay(duree, finir)
				return
			end
			d.props.IsPlaying = false
			B.emettre(self, "Stopped")
			H.task.delay(fondu or 0.1, function()
				B.emettre(self, "Ended")
			end)
		end
		H.task.delay(duree, finir)
	end
	function Piste.Stop(self, fondu)
		local d = DATA[self]
		if d.props.IsPlaying then
			d.props.IsPlaying = false
			d.lecture = (d.lecture or 0) + 1
			B.emettre(self, "Stopped")
			H.task.delay(fondu or 0.1, function()
				B.emettre(self, "Ended")
			end)
		end
	end
	function Piste.AdjustSpeed(self, v)
		DATA[self].props.Speed = v
	end
	function Piste.AdjustWeight(self, v)
		DATA[self].props.WeightTarget = v
	end
	function Piste.GetMarkerReachedSignal(self, nom)
		local d = DATA[self]
		local s = d.marqueurs[nom]
		if not s then
			s = B.Signal.nouveau(self, "Marker:" .. nom)
			d.marqueurs[nom] = s
		end
		return s
	end
	function Piste.GetTimeOfKeyframe(self, nom)
		return (DATA[self].props.Length or 1) * 0.5
	end
	function Piste.Destroy(self)
		B.detruire(self)
	end

	------------------------------------------------------------------ Outils
	local ancienReparent = B.surReparentage
	B.surReparentage = function(inst, ancien, nouveau)
		if ancienReparent then
			ancienReparent(inst, ancien, nouveau)
		end
		local d = DATA[inst]
		if d.classe == "Tool" then
			local dansPerso = function(p)
				return p and B.M.Instance.FindFirstChildOfClass(p, "Humanoid") ~= nil
			end
			if ancien and dansPerso(ancien) and not (nouveau == ancien) then
				B.emettre(inst, "Unequipped")
			end
			if nouveau and dansPerso(nouveau) then
				-- poignée soudée à la main droite
				local poignee = B.M.Instance.FindFirstChild(inst, "Handle")
				local main = B.M.Instance.FindFirstChild(nouveau, "RightHand") or B.M.Instance.FindFirstChild(nouveau, "Right Arm")
				if poignee and main and A.estUn(DATA[poignee].classe, "BasePart") then
					local grip = d.props.Grip or CFrame.identity
					local cfMain = DATA[main].props.CFrame * CFrame.new(0, -0.15, 0)
					Mo.deplacer(poignee, cfMain * grip:Inverse())
					local w = creerIn("Weld", { Name = "RightGrip", Part0 = main, Part1 = poignee, C0 = CFrame.new(0, -0.15, 0), C1 = grip }, main)
					Mo.lierJoint(w)
					d.soudure = w
				end
				local joueur = M.Players.GetPlayerFromCharacter(B.services.Players, nouveau)
				B.emettre(inst, "Equipped", joueur and M.Player.GetMouse(joueur))
			elseif d.soudure then
				B.detruire(d.soudure)
				d.soudure = nil
			end
		end
	end
	M.Tool = {
		Activate = function(self)
			B.emettre(self, "Activated")
		end,
		Deactivate = function(self)
			B.emettre(self, "Deactivated")
		end,
	}
	EV.Tool = { Activated = true, Deactivated = true, Equipped = true, Unequipped = true }

	------------------------------------------------------------------ ProximityPrompt / ClickDetector
	M.ProximityPrompt = {
		InputHoldBegin = function(self)
			local ctx = H.ctx()
			if ctx.client then
				J.declencherInvite(ctx.joueur, self)
			end
		end,
		InputHoldEnd = function() end,
	}
	EV.ProximityPrompt = { Triggered = true, TriggerEnded = true, PromptButtonHoldBegan = true, PromptButtonHoldEnded = true, PromptShown = true, PromptHidden = true }
	EV.ProximityPromptService = { PromptTriggered = true, PromptTriggerEnded = true, PromptButtonHoldBegan = true, PromptButtonHoldEnded = true, PromptShown = true, PromptHidden = true }
	function J.declencherInvite(joueur, invite)
		local d = DATA[invite]
		if d.props.Enabled == false then
			R.journaliser("Invite désactivée : " .. B.nomComplet(invite))
			return false
		end
		local pps = B.service("ProximityPromptService")
		B.emettre(invite, "PromptShown", Enum.ProximityPromptInputType.Keyboard)
		B.emettre(pps, "PromptShown", invite, Enum.ProximityPromptInputType.Keyboard)
		local tenue = d.props.HoldDuration or 0
		if tenue > 0 then
			B.emettre(invite, "PromptButtonHoldBegan", joueur)
			B.emettre(pps, "PromptButtonHoldBegan", invite, joueur)
			H.task.wait(tenue)
			B.emettre(invite, "PromptButtonHoldEnded", joueur)
			B.emettre(pps, "PromptButtonHoldEnded", invite, joueur)
		end
		B.emettre(invite, "Triggered", joueur)
		B.emettre(pps, "PromptTriggered", invite, joueur)
		H.task.wait(0.1)
		B.emettre(invite, "TriggerEnded", joueur)
		B.emettre(pps, "PromptTriggerEnded", invite, joueur)
		return true
	end
	EV.ClickDetector = { MouseClick = true, RightMouseClick = true, MouseHoverEnter = true, MouseHoverLeave = true }

	------------------------------------------------------------------ souris, clavier
	G.PlayerMouse = {
		Hit = function(i, d)
			return d.hit or CFrame.new(0, 0, -50)
		end,
		Target = function(i, d)
			return d.cible
		end,
		X = function(i, d)
			return 640
		end,
		Y = function(i, d)
			return 360
		end,
		ViewSizeX = function()
			return 1280
		end,
		ViewSizeY = function()
			return 720
		end,
		Origin = function(i, d)
			local cam = B.cameraDe(DATA[d.joueur].ctx)
			return DATA[cam].props.CFrame or CFrame.identity
		end,
		UnitRay = function(i, d)
			local o = G.PlayerMouse.Origin(i, d).Position
			local h = (d.hit or CFrame.new(0, 0, -50)).Position
			return roblox.Ray.new(o, (h - o).Unit)
		end,
	}
	S.PlayerMouse = {
		TargetFilter = function(i, d, v)
			d.props.TargetFilter = v
		end,
		Icon = function(i, d, v)
			d.props.Icon = v
		end,
	}
	EV.PlayerMouse = { Button1Down = true, Button1Up = true, Button2Down = true, Button2Up = true, Move = true, KeyDown = true, KeyUp = true }
	EV.Mouse = EV.PlayerMouse

	function J.creerEntree(cle, etat, typeEntree)
		local io = B.creer("InputObject")
		local d = DATA[io]
		d.props.KeyCode = cle or Enum.KeyCode.Unknown
		d.props.UserInputState = etat
		d.props.UserInputType = typeEntree or Enum.UserInputType.Keyboard
		d.props.Position = Vector3.new(640, 360, 0)
		d.props.Delta = Vector3.zero
		return io
	end
	return J
end
