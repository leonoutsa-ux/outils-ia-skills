-- Compte ce qui coûte sur téléphone dans un fichier Roblox (.rbxl .rbxlx .rbxm .rbxmx). Lancé par « oia performance ».
local fs = require("@lune/fs")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")

local source, sortie = process.args[1], process.args[2]
local contenu = fs.readFile(source)
local racines
if source:match("%.rbxl[x]?$") then
	racines = roblox.deserializePlace(contenu):GetChildren()
else
	racines = roblox.deserializeModel(contenu)
end

local stats = { classes = {}, emetteurs = {}, lumieres_ombre = 0, lumieres = 0, pieces = 0, pieces_libres = 0,
	ombres = 0, precises = 0, collision_decor = 0, textures = 0, guis_surface = 0, sons_boucle = 0, objets = 0,
	pieces_par_modele = {}, tres_grosses = 0 }

local function prop(inst, nom)
	local ok, v = pcall(function() return inst[nom] end)
	if ok then return v end
	return nil
end

local function chemin(inst)
	local t = {}
	local x = inst
	while x and #t < 6 do
		table.insert(t, 1, x.Name)
		x = x.Parent
	end
	return table.concat(t, ".")
end

local function visiter(inst, modele)
	stats.objets += 1
	local c = inst.ClassName
	stats.classes[c] = (stats.classes[c] or 0) + 1
	if inst:IsA("BasePart") then
		stats.pieces += 1
		if prop(inst, "Anchored") == false then stats.pieces_libres += 1 end
		if prop(inst, "CastShadow") == true then stats.ombres += 1 end
		local fid = prop(inst, "CollisionFidelity")
		if fid and tostring(fid):find("PreciseConvexDecomposition") then stats.precises += 1 end
		local taille = prop(inst, "Size")
		if taille and taille.X * taille.Y * taille.Z > 2e6 then stats.tres_grosses += 1 end
		if modele then stats.pieces_par_modele[modele] = (stats.pieces_par_modele[modele] or 0) + 1 end
	elseif inst:IsA("ParticleEmitter") then
		local rate = prop(inst, "Rate") or 0
		local vie = prop(inst, "Lifetime")
		local vmax = (vie and vie.Max) or 1
		table.insert(stats.emetteurs, { ou = chemin(inst), rate = rate, vie = vmax, actif = prop(inst, "Enabled") ~= false })
	elseif inst:IsA("Light") then
		stats.lumieres += 1
		if prop(inst, "Shadows") == true then stats.lumieres_ombre += 1 end
	elseif inst:IsA("Decal") or inst:IsA("Texture") or c == "SurfaceAppearance" then
		stats.textures += 1
	elseif c == "SurfaceGui" or c == "BillboardGui" then
		stats.guis_surface += 1
	elseif c == "Sound" then
		if prop(inst, "Looped") == true and prop(inst, "Playing") == true then stats.sons_boucle += 1 end
	end
	local suivant = modele
	if c == "Model" and modele == nil then suivant = chemin(inst) end
	for _, enfant in inst:GetChildren() do
		visiter(enfant, suivant)
	end
end
for _, r in racines do
	visiter(r, nil)
end
fs.writeFile(sortie, serde.encode("json", stats))
