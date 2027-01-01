"""Botswana : listes officielles publiées (BOCRA, BSE, BTO, REAC, BITC) ; le registre (CIPA) refuse l'accès."""
import hashlib, html as H, io, re, subprocess, sys, time

LIC = "licence non précisée"
BOCRA = "https://www.bocra.org.bw/sites/default/files/LATEST%20BOCRA%20LICENSEE%20LIST%20AS%20%40%20END%20OF%20MARCH%202025....xlsx"
BTO = "https://botswanatourism.co.bw/sites/default/files/2025-08/Accomodation%20Directory%202024%20-%202025.pdf"
REAC = "https://www.reac.co.bw/common_up/reac/files/REAL%20ESTATE%20PROFESSIONAL%20LIST%202026%2027%20(8).xlsx"
BITC = "https://bitc.co.bw/Views/areas/main/export/home/media/catalogue.pdf"
TOUR = re.compile(r"(?i)\b(?:safaris?|tours?|travels?|adventures?|air|airways|aviation|lodges?|camps?|investments?|enterprises?|holdings|car hire|rentals?|charters?|trails|expeditions?)\b")
CAT = re.compile(r"(?i)^(?:fully|selected?|serviced?|service hotel|serviced hotel|hotel|guest ?house|bed &|breakfast|game lodges? &|tented camps?|self|catering|camp ?sites?|lodges?|motel|apartments?)\b")
IMMO = re.compile(r"(?i)\b(?:propert\w*|estates?|valu(?:ers?|ations?)|realt\w+|real|homes?|consult\w+|associates|auction\w*|surveyors|management|services|agency|council|corporation)\b")


def _pdf(b, k="bw"):
    subprocess.run("which pdftotext >/dev/null || (sudo apt-get update -qq && sudo apt-get install -y -qq poppler-utils)", shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    open(f"/tmp/{k}.pdf", "wb").write(b); return subprocess.run(["pdftotext", "-layout", f"/tmp/{k}.pdf", "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")


def _net(k):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", str(k)))).strip(" ,;.*-–•\t")


def _cle(s):
    s = re.sub(r"(?i)\(?\b(?:proprietary|pty|limited|ltd)\b\.?\s*\)?", "", str(s).upper().replace("&", "AND")); return re.sub(r"[^\w]", "", s)


def _feuilles(R, b):
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "openpyxl"], check=True)
    return {n: d.fillna("").values.tolist() for n, d in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str).items()}


