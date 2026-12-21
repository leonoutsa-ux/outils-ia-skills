-- Liste officielle des classes Roblox (API-Dump) : héritage, propriétés, méthodes, événements.
local fs = require("@lune/fs")
local serde = require("@lune/serde")
local roblox = require("@lune/roblox")

return function(B)
	local brut = serde.decode("json", fs.readFile(B.dossier .. "/donnees/api.json"))
	local classes = brut.classes
	local A = { classes = classes, enumsBruts = brut.enums }
	B.api = A

	local chaines = {}
	function A.existe(nom)
		return classes[nom] ~= nil
	end
	-- liste des classes de `nom` jusqu'à Instance
	function A.chaine(nom)
		local c = chaines[nom]
		if c then
			return c
		end
		c = {}
		local n = nom
		while n and classes[n] do
			table.insert(c, n)
			local s = classes[n].s
			if s == "<<<ROOT>>>" or s == n then
				break
			end
			n = s
		end
		chaines[nom] = c
		return c
	end
	local estUnCache = {}
	function A.estUn(nom, base)
		local k = nom .. "|" .. base
		local r = estUnCache[k]
		if r == nil then
			r = false
			for _, n in A.chaine(nom) do
				if n == base then
					r = true
					break
				end
			end
			estUnCache[k] = r
		end
		return r
	end
	-- cherche un membre : renvoie genre ("p","f","e","c"), info, classe qui le définit
	local membres = {}
	function A.membre(nom, cle)
		local parClasse = membres[nom]
		if not parClasse then
			parClasse = {}
			membres[nom] = parClasse
		end
		local r = parClasse[cle]
		if r == nil then
			r = false
			for _, n in A.chaine(nom) do
				local c = classes[n]
				if c.p[cle] then
					r = { "p", c.p[cle], n }
					break
				end
				if table.find(c.f, cle) then
					r = { "f", nil, n }
					break
				end
				if table.find(c.e, cle) then
					r = { "e", nil, n }
					break
				end
				if table.find(c.c, cle) then
					r = { "c", nil, n }
					break
				end
			end
			parClasse[cle] = r
		end
		return r or nil
	end
	function A.creable(nom)
		local c = classes[nom]
		if not c then
			return false
		end
		for _, t in c.t do
			if t == "NotCreatable" or t == "Service" then
				return false
			end
		end
		return true
	end
	function A.estService(nom)
		local c = classes[nom]
		if not c then
			return false
		end
		return table.find(c.t, "Service") ~= nil
	end
	-- toutes les propriétés (nom -> info) d'une classe, héritage compris
	local toutesProps = {}
	function A.proprietes(nom)
		local t = toutesProps[nom]
		if t then
			return t
		end
		t = {}
		local ch = A.chaine(nom)
		for i = #ch, 1, -1 do
			for k, v in classes[ch[i]].p do
				t[k] = v
			end
		end
		toutesProps[nom] = t
		return t
	end
	-- valeurs par défaut : lues sur une vraie Instance Lune
	local defauts = {}
	local primitif = { bool = false, int = 0, int64 = 0, float = 0, double = 0, string = "" }
	function A.defauts(nom)
		local d = defauts[nom]
		if d then
			return d
		end
		d = {}
		local ok, inst = pcall(roblox.Instance.new, nom)
		for k, info in A.proprietes(nom) do
			local v = nil
			if ok then
				local ok2, val = pcall(function()
					return inst[k]
				end)
				if ok2 and typeof(val) ~= "Instance" then
					v = val
				end
			end
			if v == nil and info[2] == "Primitive" then
				v = primitif[info[1]]
			end
			if v == nil and info[2] == "DataType" then
				local zero = {
					Vector3 = function() return roblox.Vector3.zero end,
					Vector2 = function() return roblox.Vector2.zero end,
					CFrame = function() return roblox.CFrame.identity end,
					Color3 = function() return roblox.Color3.new() end,
					UDim2 = function() return roblox.UDim2.new() end,
					UDim = function() return roblox.UDim.new() end,
					NumberRange = function() return roblox.NumberRange.new(0) end,
					NumberSequence = function() return roblox.NumberSequence.new(0) end,
					ColorSequence = function() return roblox.ColorSequence.new(roblox.Color3.new()) end,
					Rect = function() return roblox.Rect.new(0, 0, 0, 0) end,
					BrickColor = function() return roblox.BrickColor.new("Medium stone grey") end,
				}
				local f = zero[info[1]]
				if f then
					v = f()
				end
			end
			if v == nil and info[2] == "Enum" then
				local okE, e = pcall(function()
					return (roblox.Enum :: any)[info[1]]
				end)
				if not okE then
					e = nil
				end
				if e then
					local ok3, items = pcall(function()
						return e:GetEnumItems()
					end)
					if ok3 and items[1] then
						v = items[1]
					end
				end
			end
			d[k] = v
		end
		d.Name = nil
		d.Parent = nil
		d.ClassName = nil
		defauts[nom] = d
		return d
	end
	return A
end
