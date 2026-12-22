-- Événements (RBXScriptSignal) : Connect, Once, Wait ; chaque connexion garde son contexte (serveur ou joueur).
return function(B)
	local H, R = B.horloge, B.rapport
	local TYPES = B.TYPES
	local Signal = {}
	Signal.__index = Signal
	local Connexion = {}
	Connexion.__index = function(c, k)
		if k == "Connected" then
			return c._ok
		end
		return Connexion[k]
	end
	function Connexion:Disconnect()
		if self._ok then
			self._ok = false
			local liste = self._sig._conns
			local i = table.find(liste, self)
			if i then
				table.remove(liste, i)
			end
			if self._sig._surVide and #liste == 0 then
				self._sig._surVide(self._sig)
			end
		end
	end
	Connexion.disconnect = Connexion.Disconnect
	Connexion.Destroy = Connexion.Disconnect
	Connexion.__tostring = function()
		return "Connection"
	end

	function Signal.nouveau(proprio, nom, opts)
		local s = setmetatable({ _conns = {}, _attente = {}, _proprio = proprio, _nom = nom }, Signal)
		if opts then
			for k, v in opts do
				s[k] = v
			end
		end
		TYPES[s] = "RBXScriptSignal"
		return s
	end

	function Signal:Connect(f)
		if type(f) ~= "function" then
			error("Attempt to connect failed: Passed value is not a function", 2)
		end
		if self._verif then
			self._verif(self)
		end
		local c = setmetatable({ _f = f, _sig = self, _ok = true, _ctx = H.ctx(), _script = H.scriptCourant() }, Connexion)
		TYPES[c] = "RBXScriptConnection"
		table.insert(self._conns, c)
		if self._surConnexion then
			self._surConnexion(self, c)
		end
		return c
	end
	Signal.connect = Signal.Connect
	Signal.ConnectParallel = Signal.Connect
	function Signal:Once(f)
		local c
		c = self:Connect(function(...)
			c:Disconnect()
			f(...)
		end)
		return c
	end
	function Signal:Wait()
		if self._verif then
			self._verif(self)
		end
		local co = coroutine.running()
		table.insert(self._attente, { co = co, ctx = H.ctx() })
		return coroutine.yield()
	end
	Signal.wait = Signal.Wait
	Signal.__tostring = function(s)
		return "Signal " .. tostring(s._nom)
	end

	-- déclenche pour tous les contextes (filtre = nil) ou seulement pour un contexte
	local declencherTout
	local function declencher(self, filtre, ...)
		if B.reglages.immediat then
			return declencherTout(self, filtre, ...)
		end
		-- mode différé : les écouteurs tournent juste après le code en cours
		local args = table.pack(...)
		local copie = table.clone(self._conns)
		local attente = self._attente
		local garde, reveil = {}, {}
		for _, a in attente do
			if filtre == nil or a.ctx == filtre then
				table.insert(reveil, a.co)
			else
				table.insert(garde, a)
			end
		end
		self._attente = garde
		if #copie == 0 and #reveil == 0 then
			return
		end
		H.differer(function()
			for _, c in copie do
				if c._ok and (filtre == nil or c._ctx == filtre) then
					if not (c._script and H.scriptsMorts[c._script]) then
						H.lancer(c._f, c._ctx, c._script, table.unpack(args, 1, args.n))
					else
						c:Disconnect()
					end
				end
			end
			for _, co in reveil do
				H.reprendre(co, table.unpack(args, 1, args.n))
			end
		end)
	end
	declencherTout = function(self, filtre, ...)
		local n = #self._conns
		if n > 0 then
			local copie = table.clone(self._conns)
			for _, c in copie do
				if c._ok and (filtre == nil or c._ctx == filtre) then
					if not (c._script and H.scriptsMorts[c._script]) then
						H.lancer(c._f, c._ctx, c._script, ...)
					else
						c:Disconnect()
					end
				end
			end
		end
		if #self._attente > 0 then
			local garde = {}
			local reveil = {}
			for _, a in self._attente do
				if filtre == nil or a.ctx == filtre then
					table.insert(reveil, a.co)
				else
					table.insert(garde, a)
				end
			end
			self._attente = garde
			for _, co in reveil do
				H.reprendre(co, ...)
			end
		end
	end
	function Signal:Fire(...)
		declencher(self, nil, ...)
	end
	function Signal:FirePour(ctx, ...)
		declencher(self, ctx, ...)
	end
	function Signal:aDesEcouteurs()
		return #self._conns > 0 or #self._attente > 0
	end
	function Signal:ToutDeconnecter()
		for _, c in table.clone(self._conns) do
			c._ok = false
		end
		table.clear(self._conns)
	end
	B.Signal = Signal
	return Signal
end
