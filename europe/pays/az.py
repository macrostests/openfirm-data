"""Azerbaïdjan : le registre du commerce (fisc, e-taxes.gov.az) ne répond pas à GitHub. Base réunie à partir de listes officielles publiques :
registre des établissements et des exploitants alimentaires (AQTA, afsa.gov.az, tableau public paginé), exportateurs (azexport.az, fichiers ouverts), jeunes pousses certifiées (KOBİA),
registre des constructions (tdr.e-tikinti.gov.az, seulement les noms qui portent une forme de société). PARTIEL. VÖEN gardé pour les sociétés seulement (dernier chiffre 1) ;
personnes physiques : individuelle, sans VÖEN ni adresse. Représentants et téléphones jamais gardés. opendata.az : les fichiers sont sur admin.opendata.az, qui répond 403 : ne pas y retourner."""
import re, json, time, html as H, urllib.parse

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()


SOC = re.compile(r"\b(MMC|ASC|QSC|MTK|LLC|OJSC|CJSC)\b|məhdud|səhmdar|kooperativ|cəmiyyət|publik h|filial|nümayəndəlik|birliyi|fondu|idarəsi|məktəb|bağça|nazirliyi|\bbank", re.I)
STRICT = re.compile(r"\b(MMC|ASC|QSC|MTK)\b|məhdud m|səhmdar c|kooperativ", re.I)
PERS = re.compile(r"\b(oğlu|oglu|qızı|qizi)\b", re.I)
bas = lambda t: str(t or "").replace("İ", "i").replace("I", "ı").lower()
net = lambda t: re.sub(r"\s+", " ", H.unescape(str(t or ""))).strip(" ,;") or None


def personne(n, v):   # VÖEN finissant par 1 : personne morale ; par 2 : personne physique
    return bool(PERS.search(bas(n)) and not SOC.search(n)) or not (len(v) == 10 and v.endswith("1") or SOC.search(n))


def cle(n):   # nom sans forme ni ponctuation, pour rapprocher les listes
    n = re.sub(r"məhdud\s+məsuliyyətli\s+cəmiyyəti?|(açıq|qapalı)\s+səhmdar\s+cəmiyyəti?|\b(mmc|asc|qsc|llc)\b", " ", bas(n)); return re.sub(r"[\W_]", "", n)


def forme_de(n):
    b = bas(n)
    for m, f in ((r"məhdud\s+məs|\bmmc\b|\bllc\b", "Məhdud Məsuliyyətli Cəmiyyət"), (r"açıq\s+səhmdar|\basc\b|\bojsc\b", "Açıq Səhmdar Cəmiyyəti"), (r"qapalı\s+səhmdar|\bqsc\b|\bcjsc\b", "Qapalı Səhmdar Cəmiyyəti"), (r"səhmdar", "Səhmdar Cəmiyyəti"), (r"kooperativ|\bmtk\b", "Kooperativ"), (r"publik h", "Publik Hüquqi Şəxs"), (r"filial", "Filial"), (r"nümayəndəlik|nümayəndəliyi", "Nümayəndəlik")):
        if re.search(m, b):
            return f
    return None


def ville(a):
    m = re.match(r"\s*(?:AZ\s*\d{4}\s*,?\s*)?([^\W\d_]+(?:[ -][^\W\d_]+)?)\s+(?:şəhər|şəh|ş\.|rayon|ray|r\.)", str(a or ""), re.I); return m.group(1) if m else None


def lire(R, P, u, essais=6, **k):
    for n in range(essais):
        try:
            c, e, b = P.lire(u, timeout=180, **k)
            if c == 200:
                return b
            m = f"HTTP {c}"
        except R.Refus:
            raise
        except Exception as x:
            m = f"{type(x).__name__} {str(x)[:80]}"
        print(f"[az] {m}, nouvel essai", flush=True); time.sleep(20 * (n + 1))
    raise RuntimeError("az : le site ne répond plus")


