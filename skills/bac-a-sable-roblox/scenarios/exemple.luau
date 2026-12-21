-- Exemple de scénario : adapter les noms à son jeu.
-- bash bas jeu.rbxl --scenario scenarios/exemple.luau
S.phase("Arrivée")
S.attendre(2)
local j = S.connecter("Testeur")
S.attendre(3)
S.verifier(j:personnage() ~= nil, "Le joueur a un personnage")
S.journal("Textes à l'écran : " .. table.concat(j:textes(), " | "))

S.phase("Interface")
for _, b in j:boutons() do
	j:cliquer(b)
end

S.phase("PNJ")
for _, p in S.tous("ProximityPrompt", workspace) do
	j:parler(p)
end

S.phase("Combat")
local ennemi = S.pnj("Bandit", j:position() + Vector3.new(0, 0, -6), workspace, 100)
j:viser(ennemi)
for _ = 1, 5 do
	j:touche("clic")
	S.attendre(0.4)
end
S.journal("Vie du bandit : " .. tostring(ennemi:FindFirstChildOfClass("Humanoid").Health))

S.phase("Départ et retour")
j:quitter()
S.attendre(2)
local j2 = S.connecter("Testeur")
S.attendre(3)
S.verifier(j2:personnage() ~= nil, "Le joueur revient")
