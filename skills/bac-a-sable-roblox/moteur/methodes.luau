-- Méthodes communes à toutes les Instances.
return function(B)
	local A, R, H = B.api, B.rapport, B.horloge
	local DATA, TYPES = B.DATA, B.TYPES
	local M, G, EV = B.M, B.G, B.EV
	local I = {}
	M.Instance = I
	local Signal = B.Signal

	local function verifInst(self, nom)
		if TYPES[self] ~= "Instance" then
			error(string.format("Expected ':' not '.' calling member function %s", nom), 3)
		end
		return DATA[self]
	end
	local function vis(self)
		return B.enfantsVisibles(DATA[self], self)
	end

	function I.FindFirstChild(self, nom, recursif)
		verifInst(self, "FindFirstChild")
		nom = tostring(nom)
		for _, e in vis(self) do
			if DATA[e].props.Name == nom then
				return e
			end
		end
		if recursif then
			for _, e in vis(self) do
				local r = I.FindFirstChild(e, nom, true)
				if r then
					return r
				end
			end
		end
		return nil
	end
	function I.FindFirstChildOfClass(self, classe)
		verifInst(self, "FindFirstChildOfClass")
		for _, e in vis(self) do
			if DATA[e].classe == classe then
				return e
			end
		end
		return nil
	end
	function I.FindFirstChildWhichIsA(self, classe, recursif)
		verifInst(self, "FindFirstChildWhichIsA")
		for _, e in vis(self) do
			if A.estUn(DATA[e].classe, classe) then
				return e
			end
		end
		if recursif then
			for _, e in vis(self) do
				local r = I.FindFirstChildWhichIsA(e, classe, true)
				if r then
					return r
				end
			end
		end
		return nil
	end
	function I.FindFirstDescendant(self, nom)
		return I.FindFirstChild(self, nom, true)
	end
	function I.FindFirstAncestor(self, nom)
		local p = DATA[self].parent
		while p do
			if DATA[p].props.Name == nom then
				return p
			end
			p = DATA[p].parent
		end
		return nil
	end
	function I.FindFirstAncestorOfClass(self, classe)
		local p = DATA[self].parent
		while p do
			if DATA[p].classe == classe then
				return p
			end
			p = DATA[p].parent
		end
		return nil
	end
	function I.FindFirstAncestorWhichIsA(self, classe)
		local p = DATA[self].parent
		while p do
			if A.estUn(DATA[p].classe, classe) then
				return p
			end
			p = DATA[p].parent
		end
		return nil
	end
	function I.GetChildren(self)
		verifInst(self, "GetChildren")
		return table.clone(vis(self))
	end
	function I.GetDescendants(self)
		verifInst(self, "GetDescendants")
		local t = {}
		local function f(i)
			for _, e in vis(i) do
				t[#t + 1] = e
				f(e)
			end
		end
		f(self)
		return t
	end
	function I.IsA(self, classe)
		verifInst(self, "IsA")
		return A.estUn(DATA[self].classe, classe)
	end
	function I.IsDescendantOf(self, autre)
		if autre == nil then
			return false
		end
		return B.estDescendantDe(self, autre)
	end
	function I.IsAncestorOf(self, autre)
		if autre == nil then
			return false
		end
		return B.estDescendantDe(autre, self)
	end
	function I.GetFullName(self)
		return B.nomComplet(self)
	end
	function I.Clone(self)
		verifInst(self, "Clone")
		return B.cloner(self)
	end
	local function local_(self)
		local ctx = H.ctx()
		return ctx and ctx.client and not B.partage(self, DATA[self], ctx, "Parent") and ctx
	end
	function I.Destroy(self)
		verifInst(self, "Destroy")
		local ctx = local_(self)
		if ctx then
			B.ecrireOmbre(self, DATA[self], ctx, "Parent", nil)
			return
		end
		B.detruire(self)
	end
	function I.Remove(self)
		B.definirParent(self, nil)
	end
	function I.ClearAllChildren(self)
		for _, e in table.clone(vis(self)) do
			I.Destroy(e)
		end
	end
	function I.WaitForChild(self, nom, delai)
		verifInst(self, "WaitForChild")
		nom = tostring(nom)
		local e = I.FindFirstChild(self, nom)
		if e then
			return e
		end
		local co = coroutine.running()
		local fini = false
		local conn
		local avertDejaFait = false
		conn = B.signal(self, "ChildAdded"):Connect(function(c)
			if not fini and DATA[c].props.Name == nom and I.FindFirstChild(self, nom) ~= nil then
				fini = true
				conn:Disconnect()
				H.reprendre(co, c)
			end
		end)
		-- après un renommage aussi
		H.lancer(function()
			local attendu = 0
			while not fini do
				H.task.wait(0.25)
				attendu += 0.25
				local r = I.FindFirstChild(self, nom)
				if r and not fini then
					fini = true
					conn:Disconnect()
					H.reprendre(co, r)
					return
				end
				if delai and attendu >= delai and not fini then
					fini = true
					conn:Disconnect()
					H.reprendre(co, nil)
					return
				end
				if not delai and attendu >= 5 and not avertDejaFait then
					avertDejaFait = true
					R.avertir(string.format("Infinite yield possible on '%s:WaitForChild(\"%s\")'", B.nomComplet(self), nom), B.nomComplet(H.scriptDe[co] or self))
				end
			end
		end, H.ctxDe[co], nil)
		return coroutine.yield()
	end

	-- attributs
	local typesAttribut = {
		string = true, boolean = true, number = true, UDim = true, UDim2 = true, BrickColor = true, Color3 = true,
		Vector2 = true, Vector3 = true, CFrame = true, NumberSequence = true, ColorSequence = true, NumberRange = true,
		Rect = true, Font = true, EnumItem = true,
	}
	local RIEN = {}
	function I.GetAttribute(self, nom)
		local d = DATA[self]
		if d.ombres then
			local o = B.ombreLue(d)
			if o and o.attrs[nom] ~= nil then
				local v = o.attrs[nom]
				if v == RIEN then
					return nil
				end
				return v
			end
		end
		return d.attrs[nom]
	end
	function I.GetAttributes(self)
		local d = DATA[self]
		local t = table.clone(d.attrs)
		if d.ombres then
			local o = B.ombreLue(d)
			if o then
				for k, v in o.attrs do
					t[k] = v ~= RIEN and v or nil
				end
			end
		end
		return t
	end
	function I.SetAttribute(self, nom, v)
		local d = DATA[self]
		if v ~= nil and not typesAttribut[typeof(v)] then
			error(string.format("%s is not a supported attribute type", typeof(v)), 2)
		end
		if type(nom) ~= "string" or #nom > 100 or nom:find("^RBX") then
			error("Attribute name is invalid: " .. tostring(nom), 2)
		end
		local ctx = H.ctx()
		if ctx and ctx.client and not B.partage(self, d, ctx, "Attribut") then
			local o = B.ombre(d, ctx)
			local avant = I.GetAttribute(self, nom)
			o.attrs[nom] = v == nil and RIEN or v
			if d.classe == "Player" or A.estUn(d.classe, "Model") then
				B.avertirLocal(self, d, ctx, "l'attribut « " .. nom .. " »")
			end
			if avant ~= v then
				B.emettrePour(ctx, self, "AttributeChanged", nom)
				local s = d.asig and d.asig[nom]
				if s then
					s:FirePour(ctx)
				end
			end
			return
		end
		local avant = d.attrs[nom]
		d.attrs[nom] = v
		if avant ~= v then
			B.emettre(self, "AttributeChanged", nom)
			local s = d.asig and d.asig[nom]
			if s then
				s:Fire()
			end
		end
	end
	function I.GetAttributeChangedSignal(self, nom)
		local d = DATA[self]
		d.asig = d.asig or {}
		local s = d.asig[nom]
		if not s then
			s = Signal.nouveau(self, "AttributeChanged:" .. nom)
			d.asig[nom] = s
		end
		return s
	end
	function I.GetPropertyChangedSignal(self, nom)
		local d = DATA[self]
		local r = B.resoudre(d.classe, nom)
		if nom ~= "Name" and nom ~= "Parent" and not (r and (r[1] == "p" or r[1] == "g")) then
			error(string.format("%s is not a valid property name.", tostring(nom)), 2)
		end
		d.psig = d.psig or {}
		local s = d.psig[nom]
		if not s then
			s = Signal.nouveau(self, "Changed:" .. nom)
			d.psig[nom] = s
		end
		return s
	end
	-- étiquettes
	function I.AddTag(self, tag)
		if not DATA[self].tags[tag] then
			B.ajouterTag(self, tag)
			if B.surTagAjoute then
				B.surTagAjoute(self, tag)
			end
		end
	end
	function I.RemoveTag(self, tag)
		local d = DATA[self]
		if d.tags[tag] then
			d.tags[tag] = nil
			if B.tags[tag] then
				B.tags[tag][self] = nil
			end
			if B.surTagRetire then
				B.surTagRetire(self, tag)
			end
		end
	end
	function I.HasTag(self, tag)
		return DATA[self].tags[tag] == true
	end
	function I.GetTags(self)
		local t = {}
		for k in DATA[self].tags do
			table.insert(t, k)
		end
		return t
	end
	function I.GetActor()
		return nil
	end
	function I.GetDebugId(self)
		return tostring(self):sub(1, 8)
	end
	function I.IsPropertyModified(self, nom)
		return DATA[self].props[nom] ~= nil
	end
	function I.GetStyled(self, nom)
		return self[nom]
	end

	-- événements gérés par le bac à sable pour toutes les Instances
	EV.Instance = {
		Changed = true, ChildAdded = true, ChildRemoved = true, DescendantAdded = true, DescendantRemoving = true,
		AncestryChanged = true, Destroying = true, AttributeChanged = true,
	}
end