def aqta(R):
    """Tableaux publics paginés, une page de cent lignes toutes les trois secondes au plus, avec reprise (avancement privé dans R2). Le serveur a répondu 504 après 20 000 lignes
    lues sans pause le 31.12 : on attend, puis on s'arrête. Le VÖEN d'une personne n'est jamais enregistré : une empreinte à clé secrète sert seulement à réunir ses établissements.
    Rend (établissements, lecture finie, avancement)."""
    import hmac, hashlib, os
    k = (os.environ.get("R2_SECRET_ACCESS_KEY") or next((v for n, v in sorted(os.environ.items()) if n.startswith("R2_") and "SECRET" in n), "")).encode()
    if not k:
        raise RuntimeError("az : clé absente")
    P = R.Poli(3.0); L = R.Lente("az", [["product-subjects", 1], ["product-objects-with-activity", 1], ["product-objects", 1]], 0); V = L.e["vus"]; suite = 0; fini = True
    sans = lambda u: None if re.fullmatch(r"\d{8,}", u or "") else u   # certains numéros d'enregistrement sont des VÖEN : jamais gardés pour une personne
    for r in V.values():
        if r["p"]:
            r["u"] = sans(r["u"])
    try:
        while L.tour():
            ch, page = L.e["file"][0]; j = None
            for attente in (60, 180, 0):
                try:
                    c, e, o = P.lire(f"https://afsa.gov.az/{ch}?page={page}&pageSize=100", entetes={"Accept": "application/json"}, timeout=180); L.e["req"] += 1
                    if c == 200 and o[:1] == b"{":
                        j = json.loads(o); break
                    m = f"HTTP {c}"
                except R.Refus as x:
                    L.stop(str(x))
                except Exception as x:
                    m = type(x).__name__
                print(f"[az] {ch} page {page} : {m}", flush=True); time.sleep(attente)
            if j is None:   # page remise à la fin ; trois pages de suite sans réponse : on s'arrête
                L.e["file"].append(L.e["file"].pop(0)); suite += 1
                if suite >= 3 or len(L.e["file"]) <= suite:
                    L.stop("le site ne répond plus")
                continue
            suite = 0; L.e["file"].pop(0)
            if page == 1:
                L.e.setdefault("annonce", {})[ch] = j.get("DataCount") or 0; L.e["file"] += [[ch, p] for p in range(2, (j.get("PageCount") or 0) + 1)]
            for x in j.get("Data") or []:
                n = net(x.get("SubjectName")); v = re.sub(r"\D", "", str(x.get("IdentityNumber") or "")); I = ((x.get("Info") or {}).get("ActivityInfo")) or []
                if not n:
                    continue
                p = personne(n, v); r = {"n": n, "p": p, "v": "" if p else v, "g": hmac.new(k, (v or bas(n)).encode(), hashlib.sha256).hexdigest()[:24] if p else (v or "?" + bas(n)), "u": sans(net(x.get("UnicalNumber"))) if p else net(x.get("UnicalNumber")), "d": str(x.get("RegistrationDate") or "")[:10], "vi": ville(x.get("CurrentAddress")),
                                         "act": sorted({" / ".join(dict.fromkeys(q for q in (net(i.get("ActivityDirection")), net(i.get("ActivityType")), net(i.get("ActivityArea"))) if q)) for i in I} - {""})}
                if not p:
                    r.update(a=net(x.get("CurrentAddress")), r=net(x.get("RegionalSectionName")), e=net(x.get("OrganizationName")))
                V[x["Id"]] = r
            if page % 50 == 0:
                print(f"[az] {ch} : page {page}, {len(V)} établissements, reste {len(L.e['file'])} pages, {time.time() - L.t0:.0f} s", flush=True)
        L.garder()
    except RuntimeError as x:
        print(f"[az] {x}", flush=True); fini = False
    an = max((L.e.get("annonce") or {}).values(), default=0); print(f"[az] AQTA : {len(V)} lus, annoncés {L.e.get('annonce')}, fini {fini}", flush=True)
    if fini and len(V) < .97 * an:
        raise RuntimeError("az : lecture incomplète")
    return list(V.values()), fini, L


def constructions(R, P):   # maîtres d'ouvrage qui portent une forme de société
    T = "https://tdr.e-tikinti.gov.az/api/search?"; N = {}
    for k in ("permission", "exploitation", "reporting"):
        for q in ("MMC", "Məhdud Məsuliyyətli", "Səhmdar Cəmiyyəti", "ASC", "QSC", "Kooperativ", "MTK"):
            vus, p, total = set(), 0, None
            while p < 700:
                j = json.loads(lire(R, P, T + urllib.parse.urlencode({"category": k, "current": p, "pageSize": 25, "searchText": q}))); D = j.get("data") or []; total = int(j.get("count") or 0)
                neuf = [x for x in D if x["id"] not in vus]; vus |= {x["id"] for x in D}; p += 1
                for x in D:
                    n = net(x.get("customer"))
                    if n and STRICT.search(n) and not PERS.search(bas(n)) and len(n) < 160:
                        N.setdefault(cle(n), n)
                if not D or len(vus) >= total or (not neuf and p > 2):
                    break
            print(f"[az] constructions {k} « {q} » : {len(vus)}/{total}, {len(N)} noms", flush=True)
    N.pop("", None); return N


