-- Charge une place .rbxl/.rbxlx, un modèle .rbxm, ou un projet Rojo, dans l'arbre du bac à sable.
local roblox = require("@lune/roblox")
local fs = require("@lune/fs")
local process = require("@lune/process")
return function(B)
	local A, R = B.api, B.rapport
	local DATA, TYPES = B.DATA, B.TYPES
	local C = {}
	B.chargeur = C

	-- convertit une Instance Lune en Instance du bac à sable (récursif)
	local function convertir(li, correspondance, refs)
		local classe = li.ClassName
		if not A.existe(classe) then
			R.avertir("Classe inconnue dans le fichier : " .. classe, li:GetFullName())
		end
		local i = B.creer(classe)
		local d = DATA[i]
		d.props.Name = li.Name
		correspondance[li] = i
		for nom, info in A.proprietes(classe) do
			if nom ~= "Parent" and nom ~= "Name" and nom ~= "ClassName" then
				local ok, v = pcall(function()
					return li[nom]
				end)
				if ok and v ~= nil then
					if typeof(v) == "Instance" then
						table.insert(refs, { i, nom, v })
					else
						local def = A.defauts(classe)[nom]
						if v ~= def then
							d.props[nom] = v
						end
					end
				end
			end
		end
		if classe == "Script" or classe == "LocalScript" or classe == "ModuleScript" then
			local ok, src = pcall(function()
				return li.Source
			end)
			d.props.Source = ok and src or ""
		end
		local okA, attrs = pcall(function()
			return li:GetAttributes()
		end)
		if okA then
			for k, v in attrs do
				d.attrs[k] = v
			end
		end
		local okT, tags = pcall(function()
			return li:GetTags()
		end)
		if okT then
			for _, t in tags do
				B.ajouterTag(i, t)
			end
		end
		for _, e in li:GetChildren() do
			local c = convertir(e, correspondance, refs)
			table.insert(d.enfants, c)
			DATA[c].parent = i
		end
		return i
	end
	local function resoudreRefs(correspondance, refs)
		for _, r in refs do
			local cible = correspondance[r[3]]
			if cible then
				DATA[r[1]].props[r[2]] = cible
			end
		end
	end

	function C.chargerPlace(chemin)
		local contenu = fs.readFile(chemin)
		local dm = roblox.deserializePlace(contenu)
		local correspondance, refs = {}, {}
		local resultat = {}
		for _, service in dm:GetChildren() do
			local nom = service.ClassName
			local cible = B.services[nom]
			if cible and nom == service.ClassName then
				-- copier les propriétés du service puis ses enfants
				local tmp = convertir(service, correspondance, refs)
				local dt = DATA[tmp]
				for k, v in dt.props do
					if k ~= "Name" then
						DATA[cible].props[k] = v
					end
				end
				for k, v in dt.attrs do
					DATA[cible].attrs[k] = v
				end
				correspondance[service] = cible
				for _, e in table.clone(dt.enfants) do
					DATA[e].parent = nil
					table.insert(resultat, { e, cible })
				end
			elseif A.estService(nom) then
				local s = B.service(nom)
				local tmp = convertir(service, correspondance, refs)
				correspondance[service] = s
				for _, e in table.clone(DATA[tmp].enfants) do
					DATA[e].parent = nil
					table.insert(resultat, { e, s })
				end
			end
		end
		resoudreRefs(correspondance, refs)
		-- tout de suite remettre les références vers les services
		for _, r in refs do
			if correspondance[r[3]] then
				DATA[r[1]].props[r[2]] = correspondance[r[3]]
			end
		end
		for _, x in resultat do
			B.definirParent(x[1], x[2])
		end
		return #resultat
	end

	function C.chargerModele(chemin, parent)
		local liste = roblox.deserializeModel(fs.readFile(chemin))
		local correspondance, refs = {}, {}
		local res = {}
		for _, li in liste do
			local i = convertir(li, correspondance, refs)
			table.insert(res, i)
		end
		resoudreRefs(correspondance, refs)
		for _, i in res do
			B.definirParent(i, parent)
		end
		return res
	end

	-- projet Rojo : on le construit en .rbxl temporaire avec rojo
	function C.chargerRojo(chemin)
		local sortie = B.dossierTravail .. "/projet-rojo.rbxl"
		local r = process.exec(B.rojo, { "build", chemin, "-o", sortie })
		if not r.ok then
			error("Rojo n'a pas pu construire le projet :\n" .. r.stderr .. r.stdout, 0)
		end
		return C.chargerPlace(sortie)
	end

	function C.charger(chemin)
		if chemin:match("%.project%.json$") or fs.isDir(chemin) then
			return C.chargerRojo(chemin)
		elseif chemin:match("%.rbxm$") or chemin:match("%.rbxmx$") then
			return #C.chargerModele(chemin, B.workspace)
		end
		return C.chargerPlace(chemin)
	end
	return C
end
