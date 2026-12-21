-- Types de données Roblox absents de Lune : TweenInfo, RaycastParams, OverlapParams, Random, DateTime...
local roblox = require("@lune/roblox")
return function(B)
	local TYPES = B.TYPES
	local T = {}
	B.typesExtra = T
	local Enum = B.Enum

	local function objet(nomType, champs, ecrivable)
		local o = champs
		TYPES[o] = nomType
		return setmetatable(o, {
			__tostring = function()
				return nomType
			end,
			__index = function(_, k)
				error(string.format("%s is not a valid member of %s", tostring(k), nomType), 2)
			end,
			__newindex = function(t, k, v)
				if not ecrivable then
					error(string.format("%s cannot be assigned to", tostring(k)), 2)
				end
				rawset(t, k, v)
			end,
		})
	end
	B.objet = objet

	-- TweenInfo
	T.TweenInfo = {
		new = function(temps, style, direction, repetitions, inverse, delai)
			return objet("TweenInfo", {
				Time = temps or 1,
				EasingStyle = style or Enum.EasingStyle.Quad,
				EasingDirection = direction or Enum.EasingDirection.Out,
				RepeatCount = repetitions or 0,
				Reverses = inverse or false,
				DelayTime = delai or 0,
			})
		end,
	}
	-- RaycastParams / OverlapParams (modifiables)
	local function params(nom)
		return {
			new = function(init)
				local o = objet(nom, {
					FilterDescendantsInstances = {},
					FilterType = Enum.RaycastFilterType.Exclude,
					IgnoreWater = false,
					CollisionGroup = "Default",
					RespectCanCollide = false,
					BruteForceAllSlow = false,
					MaxParts = 0,
				}, true)
				if init then
					for k, v in init do
						o[k] = v
					end
				end
				local mt = getmetatable(o)
				mt.__index = function(t, k)
					if k == "AddToFilter" then
						return function(self, x)
							if typeof(x) == "table" then
								for _, i in x do
									table.insert(self.FilterDescendantsInstances, i)
								end
							else
								table.insert(self.FilterDescendantsInstances, x)
							end
						end
					end
					error(string.format("%s is not a valid member of %s", tostring(k), nom), 2)
				end
				return o
			end,
		}
	end
	T.RaycastParams = params("RaycastParams")
	T.OverlapParams = params("OverlapParams")

	-- Random (générateur indépendant, reproductible)
	local MOD = 2147483647
	local function nouveauRandom(graine)
		local etat = math.floor(math.abs(tonumber(graine) or (os.clock() * 1e6))) % MOD
		if etat == 0 then
			etat = 12345
		end
		local function suivant()
			etat = (etat * 48271) % MOD
			return etat / MOD
		end
		local r = {}
		function r.NextNumber(_, a, b)
			a, b = a or 0, b or 1
			return a + (b - a) * suivant()
		end
		function r.NextInteger(_, a, b)
			if b < a then
				a, b = b, a
			end
			return math.floor(a + (b - a + 1) * suivant())
		end
		function r.NextUnitVector()
			local z = 2 * suivant() - 1
			local t = 2 * math.pi * suivant()
			local rr = math.sqrt(1 - z * z)
			return roblox.Vector3.new(rr * math.cos(t), rr * math.sin(t), z)
		end
		function r.Shuffle(_, t)
			for i = #t, 2, -1 do
				local j = math.floor(suivant() * i) + 1
				t[i], t[j] = t[j], t[i]
			end
		end
		function r.Clone()
			return nouveauRandom(etat)
		end
		return objet("Random", r)
	end
	T.Random = { new = nouveauRandom }

	-- DateTime (minimal)
	local function dt(ms)
		local o = {
			UnixTimestampMillis = ms,
			UnixTimestamp = ms // 1000,
		}
		function o.ToIsoDate()
			return os.date("!%Y-%m-%dT%H:%M:%SZ", ms // 1000)
		end
		function o.ToUniversalTime()
			local t = os.date("!*t", ms // 1000) :: any
			return { Year = t.year, Month = t.month, Day = t.day, Hour = t.hour, Minute = t.min, Second = t.sec, Millisecond = ms % 1000 }
		end
		o.ToLocalTime = o.ToUniversalTime
		function o.FormatUniversalTime(_, f)
			return os.date("!%Y-%m-%d %H:%M:%S", ms // 1000)
		end
		o.FormatLocalTime = o.FormatUniversalTime
		return objet("DateTime", o)
	end
	T.DateTime = {
		now = function()
			return dt(math.floor((B.debutReel + B.horloge.maintenant) * 1000))
		end,
		fromUnixTimestamp = function(s)
			return dt(math.floor(s * 1000))
		end,
		fromUnixTimestampMillis = function(ms)
			return dt(math.floor(ms))
		end,
	}

	function T.resultatRayon(inst, pos, normale, distance)
		return objet("RaycastResult", {
			Instance = inst,
			Position = pos,
			Normal = normale,
			Distance = distance,
			Material = B.lire(inst, "Material") or Enum.Material.Plastic,
		})
	end
	function T.etape(pos)
		return objet("PathWaypoint", { Position = pos, Action = Enum.PathWaypointAction.Walk, Label = "" })
	end
	T.PathWaypoint = { new = T.etape }

	-- l'objet Instance pour les scripts
	T.Instance = {
		new = function(classe, parent)
			if type(classe) ~= "string" then
				error("Unable to create an Instance of type " .. tostring(classe), 2)
			end
			if not B.api.creable(classe) then
				if B.api.existe(classe) then
					error("Unable to create an Instance of type \"" .. classe .. "\"", 2)
				end
				error("Unable to create an Instance of type \"" .. classe .. "\"", 2)
			end
			local i = B.creer(classe)
			if parent ~= nil then
				i.Parent = parent
			end
			return i
		end,
		fromExisting = function(i)
			local n = B.creer(B.DATA[i].classe)
			for k, v in B.DATA[i].props do
				B.DATA[n].props[k] = v
			end
			return n
		end,
	}
	return T
end