def recolte(R):
    import hashlib
    P = R.Poli(); avant = R.r2_json("az/stats.json") or {}; E, fini, avance = aqta(R)
    if not fini and (avant.get("aqta_complet") or not E):
        raise RuntimeError("az : lecture en cours, base non touchée")
    src = "AQTA (Agence de sécurité alimentaire), registre public des exploitants et établissements alimentaires"; L = {}
    for x in E:
        L.setdefault(x["g"], {}).setdefault(x["u"] or json.dumps([x["d"], x["vi"], x["act"]]), x)
    O = []; cles = {}; numeros = set(); noms_p = set()
    for v, G in L.items():
        G = sorted(G.values(), key=lambda x: (x["d"] or "9", x["u"] or "")); x = G[-1]; n, v, p = x["n"], x["v"], x["p"]
        num = v if not p and len(v) == 10 and v.endswith("1") else "AQTA-" + (next((y["u"] for y in G if y["u"]), None) or G[0]["g"][:16] if p else hashlib.sha1(cle(n).encode()).hexdigest()[:16]); A = list(dict.fromkeys(a for y in G for a in y["act"]))
        if num in numeros:
            num += "-" + hashlib.sha1(cle(n).encode()).hexdigest()[:6]
        numeros.add(num); o = {"numero": num, "nom": n, "forme_brute": "Fərdi sahibkar" if p else forme_de(n), "individuelle": p, "ville": x["vi"], "activite_brute": A[0][:200] if A else None, "source": src}
        if p:
            noms_p.add(cle(n))
        else:
            cles[cle(n)] = o; T = list(dict.fromkeys(y["a"] for y in G if y["a"])); W = list(dict.fromkeys(y["e"] for y in G if y["e"] and cle(y["e"]) != cle(n)))
            o.update(x_adresse=T[0] if T else None, x_etablissements=str(len(G)), x_adresses_etablissements=" ; ".join(T[1:15]) or None, x_enseignes=" ; ".join(W[:10]) or None, x_activites=" ; ".join(A[:15]) or None, x_region=x["r"], x_registre_alimentaire=" ; ".join(y["u"] for y in G[:15] if y["u"]) or None, x_registre_alimentaire_depuis=G[0]["d"] if re.match(r"(19|20)\d\d-", G[0]["d"]) else None)
        O.append(o)
    print(f"[az] AQTA : {len(E)} établissements, {len(O)} entreprises, dont {sum(o['individuelle'] for o in O)} individuelles", flush=True)
    par = {o["numero"]: o for o in O}; k0 = len(O); Z = {}
    for k in ("companies", "products"):   # adresses données par les fiches du portail opendata.az
        for x in json.loads(lire(R, P, f"https://azexport.az/api/open-data/{k}/4sqBeZFBrubs7f4nkTyV"))["data"]:
            q = x if k == "companies" else x.get("producer") or {}; n = net(q.get("name")); v = re.sub(r"\D", "", str(q.get("voen") or ""))
            if n:
                z = Z.setdefault(v or n, {"n": n, "v": v, "c": []}); C = (x.get("categories") or []) if k == "companies" else [x.get("category") or {}]; z["c"] += [net(c.get("az")) for c in C if isinstance(c, dict) and c.get("az")]
    for z in Z.values():
        p = personne(z["n"], z["v"]); C = list(dict.fromkeys(z["c"]))
        if p:
            if cle(z["n"]) in noms_p:
                continue
            noms_p.add(cle(z["n"])); num = "AZX-" + hashlib.sha1(cle(z["n"]).encode()).hexdigest()[:12]
        else:
            num = z["v"] if len(z["v"]) == 10 and z["v"].endswith("1") else "AZX-" + hashlib.sha1(cle(z["n"]).encode()).hexdigest()[:12]
        o = par.get(num) or (None if p else cles.get(cle(z["n"])))
        if o is None:
            o = {"numero": num, "nom": z["n"], "forme_brute": "Fərdi sahibkar" if p else forme_de(z["n"]), "individuelle": p, "activite_brute": C[0] if C else None, "source": "Azexport.az, liste ouverte des producteurs et exportateurs (opendata.az)"}; par[num] = o; O.append(o)
            if not p:
                cles[cle(z["n"])] = o
        if not p:
            o["x_exportateur"] = "azexport.az"; o["x_produits"] = " ; ".join(C[:15]) or None
    print(f"[az] Azexport : {len(Z)} noms, {len(O) - k0} nouveaux", flush=True)
    def ajoute(n, pre, source, **x):
        if cle(n) and cle(n) not in cles:
            o = {"numero": pre + hashlib.sha1(cle(n).encode()).hexdigest()[:12], "nom": n, "forme_brute": forme_de(n), "individuelle": False, "source": source, **x}; cles[cle(n)] = o; O.append(o)
    k0 = len(O); t = lire(R, P, "https://www.smb.gov.az/az/nav/startap-sehadetnamesi").decode("utf-8", "replace")
    for T in re.findall(r"(?s)<table.*?</table>", t):
        for l in re.findall(r"(?s)<tr.*?</tr>", T)[1:]:
            C = [txt(c) for c in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", l)]; n = net(C[1]) if len(C) > 2 else None
            if n and STRICT.search(n) and not PERS.search(bas(n)):
                ajoute(n, "KOB-", "KOBİA, sociétés titulaires du certificat « Startap »", x_startup=net(C[2]))
    print(f"[az] KOBİA : {len(O) - k0} nouveaux", flush=True); k0 = len(O)
    try:
        for n in constructions(R, P).values():
            ajoute(n, "TDR-", "ARXKOM, registre d'État des constructions (maîtres d'ouvrage)")
    except Exception as x:
        print(f"[az] constructions : {type(x).__name__} {str(x)[:150]}", flush=True)
    print(f"[az] constructions : {len(O) - k0} nouveaux", flush=True)
    d = R.pd.DataFrame(O); d["pays"] = "az"; d["id"] = "az:" + d["numero"]; d["statut"] = "autre"; d["licence"] = "non précisée (source officielle publique)"; d = d.drop_duplicates("id")
    ind = d["individuelle"].astype(bool); fuite = d.loc[ind, "nom"].str.contains(r"\d{10}") | d.loc[ind, "numero"].str.fullmatch(r"(?:[A-Z]+-)?\d{8,}")
    if fuite.any():   # jamais de VÖEN de personne
        print(f"[az] {int(fuite.sum())} individuelles écartées (numéro dans le nom)", flush=True); d = d.drop(index=fuite[fuite].index)
    print("[az] sources", d["source"].value_counts().to_dict(), "; formes", d["forme_brute"].fillna("(sans)").value_counts().to_dict(), "; remplis", d.notna().mean().round(2).to_dict(), flush=True)
    d = R.avec_ancienne("az", d)
    for c in d.columns:
        if c.startswith("x_"):
            d[c] = d[c].astype("string")
    R.ecrire("az", d, {"source": "AQTA, Azexport, KOBİA, ARXKOM", "licence": "non précisée (sources officielles publiques)", "lu_le": time.strftime("%Y-%m-%d"), "partiel": True, "aqta_complet": fini, "note": ("" if fini else "lecture du registre alimentaire en cours ; ") + "partiel : exploitants alimentaires, exportateurs, jeunes pousses, maîtres d'ouvrage, contrats Banque mondiale et LEI ; registre du commerce non lu ; état des sociétés inconnu"})
    if fini:
        avance.fini()
    else:   # pas d'échec ici : la base provisoire ne serait pas envoyée
        print("[az] base provisoire écrite ; relancer p-az pour continuer la lecture", flush=True)


def sonde(R):   # avancement seulement
    e = R.r2_json("az-avance/etat.json") or {}; s = R.r2_json("az/stats.json"); print("[az] reste", len(e.get("file") or []), "pages ;", len(e.get("vus") or {}), "établissements ; base", s, flush=True)
    from collections import Counter
    V = [x for x in (e.get("vus") or {}).values() if x["p"]]; D = re.compile(r"[0-9]{10}"); f = lambda t: re.sub(r"a+", "a", R.masque(t))[:24].replace("9", "#")
    print("[az] personnes", len(V), "; numéro dans le nom", sum(bool(D.search(x["n"])) for x in V), "; dans le numéro d'enregistrement", sum(bool(D.search(x["u"] or "")) for x in V), "; formes", Counter(f(x["u"]) for x in V).most_common(8), Counter(f(x["n"]) for x in V if D.search(x["n"])).most_common(5), "; sans patronyme", sum(not PERS.search(bas(x["n"])) for x in V), flush=True)