def _lire(R):
    P = R.Poli(); O = []
    def une(nom, src, act, statut="actif", ville=None, **k):
        p = re.split(r"(?i)\s*(?:\bt\s?/\s?a\b|/ta\b|\btrading as\b)\s*:?\s*", _net(nom), maxsplit=1); n = _net(p[0]) or _net(p[-1])
        if 2 < len(n) < 110 and re.search(r"[A-Za-z]{2}", n) and "@" not in n and not re.search(r"\d{6}", n):
            O.append({"nom": n, "x_nom_commercial": _net(p[1]) if len(p) > 1 and _net(p[1]) else None, "source": "Botswana, " + src, "activite_brute": act, "statut": statut, "ville": ville, **k})
    def texte(u):
        c, e, b = P.lire(u, timeout=240)
        if c != 200:
            raise RuntimeError(f"HTTP {c}")
        return b
    def bocra():
        LIB = {"SAP": "Télécommunications, services et applications", "NFP": "Télécommunications, infrastructures", "Postal": "Services postaux et de courrier", "Broad": "Radiodiffusion", "Online": "Services en ligne (IPTV, radio en ligne)"}
        for f, L in _feuilles(R, texte(BOCRA)).items():
            act = next((v for k, v in LIB.items() if f.strip().startswith(k)), None); C = {}
            if act is None:
                continue
            for l in L:
                t = {i: v for i, v in enumerate(l) if re.fullmatch(r"(?i)\s*(?:name|name of company|company name)\s*", v)}
                if t:
                    C = t; continue
                for i in C:
                    num = [v for v in l[max(0, i - 3):i] if v.strip()]
                    if l[i].strip() and num:   # une ligne de titre n'a pas de numéro
                        une(l[i], "BOCRA, titulaires de licences (mars 2025)", act)
    def bourse():
        h = texte("https://www.bse.co.bw/companies/").decode("utf-8", "replace")
        for n in re.findall(r'(?is)class="lvca-panel-title">(.*?)</div>', h):
            une(n, "Botswana Stock Exchange, sociétés cotées", None)
    def tourisme():
        for g in _pdf(texte(BTO)).split("\f"):
            l = [q.strip() for q in g.split("\n") if q.strip()]
            if len(l) > 5 and re.fullmatch(r"[A-Z][A-Z .'-]{2,24}", l[0]) and not CAT.match(l[1]) and len(l[1]) < 60 and any(CAT.match(q) for q in l[2:4]):
                une(l[1], "Botswana Tourism Organisation, annuaire de l'hébergement 2024-2025", "Hébergement touristique", "autre", l[0].title())
            m = re.findall(r"(?<!\S)([A-Z][A-Za-z&'’./() -]{3,45}?)\s{2,}(\d[\d ]{5,9}\d)\b", g)
            if len(m) > 15:
                for n, t in m:
                    TOUR.search(n) and une(n, "Botswana Tourism Organisation, annuaire de l'hébergement 2024-2025", "Agence de voyages ou organisateur de circuits", "autre")
    def immobilier():
        for f, L in _feuilles(R, texte(REAC)).items():
            c = None
            for l in L:
                t = [i for i, v in enumerate(l) if re.search(r"(?i)compan|practice|firm", v)]
                if re.search(r"(?i)reac no", " ".join(l)):
                    c = t[0] if t else 3; continue
                if c is not None and re.match(r"(?i)\s*reac", l[0]) and (R.SOCIETE.search(l[c]) or IMMO.search(l[c])) and _cle(l[c]) != _cle(l[1]):
                    une(re.sub(r"(?i)\s*\((?:EA|PV|PM|self)\b.*", "", l[c]), "Real Estate Advisory Council, professionnels inscrits 2026-2027 (société d'exercice)", "Immobilier")
    def exportateurs():
        t = _pdf(texte(BITC)); act = None
        for l in t.split("\n"):
            for q in re.findall(r"•\s*([A-Z0-9][A-Z0-9 &'’().,/-]{2,60})(?=\s{2,}|$|•)", l):
                une(q, "BITC, catalogue des exportateurs", None, "autre")
    for g in (bocra, bourse, tourisme, immobilier, exportateurs):
        a = len(O)
        try:
            g()
        except Exception as x:
            print(f"[bw] {g.__name__} : {type(x).__name__} {str(x)[:120]}", flush=True)
        print(f"[bw] {g.__name__} : {len(O) - a} lignes", flush=True)
    return O


def _reunir(O):
    A = {}
    for r in O:
        k = _cle(r["nom"])
        if not k:
            continue
        v = A.setdefault(k, dict(r, x_sources=r["source"]))
        if v is not r:
            for c, x in r.items():
                v[c] = v.get(c) or x
            if r["statut"] == "actif":
                v["statut"] = "actif"
            if r["source"] not in v["x_sources"]:
                v["x_sources"] += " ; " + r["source"]
    return A


def sonde(R):
    for cc in ("sz", "bw"):
        e = R.r2_json(f"{cc}-avance/etat.json"); s = R.r2_json(f"{cc}/stats.json"); print(cc, s and {k: s.get(k) for k in ("total", "actives", "radiees", "lu_le", "partiel")})
        if e:
            g = e.get("gain", []); print(len(e["vus"]), "lignes", len({k.split("|")[0] for k in e["vus"]}), "noms ; requêtes", e["req"], "restent", len(e["file"]), e["file"][:5], "tours", e.get("tours"), "sautées", len(e.get("trop", [])), e.get("trop", [])[:20]); print([(sum(x[0] for x in g[i:i + 25]), sum(x[1] for x in g[i:i + 25])) for i in range(0, len(g), 25)])


