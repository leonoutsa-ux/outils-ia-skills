-- Tout ce qui se passe de notable : erreurs, avertissements, API non simulées, vérifications.
return function(B)
	local R = {
		erreurs = {}, -- clé -> { message, ou, trace, nb, contexte, t }
		ordreErreurs = {},
		avert = {},
		ordreAvert = {},
		tableNonSimule = {},
		ordreNonSimule = {},
		journal = {},
		verifs = {},
		prints = 0,
		achats = {},
	}
	B.rapport = R

	local function nettoyer(msg)
		msg = tostring(msg)
		-- erreurs Lune : garder la première ligne utile
		msg = msg:gsub("^<LuaError%(%s*", ""):gsub("%)>$", "")
		msg = msg:gsub('%[string "([^"]*)"%]', "%1")
		msg = msg:gsub("lune_roblox::[%w_:]*::(%w+)", "%1")
		msg = msg:gsub("^runtime error: ", "")
		local premiere = msg:match("^[^\n]+") or msg
		premiere = premiere:gsub("%s*%[Stack Begin%].*", "")
		return premiere
	end
	R.nettoyer = nettoyer

	local function horodatage()
		return string.format("%.2f s", B.horloge and B.horloge.maintenant or 0)
	end

	function R.erreur(contexte, message, trace)
		local m = nettoyer(message)
		local cle = m
		local e = R.erreurs[cle]
		if e then
			e.nb += 1
			if R.phase and not table.find(e.phases, R.phase) and #e.phases < 40 then
				table.insert(e.phases, R.phase)
			end
			return
		end
		local lignes = {}
		for l in tostring(trace or ""):gmatch("[^\n]+") do
			l = l:gsub('%[string "([^"]*)"%]', "%1")
			if not l:find("bac%-a%-sable%-roblox/moteur") and not l:find("^%[C%]") and l ~= "stack traceback:" and #lignes < 8 then
				table.insert(lignes, l)
			end
		end
		e = { message = m, contexte = contexte or "?", trace = table.concat(lignes, " ← "), nb = 1, t = horodatage(), phase = R.phase, phases = { R.phase } }
		R.erreurs[cle] = e
		table.insert(R.ordreErreurs, e)
		if B.reglages.bavard then
			print(string.format("  [ERREUR %s] (%s) %s", e.t, e.contexte, m))
		end
	end

	function R.avertir(message, source)
		local m = nettoyer(message)
		local a = R.avert[m]
		if a then
			a.nb += 1
			if R.phase and not table.find(a.phases, R.phase) and #a.phases < 40 then
				table.insert(a.phases, R.phase)
			end
			return
		end
		a = { message = m, source = source or "", nb = 1, t = horodatage(), phase = R.phase, phases = { R.phase } }
		R.avert[m] = a
		table.insert(R.ordreAvert, a)
		if B.reglages.bavard then
			print(string.format("  [AVERT %s] %s %s", a.t, m, a.source))
		end
	end

	function R.nonSimule(genre, classe, membre, source)
		local cle = genre .. " " .. classe .. "." .. membre
		local n = R.tableNonSimule[cle]
		if n then
			n.nb += 1
			return
		end
		n = { cle = cle, nb = 1, source = source or "" }
		R.tableNonSimule[cle] = n
		table.insert(R.ordreNonSimule, n)
	end

	function R.journaliser(texte)
		table.insert(R.journal, string.format("[%s] %s", horodatage(), texte))
		if B.reglages.bavard then
			print("  " .. R.journal[#R.journal])
		end
	end

	function R.verifier(ok, texte)
		table.insert(R.verifs, { ok = ok and true or false, texte = texte, t = horodatage() })
		return ok
	end
	return R
end
