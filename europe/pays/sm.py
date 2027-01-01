"""Saint-Marin : annuaire des entreprises de l'Agenzia per lo Sviluppo Economico - Camera di Commercio (camcom.sm), qui tient le registre des opérateurs économiques.
Liste par début du code d'opérateur (COE, 20 par page), puis la fiche de chaque société. Téléphone, télécopie et site ne sont pas gardés.
Les visures (registroimprese.camcom.sm) demandent un compte : elles ne sont pas lues."""
import html, re, unicodedata

B = "https://www.camcom.sm"
SRC = "Saint-Marin, Agenzia per lo Sviluppo Economico - Camera di Commercio S.p.A. (Annuario Imprese)"
LIC = "licence non précisée"
FORMES = [(r"\bS\.?\s*R\.?\s*L\b\.?\s*(?:UNIPERSONALE|U\b)?", "S.R.L."), (r"\bS\.?\s*P\.?\s*A\b\.?", "S.P.A."), (r"\bS\.?\s*A\.?\s*S\b\.?", "S.A.S."), (r"\bS\.?\s*N\.?\s*C\b\.?", "S.N.C."), (r"\bS\.\s?S\.|SOCIET. SEMPLICE", "S.S."),
          (r"\bCOOP|SOC\. ?COOP|SOCIET. COOPERATIVA", "COOPERATIVA"), (r"\bCONSORZIO\b", "CONSORZIO"), (r"\bFONDAZIONE\b", "FONDAZIONE"), (r"\bASSOCIAZIONE\b", "ASSOCIAZIONE"), (r"\bG\.?E\.?I\.?E\b", "G.E.I.E."), (r"\bTRUST\b", "TRUST")]
AUTRE_ORG = re.compile(r"(?i)\b(?:banca|istituto|ente|azienda autonoma|azienda di stato|eccellentissima|segreteria|dipartimento|universit.|federazione|comitato|parrocchia|congregazione|succursale|ltd|limited|gmbh|s\.?a\.?r\.?l|inc|ag|srls|societ.)\b")


def txt(x):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"(?s)<!--.*?-->|<[^>]+>", " ", x or ""))).strip()


def plat(s):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())


def nom_enseigne(n, slug):   # « enseigne di dénomination » : l'adresse de la fiche réunit les deux sans le « di »
    s = plat(re.sub(r"-sm\d+-\d+$", "", slug))
    if plat(n) != s:
        for m in re.finditer(r"(?i) di ", n):
            if plat(n[:m.start()] + n[m.end():]) == s:
                return n[m.end():].strip(), n[:m.start()].strip() or None
    return n, None


def forme(n):
    return next((f for r, f in FORMES if re.search("(?i)" + r, n)), None)


def page(L, P, u):
    L.attendre()
    for essai in range(3):
        c, e, b = P.lire(u)
        if c == 200:
            return b.decode("utf-8", "replace")
    return None