def recolte(R):
    pd = R.pd; A = _reunir(_lire(R)); d = pd.DataFrame(list(A.values())); d["numero"] = [hashlib.sha1(k.encode()).hexdigest()[:12] for k in A]
    if len(d) < 800:   # une liste manque (site muet) : la base d'avant reste
        raise RuntimeError(f"{len(d)} noms seulement, une liste manque : rien n'est écrit")
    d["id"] = "bw:" + d["numero"]; d["pays"] = "bw"; d["licence"] = LIC; d["individuelle"] = None; d["lei"] = None; d["date_debut"] = None; d["code_postal"] = None
    d["individuelle"] = [False if R.SOCIETE.search(n) else None for n in d["nom"]]; d["forme_brute"] = ["Proprietary Limited" if re.search(r"(?i)\bpty\b|proprietary", n) else None for n in d["nom"]]
    R.r2().download_file("openfirm-site", "_state/europe/bw/entreprises.parquet", "/tmp/bw_a.parquet"); a = pd.read_parquet("/tmp/bw_a.parquet")
    Z = {k: i for i, k in enumerate(A)}; n = 0
    for r in a.to_dict("records"):   # ce que la base d'avant savait déjà (LEI, date, ville) passe sur la société de même nom
        i = Z.get(_cle(r["nom"]))
        if i is not None:
            n += 1
            for c in ("lei", "date_debut", "ville", "code_postal"):
                if isinstance(r.get(c), str) and r[c] and not isinstance(d.at[i, c], str):
                    d.at[i, c] = r[c]
            if r["statut"] in ("actif", "radie") and d.at[i, "statut"] == "autre":
                d.at[i, "statut"] = r["statut"]
    R.r2().download_file("openfirm-site", "_state/europe/monde/lei.parquet", "/tmp/lei.parquet"); g = pd.read_parquet("/tmp/lei.parquet", filters=[("Entity.LegalAddress.Country", "==", "BW")]); m = 0
    for r in g.to_dict("records"):   # identifiants LEI (GLEIF, CC0)
        i = Z.get(_cle(r["Entity.LegalName"]))
        if i is not None:
            m += 1; d.at[i, "lei"] = r["LEI"]
            if r["Entity.EntityStatus"] == "ACTIVE":
                d.at[i, "statut"] = "actif"
            for c, k in (("ville", "City"), ("code_postal", "PostalCode")):
                if isinstance(r[f"Entity.LegalAddress.{k}"], str) and not isinstance(d.at[i, c], str):
                    d.at[i, c] = r[f"Entity.LegalAddress.{k}"]
    print(f"[bw] GLEIF : {len(g)} entités, {m} rapprochées", flush=True)
    b = a[~a["nom"].map(_cle).isin(Z) & ~a["source"].isin(set(d["source"]))]; print(f"[bw] {len(d)} noms lus ; base d'avant : {n} rapprochées, {len(b)} gardées", flush=True); d = pd.concat([d, b], ignore_index=True)
    R.ecrire("bw", d, {"source": "BOCRA, Botswana Stock Exchange, Botswana Tourism Organisation, Real Estate Advisory Council, BITC ; Banque mondiale", "licence": LIC + " (listes officielles) ; GLEIF et Banque mondiale : licences d'origine", "lu_le": time.strftime("%Y-%m-%d"), "registre": False, "partiel": True,
                       "note": "petite partie des entreprises : titulaires de licences, sociétés cotées, tourisme, immobilier, exportateurs ; plusieurs noms sont des noms commerciaux ; numéro tiré du nom ; le registre (CIPA) refuse l'accès"})
