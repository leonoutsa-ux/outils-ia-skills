-- Le monde 3D simplifié : pièces, soudures, déplacements, contacts (Touched), rayons et zones.
-- Pas de gravité ni de collisions physiques : les objets bougent seulement quand un script ou une vitesse les déplace.
local roblox = require("@lune/roblox")
return function(B)
	local A, R, H = B.api, B.rapport, B.horloge
	local DATA, TYPES = B.DATA, B.TYPES
	local M, G, S, EV = B.M, B.G, B.S, B.EV
	local CFrame, Vector3, Enum = roblox.CFrame, roblox.Vector3, B.Enum
	local Mo = {}
	B.monde = Mo

	------------------------------------------------------------------ grille spatiale
	local TAILLE = 32
	local cellules = {}
	local cellulesDe = setmetatable({}, { __mode = "k" })
	local grands = {}
	local partsMonde = {} -- toutes les BasePart dans Workspace
	Mo.parts = partsMonde
	local function aabb(d)
		local cf = d.props.CFrame or CFrame.identity
		local s = d.props.Size or A.defauts(d.classe).Size or Vector3.one
		local hx, hy, hz = s.X / 2, s.Y / 2, s.Z / 2
		local X, Y, Z = cf.XVector, cf.YVector, cf.ZVector
		local ex = math.abs(X.X) * hx + math.abs(Y.X) * hy + math.abs(Z.X) * hz
		local ey = math.abs(X.Y) * hx + math.abs(Y.Y) * hy + math.abs(Z.Y) * hz
		local ez = math.abs(X.Z) * hx + math.abs(Y.Z) * hy + math.abs(Z.Z) * hz
		local p = cf.Position
		return p.X - ex, p.Y - ey, p.Z - ez, p.X + ex, p.Y + ey, p.Z + ez
	end
	Mo.aabb = aabb
	local function retirerGrille(p)
		local ks = cellulesDe[p]
		if ks then
			for _, k in ks do
				local c = cellules[k]
				if c then
					c[p] = nil
				end
			end
			cellulesDe[p] = nil
		end
		grands[p] = nil
	end
	local function indexer(p)
		retirerGrille(p)
		if not partsMonde[p] then
			return
		end
		local d = DATA[p]
		local x0, y0, z0, x1, y1, z1 = aabb(d)
		if (x1 - x0) > 8 * TAILLE or (y1 - y0) > 8 * TAILLE or (z1 - z0) > 8 * TAILLE then
			grands[p] = true
			return
		end
		local ks = {}
		for ix = x0 // TAILLE, x1 // TAILLE do
			for iy = y0 // TAILLE, y1 // TAILLE do
				for iz = z0 // TAILLE, z1 // TAILLE do
					local k = ix .. "," .. iy .. "," .. iz
					local c = cellules[k]
					if not c then
						c = {}
						cellules[k] = c
					end
					c[p] = true
					ks[#ks + 1] = k
				end
			end
		end
		cellulesDe[p] = ks
	end
	Mo.indexer = indexer
	local tampon = 0
	local vus = setmetatable({}, { __mode = "k" })
	function Mo.candidats(x0, y0, z0, x1, y1, z1)
		tampon += 1
		local res = {}
		local nbCellules = (x1 // TAILLE - x0 // TAILLE + 1) * (y1 // TAILLE - y0 // TAILLE + 1) * (z1 // TAILLE - z0 // TAILLE + 1)
		if nbCellules > 4000 then
			for p in partsMonde do
				res[#res + 1] = p
			end
			return res
		end
		for ix = x0 // TAILLE, x1 // TAILLE do
			for iy = y0 // TAILLE, y1 // TAILLE do
				for iz = z0 // TAILLE, z1 // TAILLE do
					local c = cellules[ix .. "," .. iy .. "," .. iz]
					if c then
						for p in c do
							if vus[p] ~= tampon then
								vus[p] = tampon
								res[#res + 1] = p
							end
						end
					end
				end
			end
		end
		for p in grands do
			if vus[p] ~= tampon then
				vus[p] = tampon
				res[#res + 1] = p
			end
		end
		return res
	end

	------------------------------------------------------------------ géométrie
	local function demi(d)
		local s = d.props.Size or A.defauts(d.classe).Size or Vector3.one
		return s.X / 2, s.Y / 2, s.Z / 2
	end
	local function estBoule(d)
		local sh = d.props.Shape
		return sh == Enum.PartType.Ball
	end
	-- distance² d'un point au pavé
	function Mo.distancePoint(d, point)
		local cf = d.props.CFrame or CFrame.identity
		local l = cf:PointToObjectSpace(point)
		local hx, hy, hz = demi(d)
		if estBoule(d) then
			local r = math.min(hx, hy, hz)
			return math.max(l.Magnitude - r, 0)
		end
		local dx = math.max(math.abs(l.X) - hx, 0)
		local dy = math.max(math.abs(l.Y) - hy, 0)
		local dz = math.max(math.abs(l.Z) - hz, 0)
		return math.sqrt(dx * dx + dy * dy + dz * dz)
	end
	-- deux pavés orientés se touchent-ils ? (axes séparateurs)
	function Mo.pavesSeTouchent(cfA, sA, cfB, sB, marge)
		marge = marge or 0
		local a = { cfA.XVector, cfA.YVector, cfA.ZVector }
		local b = { cfB.XVector, cfB.YVector, cfB.ZVector }
		local ha = { sA.X / 2 + marge, sA.Y / 2 + marge, sA.Z / 2 + marge }
		local hb = { sB.X / 2 + marge, sB.Y / 2 + marge, sB.Z / 2 + marge }
		local t = cfB.Position - cfA.Position
		local function separe(axe)
			local m = axe.Magnitude
			if m < 1e-6 then
				return false
			end
			axe = axe / m
			local ra = math.abs(a[1]:Dot(axe)) * ha[1] + math.abs(a[2]:Dot(axe)) * ha[2] + math.abs(a[3]:Dot(axe)) * ha[3]
			local rb = math.abs(b[1]:Dot(axe)) * hb[1] + math.abs(b[2]:Dot(axe)) * hb[2] + math.abs(b[3]:Dot(axe)) * hb[3]
			return math.abs(t:Dot(axe)) > ra + rb
		end
		for i = 1, 3 do
			if separe(a[i]) or separe(b[i]) then
				return false
			end
		end
		for i = 1, 3 do
			for j = 1, 3 do
				if separe(a[i]:Cross(b[j])) then
					return false
				end
			end
		end
		return true
	end
	function Mo.partsSeTouchent(da, db, marge)
		if estBoule(da) and estBoule(db) then
			local ra = math.min(demi(da))
			local rb = math.min(demi(db))
			return (da.props.CFrame.Position - db.props.CFrame.Position).Magnitude <= ra + rb + (marge or 0)
		end
		return Mo.pavesSeTouchent(da.props.CFrame or CFrame.identity, da.props.Size or A.defauts(da.classe).Size, db.props.CFrame or CFrame.identity, db.props.Size or A.defauts(db.classe).Size, marge)
	end
	-- rayon contre pavé : renvoie t (0..1), normale
	function Mo.rayonPave(d, origine, dir)
		local cf = d.props.CFrame or CFrame.identity
		local hx, hy, hz = demi(d)
		local o = cf:PointToObjectSpace(origine)
		local v = cf:VectorToObjectSpace(dir)
		if estBoule(d) then
			local r = math.min(hx, hy, hz)
			local a = v:Dot(v)
			local b = 2 * o:Dot(v)
			local c = o:Dot(o) - r * r
			local disc = b * b - 4 * a * c
			if disc < 0 or a == 0 then
				return nil
			end
			local t = (-b - math.sqrt(disc)) / (2 * a)
			if t < 0 then
				t = 0
			end
			if t > 1 then
				return nil
			end
			local p = o + v * t
			return t, cf:VectorToWorldSpace(p.Unit)
		end
		local tmin, tmax = 0, 1
		local nAxe, nSigne = 0, 0
		local oo = { o.X, o.Y, o.Z }
		local vv = { v.X, v.Y, v.Z }
		local hh = { hx, hy, hz }
		for i = 1, 3 do
			if math.abs(vv[i]) < 1e-9 then
				if oo[i] < -hh[i] or oo[i] > hh[i] then
					return nil
				end
			else
				local t1 = (-hh[i] - oo[i]) / vv[i]
				local t2 = (hh[i] - oo[i]) / vv[i]
				local s = -1
				if t1 > t2 then
					t1, t2 = t2, t1
					s = 1
				end
				if t1 > tmin then
					tmin = t1
					nAxe, nSigne = i, s
				end
				if t2 < tmax then
					tmax = t2
				end
				if tmin > tmax then
					return nil
				end
			end
		end
		local n = Vector3.new(nAxe == 1 and nSigne or 0, nAxe == 2 and nSigne or 0, nAxe == 3 and nSigne or 0)
		if nAxe == 0 then
			n = -dir.Unit
			return tmin, n
		end
		return tmin, cf:VectorToWorldSpace(n)
	end

	------------------------------------------------------------------ filtres
	local function preparerFiltre(params)
		if not params then
			return function()
				return true
			end, false, nil
		end
		local liste = params.FilterDescendantsInstances or {}
		local set = {}
		for _, i in liste do
			set[i] = true
		end
		local ft = params.FilterType
		local nomFt = ft and tostring(ft.Name) or "Exclude"
		local inclure = nomFt == "Include" or nomFt == "Whitelist"
		local function dansListe(p)
			local i = p
			while i do
				if set[i] then
					return true
				end
				i = DATA[i].parent
			end
			return false
		end
		local f = function(p)
			if inclure then
				return dansListe(p)
			end
			return not dansListe(p)
		end
		return f, params.RespectCanCollide, params.MaxParts
	end
	local function interrogeable(d)
		if d.ctxCreateur and d.ctxCreateur ~= H.ctx() then
			return false
		end
		local v = d.props.CanQuery
		if v == nil then
			v = true
		end
		return v
	end

	------------------------------------------------------------------ requêtes Workspace
	function Mo.raycast(origine, dir, params)
		local filtre, respecte = preparerFiltre(params)
		local fin = origine + dir
		local x0, y0, z0 = math.min(origine.X, fin.X), math.min(origine.Y, fin.Y), math.min(origine.Z, fin.Z)
		local x1, y1, z1 = math.max(origine.X, fin.X), math.max(origine.Y, fin.Y), math.max(origine.Z, fin.Z)
		local meilleur, mt, mn = nil, math.huge, nil
		for _, p in Mo.candidats(x0, y0, z0, x1, y1, z1) do
			local d = DATA[p]
			if interrogeable(d) and (not respecte or d.props.CanCollide ~= false) and filtre(p) then
				local t, n = Mo.rayonPave(d, origine, dir)
				if t and t < mt then
					meilleur, mt, mn = p, t, n
				end
			end
		end
		if meilleur then
			local pos = origine + dir * mt
			local dm = DATA[meilleur]
			if dm.estTerrain then
				local r = B.typesExtra.resultatRayon(meilleur, pos, mn, dir.Magnitude * mt)
				rawset(r, "Instance", B.G.Workspace.Terrain(B.workspace, DATA[B.workspace]))
				rawset(r, "Material", dm.props.Material)
				return r
			end
			return B.typesExtra.resultatRayon(meilleur, pos, mn, dir.Magnitude * mt)
		end
		return nil
	end
	function Mo.dansRayon(centre, r, params)
		local filtre, _, maxi = preparerFiltre(params)
		local res = {}
		for _, p in Mo.candidats(centre.X - r, centre.Y - r, centre.Z - r, centre.X + r, centre.Y + r, centre.Z + r) do
			local d = DATA[p]
			if interrogeable(d) and filtre(p) and Mo.distancePoint(d, centre) <= r then
				res[#res + 1] = p
				if maxi and maxi > 0 and #res >= maxi then
					break
				end
			end
		end
		return res
	end
	function Mo.dansBoite(cf, taille, params)
		local filtre, _, maxi = preparerFiltre(params)
		local tmp = { props = { CFrame = cf, Size = taille }, classe = "Part" }
		local x0, y0, z0, x1, y1, z1 = aabb(tmp)
		local res = {}
		for _, p in Mo.candidats(x0, y0, z0, x1, y1, z1) do
			local d = DATA[p]
			if interrogeable(d) and filtre(p) and Mo.pavesSeTouchent(cf, taille, d.props.CFrame or CFrame.identity, d.props.Size or A.defauts(d.classe).Size) then
				res[#res + 1] = p
				if maxi and maxi > 0 and #res >= maxi then
					break
				end
			end
		end
		return res
	end

	------------------------------------------------------------------ soudures et assemblages
	local joints = {} -- part -> set de joints
	local function jointActif(dj)
		if dj.props.Enabled == false then
			return false
		end
		return dj.props.Part0 ~= nil and dj.props.Part1 ~= nil and dj.parent ~= nil
	end
	local function lier(j)
		local dj = DATA[j]
		for _, cle in { "Part0", "Part1" } do
			local p = dj.props[cle]
			if p then
				joints[p] = joints[p] or {}
				joints[p][j] = true
			end
		end
	end
	local function delier(j, ancienne)
		if ancienne and joints[ancienne] then
			joints[ancienne][j] = nil
		end
	end
	function Mo.assemblage(p, sauf)
		local vu = { [p] = true }
		local liste = { p }
		local i = 1
		while i <= #liste do
			local q = liste[i]
			i += 1
			local js = joints[q]
			if js then
				for j in js do
					local dj = DATA[j]
					if j ~= sauf and not dj.detruit and jointActif(dj) then
						local autre = dj.props.Part0 == q and dj.props.Part1 or dj.props.Part0
						if autre and not vu[autre] then
							vu[autre] = true
							liste[#liste + 1] = autre
						end
					end
				end
			end
		end
		return liste
	end
	local function poserCF(p, cf)
		local d = DATA[p]
		local avant = d.props.CFrame
		d.props.CFrame = cf
		if partsMonde[p] then
			indexer(p)
		end
		if avant ~= cf then
			if d.sig.Changed then
				d.sig.Changed:Fire("CFrame")
				d.sig.Changed:Fire("Position")
			end
			if d.psig then
				if d.psig.CFrame then
					d.psig.CFrame:Fire()
				end
				if d.psig.Position then
					d.psig.Position:Fire()
				end
			end
		end
	end
	Mo.poserCF = poserCF
	-- déplace une pièce et tout ce qui lui est soudé
	function Mo.deplacer(p, cf, sauf)
		local d = DATA[p]
		local ancien = d.props.CFrame or CFrame.identity
		local delta = cf * ancien:Inverse()
		local liste = Mo.assemblage(p, sauf)
		poserCF(p, cf)
		for i = 2, #liste do
			local q = liste[i]
			poserCF(q, delta * (DATA[q].props.CFrame or CFrame.identity))
		end
	end
	local function caler(j)
		local dj = DATA[j]
		if not jointActif(dj) then
			return
		end
		if A.estUn(dj.classe, "JointInstance") then
			local p0, p1 = dj.props.Part0, dj.props.Part1
			local c0 = dj.props.C0 or CFrame.identity
			local c1 = dj.props.C1 or CFrame.identity
			local cf0 = DATA[p0].props.CFrame or CFrame.identity
			Mo.deplacer(p1, cf0 * c0 * c1:Inverse(), j)
		end
	end
	B.surCreation.JointInstance = function(inst, d)
		d.surChange = function(i, cle, v, avant)
			if cle == "Part0" or cle == "Part1" then
				delier(i, avant)
				lier(i)
				caler(i)
			elseif cle == "C0" or cle == "C1" or cle == "Enabled" then
				caler(i)
			end
		end
		d.apresClone = function(i)
			lier(i)
		end
	end
	local function surChangeSimple(i, cle, v, avant)
		if cle == "Part0" or cle == "Part1" then
			delier(i, avant)
			lier(i)
		end
	end
	B.surCreation.WeldConstraint = function(inst, d)
		d.surChange = surChangeSimple
		d.apresClone = function(i)
			lier(i)
		end
	end
	B.surCreation.NoCollisionConstraint = function(inst, d) end
	function Mo.lierJoint(j)
		lier(j)
	end

	------------------------------------------------------------------ BasePart
	local BP = {}
	M.BasePart = BP
	G.BasePart = {}
	S.BasePart = {}
	local function cfDe(d)
		return d.props.CFrame or CFrame.identity
	end
	G.BasePart.Position = function(i, d)
		return (B.vue(d, "CFrame") or CFrame.identity).Position
	end
	S.BasePart.Position = function(i, d, v)
		if typeof(v) ~= "Vector3" then
			error("Unable to assign property Position. Vector3 expected, got " .. typeof(v), 3)
		end
		Mo.deplacer(i, cfDe(d).Rotation + v)
	end
	S.BasePart.CFrame = function(i, d, v)
		if typeof(v) ~= "CFrame" then
			error("Unable to assign property CFrame. CFrame expected, got " .. typeof(v), 3)
		end
		Mo.deplacer(i, v)
	end
	local function orientation(cf)
		local x, y, z = cf:ToOrientation()
		return Vector3.new(math.deg(x), math.deg(y), math.deg(z))
	end
	G.BasePart.Orientation = function(i, d)
		return orientation(B.vue(d, "CFrame") or CFrame.identity)
	end
	S.BasePart.Orientation = function(i, d, v)
		local cf = CFrame.new(cfDe(d).Position) * CFrame.fromOrientation(math.rad(v.X), math.rad(v.Y), math.rad(v.Z))
		Mo.deplacer(i, cf)
	end
	G.BasePart.Rotation = function(i, d)
		local x, y, z = cfDe(d):ToEulerAnglesXYZ()
		return Vector3.new(math.deg(x), math.deg(y), math.deg(z))
	end
	S.BasePart.Rotation = function(i, d, v)
		Mo.deplacer(i, CFrame.new(cfDe(d).Position) * CFrame.Angles(math.rad(v.X), math.rad(v.Y), math.rad(v.Z)))
	end
	S.BasePart.Size = function(i, d, v)
		if typeof(v) ~= "Vector3" then
			error("Unable to assign property Size. Vector3 expected, got " .. typeof(v), 3)
		end
		B.ecrire(i, "Size", Vector3.new(math.max(v.X, 0.001), math.max(v.Y, 0.001), math.max(v.Z, 0.001)))
		if partsMonde[i] then
			indexer(i)
		end
	end
	G.BasePart.BrickColor = function(i, d)
		return roblox.BrickColor.new(d.props.Color or A.defauts(d.classe).Color or roblox.Color3.new(0.6, 0.6, 0.6))
	end
	S.BasePart.BrickColor = function(i, d, v)
		if type(v) == "string" or type(v) == "number" then
			v = roblox.BrickColor.new(v)
		end
		B.ecrire(i, "Color", v.Color)
	end
	local function vitesse(d)
		return d.vitesse or Vector3.zero
	end
	G.BasePart.AssemblyLinearVelocity = function(i, d)
		return vitesse(d)
	end
	G.BasePart.Velocity = G.BasePart.AssemblyLinearVelocity
	local mobiles = {}
	Mo.mobiles = mobiles
	local function poserVitesse(i, d, v)
		d.vitesse = v
		if v.Magnitude > 0 then
			mobiles[i] = true
		end
	end
	S.BasePart.AssemblyLinearVelocity = poserVitesse
	S.BasePart.Velocity = poserVitesse
	G.BasePart.AssemblyAngularVelocity = function(i, d)
		return d.vitesseAng or Vector3.zero
	end
	S.BasePart.AssemblyAngularVelocity = function(i, d, v)
		d.vitesseAng = v
	end
	S.BasePart.RotVelocity = S.BasePart.AssemblyAngularVelocity
	G.BasePart.Mass = function(i, d)
		local s = d.props.Size or A.defauts(d.classe).Size
		return s.X * s.Y * s.Z * 0.7
	end
	G.BasePart.AssemblyMass = function(i, d)
		local m = 0
		for _, p in Mo.assemblage(i) do
			m += G.BasePart.Mass(p, DATA[p])
		end
		return m
	end
	G.BasePart.AssemblyRootPart = function(i, d)
		return Mo.assemblage(i)[1]
	end
	G.BasePart.AssemblyCenterOfMass = function(i, d)
		return cfDe(d).Position
	end
	G.BasePart.CenterOfMass = G.BasePart.AssemblyCenterOfMass
	G.BasePart.ExtentsSize = function(i, d)
		return d.props.Size or A.defauts(d.classe).Size
	end
	function BP.GetMass(self)
		return self.Mass
	end
	function BP.GetPivot(self)
		local d = DATA[self]
		return cfDe(d) * (d.props.PivotOffset or CFrame.identity)
	end
	function BP.PivotTo(self, cf)
		local d = DATA[self]
		Mo.deplacer(self, cf * (d.props.PivotOffset or CFrame.identity):Inverse())
	end
	function BP.GetTouchingParts(self)
		local d = DATA[self]
		local x0, y0, z0, x1, y1, z1 = aabb(d)
		local res = {}
		for _, p in Mo.candidats(x0 - 0.1, y0 - 0.1, z0 - 0.1, x1 + 0.1, y1 + 0.1, z1 + 0.1) do
			if p ~= self and Mo.partsSeTouchent(d, DATA[p], 0.05) then
				res[#res + 1] = p
			end
		end
		return res
	end
	function BP.GetConnectedParts(self, recursif)
		local l = Mo.assemblage(self)
		table.remove(l, 1)
		return l
	end
	function BP.GetJoints(self)
		local t = {}
		for j in joints[self] or {} do
			if not DATA[j].detruit then
				t[#t + 1] = j
			end
		end
		return t
	end
	function BP.BreakJoints(self)
		for j in joints[self] or {} do
			if A.estUn(DATA[j].classe, "JointInstance") or DATA[j].classe == "WeldConstraint" then
				B.detruire(j)
			end
		end
	end
	function BP.GetRootPart(self)
		return Mo.assemblage(self)[1]
	end
	function BP.ApplyImpulse(self, imp)
		local m = math.max(self.AssemblyMass, 0.01)
		local racine = self
		local d = DATA[racine]
		poserVitesse(racine, d, vitesse(d) + imp / m)
	end
	function BP.ApplyImpulseAtPosition(self, imp)
		BP.ApplyImpulse(self, imp)
	end
	function BP.ApplyAngularImpulse() end
	function BP.SetNetworkOwner(self, joueur)
		local d = DATA[self]
		if d.props.Anchored then
			error("Network Ownership API cannot be called on Anchored parts or parts welded to Anchored parts.", 2)
		end
		if joueur ~= nil and not B.estUn(joueur, "Player") then
			error("SetNetworkOwner: argument must be a Player or nil", 2)
		end
		d.proprietaire = joueur
	end
	function BP.GetNetworkOwner(self)
		return DATA[self].proprietaire
	end
	function BP.SetNetworkOwnershipAuto(self)
		DATA[self].proprietaire = nil
	end
	function BP.CanSetNetworkOwnership(self)
		return not DATA[self].props.Anchored, nil
	end
	function BP.CanCollideWith()
		return true
	end
	function BP.GetVelocityAtPosition(self)
		return vitesse(DATA[self])
	end
	function BP.GetClosestPointOnSurface(self, p)
		local d = DATA[self]
		local cf = cfDe(d)
		local l = cf:PointToObjectSpace(p)
		local hx, hy, hz = demi(d)
		return cf:PointToWorldSpace(Vector3.new(math.clamp(l.X, -hx, hx), math.clamp(l.Y, -hy, hy), math.clamp(l.Z, -hz, hz)))
	end
	-- entrée/sortie de Workspace
	table.insert(B.surEntreeMonde, function(inst)
		local function f(i)
			local d = DATA[i]
			if A.estUn(d.classe, "BasePart") and d.classe ~= "Terrain" and B.workspace and B.estDescendantDe(i, B.workspace) then
				partsMonde[i] = true
				indexer(i)
			end
			if (A.estUn(d.classe, "JointInstance") or d.classe == "WeldConstraint") then
				lier(i)
			end
		end
		f(inst)
		B.pourChaqueDescendant(inst, f)
	end)
	table.insert(B.surSortieMonde, function(inst)
		local function f(i)
			if partsMonde[i] then
				partsMonde[i] = nil
				retirerGrille(i)
				mobiles[i] = nil
			end
		end
		f(inst)
		B.pourChaqueDescendant(inst, f)
	end)
	-- une pièce qui passe de ReplicatedStorage à Workspace (déjà dans le jeu)
	B.surReparentage = function(inst, ancien, nouveau)
		if not B.workspace then
			return
		end
		local avantWS = ancien and (ancien == B.workspace or B.estDescendantDe(ancien, B.workspace))
		local apresWS = nouveau and (nouveau == B.workspace or B.estDescendantDe(nouveau, B.workspace))
		if avantWS == apresWS then
			return
		end
		local function f(i)
			local d = DATA[i]
			if A.estUn(d.classe, "BasePart") and d.classe ~= "Terrain" then
				if apresWS then
					partsMonde[i] = true
					indexer(i)
				else
					partsMonde[i] = nil
					retirerGrille(i)
					mobiles[i] = nil
				end
			end
			if apresWS and (A.estUn(d.classe, "JointInstance") or d.classe == "WeldConstraint") then
				lier(i)
			end
		end
		f(inst)
		B.pourChaqueDescendant(inst, f)
	end

	------------------------------------------------------------------ Attachment
	G.Attachment = {}
	S.Attachment = {}
	local function cfParent(d)
		local p = d.parent
		if p and A.estUn(DATA[p].classe, "BasePart") then
			return cfDe(DATA[p])
		end
		return CFrame.identity
	end
	G.Attachment.WorldCFrame = function(i, d)
		return cfParent(d) * (d.props.CFrame or CFrame.identity)
	end
	G.Attachment.WorldPosition = function(i, d)
		return G.Attachment.WorldCFrame(i, d).Position
	end
	G.Attachment.Position = function(i, d)
		return (d.props.CFrame or CFrame.identity).Position
	end
	S.Attachment.Position = function(i, d, v)
		B.ecrire(i, "CFrame", (d.props.CFrame or CFrame.identity).Rotation + v)
	end
	S.Attachment.WorldCFrame = function(i, d, v)
		B.ecrire(i, "CFrame", cfParent(d):Inverse() * v)
	end
	S.Attachment.WorldPosition = function(i, d, v)
		local w = G.Attachment.WorldCFrame(i, d)
		S.Attachment.WorldCFrame(i, d, w.Rotation + v)
	end
	G.Attachment.Orientation = function(i, d)
		return orientation(d.props.CFrame or CFrame.identity)
	end
	S.Attachment.Orientation = function(i, d, v)
		B.ecrire(i, "CFrame", CFrame.new((d.props.CFrame or CFrame.identity).Position) * CFrame.fromOrientation(math.rad(v.X), math.rad(v.Y), math.rad(v.Z)))
	end
	G.Attachment.WorldOrientation = function(i, d)
		return orientation(G.Attachment.WorldCFrame(i, d))
	end
	G.Attachment.Axis = function(i, d)
		return (d.props.CFrame or CFrame.identity).XVector
	end
	G.Attachment.WorldAxis = function(i, d)
		return G.Attachment.WorldCFrame(i, d).XVector
	end
	G.Attachment.SecondaryAxis = function(i, d)
		return (d.props.CFrame or CFrame.identity).YVector
	end

	------------------------------------------------------------------ Model / PVInstance
	local Mod = {}
	M.Model = Mod
	local function partsDe(modele)
		local t = {}
		B.pourChaqueDescendant(modele, function(e)
			if A.estUn(DATA[e].classe, "BasePart") then
				t[#t + 1] = e
			end
		end)
		return t
	end
	Mo.partsDe = partsDe
	local function boite(modele, orient)
		local ps = partsDe(modele)
		if #ps == 0 then
			return orient or CFrame.identity, Vector3.zero
		end
		orient = (orient or CFrame.identity).Rotation
		local mn = Vector3.new(math.huge, math.huge, math.huge)
		local mx = -mn
		for _, p in ps do
			local d = DATA[p]
			local cf = orient:Inverse() * cfDe(d)
			local hx, hy, hz = demi(d)
			for _, sx in { -1, 1 } do
				for _, sy in { -1, 1 } do
					for _, sz in { -1, 1 } do
						local c = cf:PointToWorldSpace(Vector3.new(sx * hx, sy * hy, sz * hz))
						mn = mn:Min(c)
						mx = mx:Max(c)
					end
				end
			end
		end
		return orient * CFrame.new((mn + mx) / 2), mx - mn
	end
	function Mod.GetPivot(self)
		local d = DATA[self]
		local pp = d.props.PrimaryPart
		if pp and DATA[pp] and B.estDescendantDe(pp, self) then
			return cfDe(DATA[pp]) * (DATA[pp].props.PivotOffset or CFrame.identity)
		end
		if d.props.WorldPivot then
			return d.props.WorldPivot
		end
		local cf = boite(self)
		return cf
	end
	function Mod.PivotTo(self, cf)
		local avant = Mod.GetPivot(self)
		local delta = cf * avant:Inverse()
		for _, p in partsDe(self) do
			poserCF(p, delta * cfDe(DATA[p]))
		end
		local d = DATA[self]
		if d.props.WorldPivot then
			d.props.WorldPivot = delta * d.props.WorldPivot
		end
	end
	function Mod.GetBoundingBox(self)
		return boite(self, Mod.GetPivot(self))
	end
	function Mod.GetExtentsSize(self)
		local _, s = boite(self, Mod.GetPivot(self))
		return s
	end
	function Mod.MoveTo(self, pos)
		local p = Mod.GetPivot(self)
		Mod.PivotTo(self, p.Rotation + pos)
	end
	function Mod.TranslateBy(self, v)
		Mod.PivotTo(self, Mod.GetPivot(self) + v)
	end
	function Mod.SetPrimaryPartCFrame(self, cf)
		local pp = DATA[self].props.PrimaryPart
		if not pp then
			error("Model:SetPrimaryPartCFrame() failed because no PrimaryPart has been set, or the PrimaryPart no longer exists. Please set Model.PrimaryPart before using this.", 2)
		end
		local delta = cf * cfDe(DATA[pp]):Inverse()
		for _, p in partsDe(self) do
			poserCF(p, delta * cfDe(DATA[p]))
		end
	end
	function Mod.GetPrimaryPartCFrame(self)
		local pp = DATA[self].props.PrimaryPart
		if not pp then
			error("Model:GetPrimaryPartCFrame() failed because no PrimaryPart has been set, or the PrimaryPart no longer exists. Please set Model.PrimaryPart before using this.", 2)
		end
		return cfDe(DATA[pp])
	end
	function Mod.GetModelCFrame(self)
		return (boite(self))
	end
	function Mod.GetModelSize(self)
		local _, s = boite(self)
		return s
	end
	function Mod.GetScale(self)
		return DATA[self].echelle or 1
	end
	function Mod.ScaleTo(self, s)
		local d = DATA[self]
		local ancien = d.echelle or 1
		local f = s / ancien
		local piv = Mod.GetPivot(self)
		for _, p in partsDe(self) do
			local dp = DATA[p]
			local l = piv:ToObjectSpace(cfDe(dp))
			poserCF(p, piv * (l.Rotation + l.Position * f))
			dp.props.Size = (dp.props.Size or A.defauts(dp.classe).Size) * f
			if partsMonde[p] then
				indexer(p)
			end
		end
		d.echelle = s
	end
	M.PVInstance = {
		GetPivot = function(self)
			return CFrame.identity
		end,
		PivotTo = function() end,
	}
	M.WorldRoot = {}
	local WR = M.WorldRoot
	function WR.Raycast(self, origine, dir, params)
		if typeof(origine) ~= "Vector3" or typeof(dir) ~= "Vector3" then
			error("Unable to cast value to Vector3", 2)
		end
		return Mo.raycast(origine, dir, params)
	end
	function WR.Spherecast(self, origine, rayon, dir, params)
		return Mo.raycast(origine, dir, params)
	end
	function WR.Blockcast(self, cf, taille, dir, params)
		return Mo.raycast(cf.Position, dir, params)
	end
	function WR.Shapecast(self, part, dir, params)
		return Mo.raycast(part.Position, dir, params)
	end
	function WR.GetPartBoundsInRadius(self, pos, r, params)
		return Mo.dansRayon(pos, r, params)
	end
	function WR.GetPartBoundsInBox(self, cf, taille, params)
		return Mo.dansBoite(cf, taille, params)
	end
	function WR.GetPartsInPart(self, part, params)
		local d = DATA[part]
		local res = {}
		for _, p in Mo.dansBoite(cfDe(d), d.props.Size or A.defauts(d.classe).Size, params) do
			if p ~= part then
				res[#res + 1] = p
			end
		end
		return res
	end
	function WR.ArePartsTouchingOthers(self, liste, marge)
		for _, p in liste do
			if #BP.GetTouchingParts(p) > 0 then
				return true
			end
		end
		return false
	end
	function WR.BulkMoveTo(self, parts, cfs)
		for k, p in parts do
			Mo.deplacer(p, cfs[k])
		end
	end
	local function ignorerListe(ignore)
		local t = {}
		if typeof(ignore) == "table" then
			t = ignore
		elseif ignore then
			t = { ignore }
		end
		return B.typesExtra.RaycastParams.new({ FilterDescendantsInstances = t })
	end
	local function ancienRayon(ray, ignore, inclure)
		local p = ignorerListe(ignore)
		if inclure then
			p.FilterType = Enum.RaycastFilterType.Include
		end
		local r = Mo.raycast(ray.Origin, ray.Direction, p)
		if r then
			return r.Instance, r.Position, r.Normal, r.Material
		end
		return nil, ray.Origin + ray.Direction, Vector3.zero, Enum.Material.Air
	end
	function WR.FindPartOnRay(self, ray, ignore)
		return ancienRayon(ray, ignore)
	end
	function WR.FindPartOnRayWithIgnoreList(self, ray, ignore)
		return ancienRayon(ray, ignore)
	end
	function WR.FindPartOnRayWithWhitelist(self, ray, liste)
		return ancienRayon(ray, liste, true)
	end
	function WR.FindPartsInRegion3(self, region, ignore, maxi)
		local p = ignorerListe(ignore)
		p.MaxParts = maxi or 20
		return Mo.dansBoite(region.CFrame, region.Size, p)
	end
	WR.FindPartsInRegion3WithIgnoreList = WR.FindPartsInRegion3
	M.Workspace = {
		GetServerTimeNow = function()
			return B.debutReel + H.maintenant
		end,
		GetRealPhysicsFPS = function()
			return 60
		end,
		GetNumAwakeParts = function()
			local n = 0
			for _ in mobiles do
				n += 1
			end
			return n
		end,
		GetPhysicsThrottling = function()
			return 100
		end,
		JoinToOutsiders = function() end,
		UnjoinFromOutsiders = function() end,
		IsLoaded = function() return true end,
	}
	G.Workspace = {
		DistributedGameTime = function()
			return H.maintenant
		end,
		CurrentCamera = function(i, d)
			return B.cameraDe(H.ctx())
		end,
		Terrain = function(i, d)
			for _, e in d.enfants do
				if DATA[e].classe == "Terrain" then
					return e
				end
			end
			return nil
		end,
	}
	S.Workspace = {
		CurrentCamera = function(i, d, v)
			local ctx = H.ctx()
			ctx.camera = v
		end,
	}

	------------------------------------------------------------------ Terrain : les remplissages deviennent des boîtes invisibles (sol approximatif)
	Mo.boitesTerrain = {}
	function Mo.ajouterTerrain(cf, taille, materiau, boule)
		local nom = materiau and tostring(materiau.Name) or ""
		if nom == "Air" or nom == "Water" then
			return
		end
		local p = B.creer("Part")
		local d = DATA[p]
		d.estTerrain = true
		d.props.CFrame = cf
		d.props.Size = taille
		d.props.Anchored = true
		d.props.Material = materiau
		if boule then
			d.props.Shape = Enum.PartType.Ball
		end
		partsMonde[p] = true
		indexer(p)
		table.insert(Mo.boitesTerrain, p)
	end
	function Mo.viderTerrain()
		for _, p in Mo.boitesTerrain do
			partsMonde[p] = nil
			retirerGrille(p)
		end
		Mo.boitesTerrain = {}
	end

	------------------------------------------------------------------ Contacts (Touched)
	local surveilles = {} -- pièces avec un Touched / TouchEnded écouté
	local contacts = {} -- part -> set
	B.surNouveauSignal = function(inst, nom, s)
		if (nom == "Touched" or nom == "TouchEnded") and A.estUn(DATA[inst].classe, "BasePart") then
			surveilles[inst] = true
		end
	end
	EV.BasePart = { Touched = true, TouchEnded = true }
	local function peutToucher(d)
		local v = d.props.CanTouch
		return v == nil or v == true
	end
	function Mo.verifierContacts()
		for w in surveilles do
			local dw = DATA[w]
			if dw.detruit then
				surveilles[w] = nil
				contacts[w] = nil
				continue
			end
			local st, se = dw.sig.Touched, dw.sig.TouchEnded
			if not ((st and st:aDesEcouteurs()) or (se and se:aDesEcouteurs())) then
				continue
			end
			local nouveaux = {}
			if partsMonde[w] and peutToucher(dw) then
				local x0, y0, z0, x1, y1, z1 = aabb(dw)
				local ancreW = dw.props.Anchored == true
				for _, o in Mo.candidats(x0 - 0.1, y0 - 0.1, z0 - 0.1, x1 + 0.1, y1 + 0.1, z1 + 0.1) do
					if o ~= w then
						local dO = DATA[o]
						local memeMonde = (dO.ctxCreateur == nil and dw.ctxCreateur == nil) or dO.ctxCreateur == dw.ctxCreateur or dO.ctxCreateur == nil or dw.ctxCreateur == nil
						if memeMonde and peutToucher(dO) and not (ancreW and dO.props.Anchored) and Mo.partsSeTouchent(dw, dO, 0.05) then
							nouveaux[o] = true
						end
					end
				end
			end
			local anciens = contacts[w] or {}
			contacts[w] = nouveaux
			for o in nouveaux do
				if not anciens[o] and st then
					st:Fire(o)
				end
			end
			for o in anciens do
				if not nouveaux[o] and se then
					se:Fire(o)
				end
			end
		end
	end

	------------------------------------------------------------------ mouvement (vitesses, contraintes)
	local contraintes = {} -- BodyVelocity, LinearVelocity, BodyPosition, AlignPosition
	for _, c in { "BodyVelocity", "LinearVelocity", "BodyPosition", "AlignPosition" } do
		B.surCreation[c] = function(inst, d)
			contraintes[inst] = true
		end
	end
	for _, c in { "BodyForce", "VectorForce", "BodyGyro", "AlignOrientation", "BodyAngularVelocity", "AngularVelocity", "BodyThrust", "Torque", "LineForce" } do
		B.surCreation[c] = function(inst, d)
			R.nonSimule("physique", c, "force (ignorée)", B.ouSuisJe())
		end
	end
	local function partieDe(ci, d)
		if d.classe == "LinearVelocity" or d.classe == "AlignPosition" then
			local a = d.props.Attachment0
			if a and DATA[a].parent and A.estUn(DATA[DATA[a].parent].classe, "BasePart") then
				return DATA[a].parent
			end
			return nil
		end
		local p = d.parent
		if p and A.estUn(DATA[p].classe, "BasePart") then
			return p
		end
		return nil
	end
	function Mo.etapePhysique(dt)
		for ci in contraintes do
			local d = DATA[ci]
			if d.detruit then
				contraintes[ci] = nil
				continue
			end
			if d.props.Enabled == false or not d.parent then
				continue
			end
			local p = partieDe(ci, d)
			if not p or not partsMonde[p] then
				continue
			end
			local dp = DATA[p]
			if d.classe == "BodyVelocity" then
				poserVitesse(p, dp, d.props.Velocity or Vector3.zero)
			elseif d.classe == "LinearVelocity" then
				poserVitesse(p, dp, d.props.VectorVelocity or Vector3.zero)
			else
				local cible = d.props.Position or Vector3.zero
				local pos = cfDe(dp).Position
				local nouv = pos:Lerp(cible, math.min(1, 10 * dt))
				Mo.deplacer(p, cfDe(dp).Rotation + nouv)
			end
		end
		for p in mobiles do
			local d = DATA[p]
			if d.detruit or not partsMonde[p] then
				mobiles[p] = nil
				continue
			end
			local v = d.vitesse or Vector3.zero
			if v.Magnitude < 0.01 or d.props.Anchored then
				mobiles[p] = nil
				d.vitesse = Vector3.zero
				continue
			end
			-- un assemblage ancré ne bouge pas
			local ancre = false
			for _, q in Mo.assemblage(p) do
				if DATA[q].props.Anchored then
					ancre = true
					break
				end
			end
			if not ancre then
				Mo.deplacer(p, cfDe(d) + v * dt)
			end
			if d.amortir then
				d.vitesse = v * math.exp(-8 * dt)
			end
		end
	end
	return Mo
end
