"""Rwanda. Le registre (RDB) n'est pas lisible : listes officielles publiées.
RPPA : entreprises classées pour les marchés de bâtiment et de génie civil (numéro fiscal = numéro de société) ; RCA : coopératives enregistrées ; LEI ; base d'avant.
Ni responsables, ni téléphones, ni adresses électroniques : ces colonnes ne sont pas lues."""
import re, io, sys, html, hashlib, subprocess, urllib.parse, collections

RPPA = "https://www.rppa.gov.rw/publications"
RCA = "https://www.rca.gov.rw/fileadmin/user_upload/RCA/Publications/LIST_OF_REGISTERED_COOPERATIVES/"
S_RPPA = "Rwanda Public Procurement Authority (RPPA), entreprises classées"; S_RCA = "Rwanda Cooperative Agency (RCA), coopératives enregistrées"
LIC = "publication officielle, licence non précisée"
DOM = {"BUILDING": "Buildings", "ROAD": "Roads and bridges", "DRINK": "Drinking water and sanitation", "MARSH": "Marshland and irrigation", "DAM": "Dams"}
PROV = {"mvk": "Kigali", "east": "Eastern", "west": "Western", "north": "Northern", "south": "Southern"}
DIST = "bugesera gatsibo kayonza kirehe ngoma nyagatare rwamagana gasabo kicukiro nyarugenge burera gakenke gicumbi musanze rulindo gisagara huye kamonyi muhanga nyamagabe nyanza nyaruguru ruhango karongi ngororero nyabihu nyamasheke rubavu rusizi rutsiro".split()
cle = lambda s: re.sub(r"[^\w]|_", "", str(s or "")).upper()
propre = lambda s: re.sub(r"\s+", " ", str(s or "")).strip(" ,;")
cle2 = lambda s: re.sub(r"(LIMITED|LTD|COLTD)$", "", cle(s))   # même nom avec ou sans « Ltd »


def lire_pdf(P, u):
    c, e, b = P.lire(u, timeout=180)
    if c != 200 or b[:4] != b"%PDF":
        raise RuntimeError(f"PDF inattendu : HTTP {c}, {len(b)} octets")
    import pdfplumber
    return pdfplumber.open(io.BytesIO(b))


def liens(P, u):
    c, e, b = P.lire(u, timeout=90); x = b.decode("utf-8", "replace")
    return [urllib.parse.urljoin(u, html.unescape(h).strip()).split("#")[0] for h in re.findall(r'(?i)<a\b[^>]*?href\s*=\s*["\']([^"\']+)["\']', x)]


def rppa(P):   # listes en cours, puis listes passées, les plus récentes d'abord ; seules celles qui portent le numéro fiscal
    f, vus, F = [RPPA], set(), []
    while f and len(vus) < 8:
        u = f.pop(0); vus.add(u)
        for h in liens(P, u):
            if re.search(r"(?i)Companies_Categorisation/.*\.pdf$", h):
                h in F or F.append(h)
            elif "tx_filelist" in h and re.search(r"Companies_Categorisation", h) and h not in vus and h not in f:
                f.append(h)
    print("[rw] RPPA :", len(F), "fichiers", flush=True); S = {}; sans = {}
    for u in sorted(F, key=lambda h: "History" in h):
        try:
            d = lire_pdf(P, u)
        except RuntimeError as x:
            print("[rw] RPPA, fichier écarté :", str(x)[:120], flush=True); continue
        conseil = bool(re.search(r"(?i)consult", u.rsplit("/", 1)[-1])); courant = "History" not in u; n = m = 0; dom = None
        for p in d.pages:
            for t in p.extract_tables():
                for l in t:
                    l = [propre(c) for c in l]
                    if any(re.search(r"(?i)company.?name", c) for c in l):
                        dom = l; continue
                    if len(l) < 4 or not re.fullmatch(r"\d{1,5}", l[0]):
                        continue
                    k = next((i for i in range(1, len(l)) if re.fullmatch(r"\d{9}", l[i].replace(" ", ""))), None)
                    if len(l) == 4:   # numéro, nom, numéro fiscal, catégories en toutes lettres
                        nom, tin, z = l[1], l[2].replace(" ", ""), [(a, b) for a, b in re.findall(r"(?i)([a-z &]+?)\s*\(\s*CATEGORY\s+([A-Z]\d?)\s*\)", l[3])]
                    else:   # numéro, numéro fiscal, nom, une colonne par domaine
                        nom, tin, z = l[2], l[1].replace(" ", ""), [(dom[i] if dom and i < len(dom) else "", l[i]) for i in range(3, len(l)) if re.fullmatch(r"[A-Z]\d?", l[i])]
                    if k and not re.search(r"[A-Za-z]{2}", nom):
                        continue
                    cat = {}
                    for a, b in z:
                        q = next((v for c, v in DOM.items() if c in cle(a)), None); q and cat.setdefault(q, b)
                    if not re.fullmatch(r"\d{9}", tin):
                        if courant and len(cle(nom)) > 2:
                            sans.setdefault(cle2(nom), (nom, conseil, cat)); m += 1
                        continue
                    n += 1; o = S.setdefault(tin, {"nom": nom, "act": set(), "cat": {}}); o["act"].add("conseil" if conseil else "travaux")
                    for a, b in cat.items():
                        o["cat"].setdefault(("conseil, " if conseil else "") + a, b)
        print(f"[rw] RPPA : {len(d.pages)} pages, {n} lignes avec numéro, {m} sans ; {len(S)} numéros", flush=True)
    noms = {cle2(o["nom"]) for o in S.values()}; L = []
    for tin, o in S.items():
        L.append((tin, o["nom"], o["act"], o["cat"]))
    for k, (nom, c, cat) in sans.items():
        if k not in noms:
            L.append(("RPPA-" + hashlib.sha1(k.encode()).hexdigest()[:12], nom, {"conseil" if c else "travaux"}, {("conseil, " if c else "") + a: b for a, b in cat.items()}))
    A = {"travaux": "Building and civil engineering works", "conseil": "Engineering consultancy (design and supervision)"}
    return [dict(numero=t, nom=n, activite_brute=" ; ".join(A[a] for a in sorted(z, reverse=True)), x_categories_marches=" ; ".join(f"{a} {b}" for a, b in c.items()) or None, source=S_RPPA,
                 numero_registre=t if t[0] != "R" else None,
                 individuelle=False if re.search(r"(?i)\b(ltd|limited|plc|s\.?\s?a\.?\s?r\.?\s?l|sarl|company|corporation|group|cooperative|inc|co|cie)\b", n) else None,
                 forme_brute="Limited company" if re.search(r"(?i)\b(ltd|limited|s\.?\s?a\.?\s?r\.?\s?l)\b", n) else "Cooperative" if re.search(r"(?i)cooperative|koperative", n) else None) for t, n, z, c in L]


