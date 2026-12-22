-- Enum complet : ceux de Lune, complétés par la liste officielle (éléments absents de Lune).
local roblox = require("@lune/roblox")
return function(B)
	local TYPES = B.TYPES
	local liste = B.api.enumsBruts
	local LEnum = roblox.Enum
	local cache = {}
	-- anciens noms encore acceptés par Roblox
	local alias = {
		KeyCode = { Unknown = "None" },
		RaycastFilterType = { Whitelist = "Include", Blacklist = "Exclude" },
	}
	local function luneEnum(nom)
		local ok, e = pcall(function()
			return (LEnum :: any)[nom]
		end)
		return ok and e or nil
	end
	local function luneItem(e, k)
		local ok, it = pcall(function()
			return e[k]
		end)
		return ok and it or nil
	end
	local function enumDe(nom)
		local c = cache[nom]
		if c ~= nil then
			return c
		end
		local le = luneEnum(nom)
		local noms = liste[nom]
		if not noms then
			cache[nom] = le or false
			return le
		end
		-- y a-t-il des éléments manquants dans Lune ?
		local manque = le == nil or alias[nom] ~= nil
		if le then
			for k in noms do
				if not luneItem(le, k) then
					manque = true
					break
				end
			end
		end
		if not manque then
			cache[nom] = le
			return le
		end
		local w = {}
		local faux = {}
		local mt = {}
		local function item(k)
			if alias[nom] and alias[nom][k] then
				k = alias[nom][k]
			end
			local it = le and luneItem(le, k)
			if it then
				return it
			end
			if noms[k] == nil then
				return nil
			end
			local f = faux[k]
			if not f then
				f = setmetatable({ Name = k, Value = noms[k], EnumType = w }, {
					__tostring = function()
						return "Enum." .. nom .. "." .. k
					end,
					__newindex = function()
						error("EnumItem is read-only", 2)
					end,
				})
				function f.IsA(_, n)
					return n == nom
				end
				TYPES[f] = "EnumItem"
				faux[k] = f
			end
			return f
		end
		mt.__index = function(_, k)
			if k == "GetEnumItems" then
				return function()
					local t = {}
					for n in noms do
						t[#t + 1] = item(n)
					end
					return t
				end
			elseif k == "FromName" then
				return function(_, n)
					return item(n)
				end
			elseif k == "FromValue" then
				return function(_, v)
					for n, val in noms do
						if val == v then
							return item(n)
						end
					end
					return nil
				end
			end
			local it = item(k)
			if it == nil then
				error(string.format("%s is not a valid member of \"Enum.%s\"", tostring(k), nom), 2)
			end
			return it
		end
		mt.__tostring = function()
			return nom
		end
		setmetatable(w, mt)
		TYPES[w] = "Enum"
		cache[nom] = w
		return w
	end
	local E = setmetatable({}, {
		__index = function(_, nom)
			if nom == "GetEnums" then
				return function()
					local t = {}
					for n in liste do
						t[#t + 1] = enumDe(n)
					end
					return t
				end
			end
			local e = enumDe(nom)
			if not e then
				error(string.format("%s is not a valid member of \"Enums\"", tostring(nom)), 2)
			end
			return e
		end,
		__tostring = function()
			return "Enums"
		end,
	})
	TYPES[E] = "Enums"
	B.Enum = E
	B.enumDe = enumDe
	return E
end