def recolte(R):
    P = R.Poli(); L = R.Lente("sm", [f"L|sm{k}|1" for k in range(10)], 1.1); V = L.e["vus"]; E = L.e.setdefault("pages", {}); vides = L.e.setdefault("absentes", [])
    while L.tour():
        q = L.e["file"][0]; t, a, *r = q.split("|")
        try:
            if t == "L":
                n = int(r[0]); x = page(L, P, f"{B}/annuario-imprese/ricerca/?text-coe={a}&your-page={n}&your-per_page=20")
                if x is None or "ts-camcom-card-list" not in x:
                    L.stop("page de liste inattendue")
                F = re.findall(r'(?s)<h4 class="info-box-title[^>]*>(.*?)</h4>.*?<p>(.*?)(?:<br|</p>).*?href="/annuario-imprese/scheda/([^"/]+)/"', x); m = max([int(i) for i in re.findall(r"your-page=(\d+)", x)] or [0])
                if not F and (n > 1 or m > 1):
                    L.stop("page de liste sans fiche")
                if n == 1:
                    E[a] = m; L.e["file"] += [f"L|{a}|{i}" for i in range(2, m + 1)]
                for h, ad, s in F:
                    nom, ens = nom_enseigne(txt(h), s)
                    if s not in V:
                        V[s] = {"n": nom, "e": ens, "a": txt(ad)}
                        if forme(nom) or AUTRE_ORG.search(nom):
                            L.e["file"].append(f"F|{s}")
            else:
                x = page(L, P, f"{B}/annuario-imprese/scheda/{a}/"); k = x.find('id="ts-camcom-card-single"') if x else -1
                if k < 0:
                    vides.append(a)
                    if len(vides) > 40:
                        L.stop("trop de fiches absentes")
                else:
                    z = re.sub(r"(?s)<!--.*?-->", "", x[k:]); ad = re.search(r'(?s)info-box-inner.*?<p>(.*?)<br', z); V[a]["f"] = {"ad": txt(ad.group(1)) if ad else None}
                    for l, v in re.findall(r"(?s)<strong[^>]*>(.*?)</strong>\s*<p>(.*?)</p>", z):
                        l = re.sub(r"(?i)^descrizione\b.*?(?=(?:capitale sociale|numero dipendenti|anno di \w+|fascia di fatturato|codice ateco principale)$)", "", txt(l)); l = l if re.fullmatch(r"(?i)capitale sociale|numero dipendenti|anno .{0,25}|fascia di fatturato|codice ateco principale", l) else "autre"
                        if l != "autre":
                            V[a]["f"][l] = txt(v)[:400]
        except R.Refus as x:
            L.stop(f"refus du site ({x})")
        L.e["file"].pop(0)
    lab = {}
    for v in V.values():
        for c in v.get("f", {}):
            lab[c] = lab.get(c, 0) + 1
    print(f"[sm] pages {E} ; {len(V)} opérateurs ; fiches lues {sum('f' in v for v in V.values())}, absentes {len(vides)} ; champs {lab}", flush=True)
    O = []
    for s, v in V.items():
        f = v.get("f", {}); coe = re.search(r"-sm(\d+)-\d+$", s)
        if not coe:
            continue
        g = lambda r: next((w for c, w in f.items() if re.search(r, c) and w), None)
        ad = f.get("ad") or v["a"]; cp = re.search(r"\b(4789\d)\b", ad); vi = re.split(r"\b4789\d\b" if cp else r" , ?[\d/\w-]*\s", ad)[-1]; vi = re.sub(r"[\s(\-]*\bR\.?\s?S\.?\s?M\b\.?\)?.*$|\(.*$", "", vi).strip(" ,-") or None
        rue = re.sub(r"\s+,", ",", ad.split(cp.group(1))[0] if cp else ad).strip(" ,-") or None; fo = forme(v["n"]); soc = bool(fo or AUTRE_ORG.search(v["n"])); cap = g(r"(?i)capitale"); an = re.search(r"\b(1[89]\d\d|20[0-2]\d)\b", g(r"(?i)anno|costituzione|fondazione") or ""); at = g(r"(?i)ateco")
        O.append({"id": "sm:SM" + coe.group(1), "pays": "sm", "numero": "SM" + coe.group(1), "nom": v["n"], "forme_brute": fo, "statut": "actif", "date_debut": None, "date_fin": None, "code_postal": cp.group(1) if cp else None, "ville": vi if vi and not re.search(r"\d", vi) else None,
                  "activite_brute": at, "source": SRC, "licence": LIC, "individuelle": not (soc or cap), "x_enseigne": v["e"], "x_adresse": rue if soc else None, "x_annee_creation": an.group(1) if an else None, "x_capital": cap, "x_effectif": g(r"(?i)dipendenti|addetti"), "x_chiffre_affaires": g(r"(?i)fatturato")})
    d = R.pd.DataFrame(O).drop_duplicates("numero"); print(f"[sm] {len(O)} lignes, {len(d)} numéros ; individuelles {int(d['individuelle'].sum())} ; remplis " + " ; ".join(f"{c} {100 * d[c].notna().mean():.0f} %" for c in d.columns) + f" ; villes {d['ville'].nunique()} ; formes {d['forme_brute'].value_counts().to_dict()}", flush=True)
    if len(d) < 4000:
        L.stop("moins de 4000 opérateurs, lecture suspecte")
    d = R.avec_ancienne("sm", d)
    R.ecrire("sm", d, {"source": SRC, "licence": LIC, "lu_le": R.time.strftime("%Y-%m-%d"), "partiel": True, "note": "annuaire officiel des opérateurs économiques en activité (sociétés et individuels), sans les radiés ; « individuelle » déduit de la forme juridique dans le nom"})
    L.fini()


def sonde(R):
    P = R.Poli()
    for a, n in (("sm0", 2), ("sm0", 3), ("sm0", 48), ("sm2", 2), ("sm0", 1)):
        c, e, b = P.lire(f"{B}/annuario-imprese/ricerca/?text-coe={a}&your-page={n}&your-per_page=20"); x = b.decode("utf-8", "replace"); k = x.find('id="ts-camcom-card-list"')
        print(a, n, c, len(b), k, len(re.findall(r"/annuario-imprese/scheda/", x)), len(re.findall('info-box-title', x)), txt(x[k:k + 9000])[:300] if k > 0 else txt(x[x.find("<main"):])[:600])
    print(sorted((R.r2_json("sm-avance/etat.json") or {}).get("file", []))[:3], (R.r2_json("sm-avance/etat.json") or {}).get("file", [])[:3])