def rca(P):
    S = {}
    for f, act, forme in (("ubuhinziok.pdf", "ubuhinzi", "Cooperative"), ("ubworozi.pdf", "ubworozi", "Cooperative"), ("saccos.pdf", "Savings and credit cooperative (SACCO)", "Savings and credit cooperative"),
                          ("unionsbon-2.pdf", None, "Cooperative union"), ("federationsok.pdf", None, "Cooperative federation")):
        d = lire_pdf(P, RCA + f); n = vu = 0; motif = re.compile(r"^(\d{1,4})([A-Z]{3,4}U?\d{3,4})?(.+?)(mvk|east|west|north|south)(" + "|".join(DIST) + r")(.*?)(\d{4}-\d{1,2}-\d{1,2}|\d{1,2}-\d{1,2}-\d{4}|0)(?!\d)(.*)$", re.S)
        secours = re.compile(r"^(\d{1,4})()(.+?)(mvk|east|west|north|south)()([a-z ]*)(\d{4}-\d{1,2}-\d{1,2}|\d{1,2}-\d{1,2}-\d{4}|0)(?!\d)(.*)$", re.S)   # district absent ou mal écrit
        rate = collections.Counter()
        for p in d.pages:
            for t in p.find_tables():
                for r in t.rows:
                    x0, a, x1, b = r.bbox; C = [c for c in p.chars if a - 0.5 <= (c["top"] + c["bottom"]) / 2 <= b + 0.5]; s = ""; y = None
                    for c in C:   # ordre d'écriture du fichier : les textes qui se chevauchent à l'impression restent séparés
                        if y is not None and abs(c["top"] - y) > 4 and s and not s.endswith(" "):
                            s += " "
                        s += c["text"]; y = c["top"]
                    s = s.strip()
                    if not re.match(r"\d", s):
                        continue
                    vu += 1; m = motif.match(re.sub(r"\s*(mvk|east|west|north|south)\s*(" + "|".join(DIST) + r")\s*", r"\1\2", s)) or secours.match(s)
                    if not m:
                        rate[R_masque(s)] += 1; continue
                    _, code, nom, pr, di, se, da, ac = m.groups(); nom, se = propre(nom), propre(se)
                    if len(cle(nom)) < 2:
                        continue
                    k = f"{cle(nom)}|{di}|{cle(se)}"; j = [int(v) for v in da.split("-")] if "-" in da else [0, 0, 0]
                    if j[2] > 1900:
                        j = [j[2], j[0], j[1]]
                    dd = "%04d-%02d-%02d" % tuple(j) if 1950 < j[0] < 2027 and 1 <= j[1] <= 12 and 1 <= j[2] <= 31 else None
                    ac = propre(re.sub(r"[!&]", " ; ", re.sub(r"@", " : ", ac))) or act
                    n += 1; S.setdefault(k, dict(numero="RCA-" + hashlib.sha1(k.encode()).hexdigest()[:12], nom=nom, ville=di.capitalize() or None, date_debut=dd, activite_brute=ac, forme_brute=forme, source=S_RCA, individuelle=False, x_region=PROV[pr], x_secteur=(se.capitalize() or None) if di else None))
        print(f"[rw] RCA : {len(d.pages)} pages, {vu} lignes numérotées, {n} lues ; {len(S)} coopératives ; formes non lues {len(rate)}", flush=True); ESSAI and print(rate.most_common(8))
    return list(S.values())


