-- Sort tous les scripts d'un fichier Roblox (.rbxl .rbxlx .rbxm .rbxmx) dans un dossier. Lancé par « oia luau ».
local fs = require("@lune/fs")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")

local source, dossier = process.args[1], process.args[2]
local contenu = fs.readFile(source)
local racines
if source:match("%.rbxl[x]?$") then
	racines = roblox.deserializePlace(contenu):GetChildren()
else
	racines = roblox.deserializeModel(contenu)
end

local SUFFIXE = { Script = ".server.luau", LocalScript = ".client.luau", ModuleScript = ".luau" }
local liste, compte, classes = {}, 0, {}
local function propre(nom: string): string
	return (nom:gsub("[^%w_%-%.]", "_"))
end
local function visiter(inst, chemin: string, affiche: string)
	compte += 1
	classes[inst.ClassName] = (classes[inst.ClassName] or 0) + 1
	local suffixe = SUFFIXE[inst.ClassName]
	if suffixe then
		local fichier = chemin .. "/" .. propre(inst.Name) .. suffixe
		local n = 1
		while fs.isFile(fichier) do
			n += 1
			fichier = chemin .. "/" .. propre(inst.Name) .. "_" .. n .. suffixe
		end
		fs.writeDir(chemin)
		fs.writeFile(fichier, inst.Source)
		table.insert(liste, { fichier = fichier, ou = affiche .. "." .. inst.Name, genre = inst.ClassName })
	end
	for _, enfant in inst:GetChildren() do
		visiter(enfant, chemin .. "/" .. propre(inst.Name), affiche .. "." .. inst.Name)
	end
end
for _, racine in racines do
	visiter(racine, dossier, "game")
end
fs.writeFile(dossier .. "/_liste.json", serde.encode("json", { scripts = liste, objets = compte, classes = classes }))