ESSAI = False
R_masque = str


def construire(R):
    global R_masque
    R_masque = R.masque; subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=True); P = R.Poli()
    d = R.pd.DataFrame(rppa(P) + rca(P)); d["pays"] = "rw"; d["id"] = "rw:" + d["numero"]; d["statut"] = "autre"; d["licence"] = LIC
    if d["id"].duplicated().any() or len(d) < 6000:
        raise RuntimeError(f"rw : {len(d)} lignes, {int(d['id'].duplicated().sum())} doublons, arrêt")
    return d


def recolte(R):
    d = construire(R); d = R.avec_gleif("rw", d); d = R.avec_ancienne("rw", d)
    try:   # entreprises des lectures passées sorties des listes depuis : gardées
        a = R.pd.read_parquet("/tmp/anc.parquet"); a = a[a["source"].isin([S_RPPA, S_RCA]) & ~a["id"].isin(set(d["id"])) & ~a["nom"].map(cle).isin(set(d["nom"].map(cle)))]
        print("[rw] sorties des listes, gardées :", len(a), flush=True); d = R.pd.concat([d, a], ignore_index=True)
    except FileNotFoundError:
        pass
    R.ecrire("rw", d, {"source": S_RPPA + " ; " + S_RCA + " ; LEI ; Banque mondiale", "licence": LIC, "lu_le": R.time.strftime("%Y-%m-%d"), "partiel": True,
                       "note": "listes officielles : entreprises classées pour les marchés de construction (numéro fiscal, qui est le numéro de société) et coopératives enregistrées (liste d'environ 2015) ; registre des sociétés (RDB) non lisible, situation non connue"})
    print("[rw] remplissage", {c: round(float(d[c].notna().mean()), 3) for c in d.columns}, d["source"].str[:30].value_counts().to_dict(), flush=True)


def sonde(R):
    global ESSAI
    ESSAI = True; d = construire(R); print(len(d), d.source.value_counts().to_dict(), d.individuelle.value_counts(dropna=False).to_dict(), d.forme_brute.value_counts(dropna=False).to_dict())
    print("longueur des noms", d.nom.str.len().describe().to_dict(), "noms répétés", int(d.nom.map(cle).duplicated().sum()))
    for s in (S_RPPA, S_RCA):
        for l in d[d.source.eq(s) & d.individuelle.eq(False)].sample(14, random_state=3).fillna("").to_dict("records"):
            print("  ", {k: v for k, v in l.items() if k not in ("source", "licence", "pays", "id", "statut")})
    print("noms longs", d[d.source.eq(S_RCA)].assign(n=lambda x: x.nom.str.len()).sort_values("n").nom.tail(12).tolist()); print("villes", d.ville.nunique(), "dates", d.date_debut.min(), d.date_debut.max(), d.date_debut.notna().sum())
    P = R.Poli()   # listes de l'autorité du médicament, publiées en PDF : encore en ligne ? (en-têtes seulement)
    for u in ("https://rwandafda.gov.rw/wp-content/uploads/2026/07/1.-LIST-OF-FOOD-MANUFACTURERS-WITH-FBO-LICENSE-JUNE-2026.pdf", "https://rwandafda.gov.rw/wp-content/uploads/2026/04/10.-eLIST-OF-FOOD-PRODUCTS-WHOLESALERS-AND-RETAILERS-WITH-PREMISES-LICENSE-MARCH-2026.pdf", "https://rwandafda.gov.rw/monitoring-tool/documents-management/uploads/1/Licensed-Premises/1781785269_2.%20LIST%20OF%20LICENSED%20HUMAN%20WHOLESALE%20PHARMACIES-MAY%2020261.pdf"):
        try:
            x = lire_pdf(P, u); print("FDA", len(x.pages), [(len(t), t[0]) for t in x.pages[0].extract_tables()])
        except Exception as e:
            print("FDA", type(e).__name__, str(e)[:120])
