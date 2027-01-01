"""Ghana : pas de registre ouvert. Base partielle réunie à partir de listes officielles : extrait du registre (data.gov.gh), sociétés dissoutes et bulletins de l'Office of the Registrar of Companies,
entrepreneurs classés du ministère des Routes, licences (FDA, Banque du Ghana, Energy Commission, Minerals Commission), investissements du GIPC, marchés publics 2007-2013, hôtels 2012.
L'ancienne base (marchés publics OCDS, LEI) est gardée. Dirigeants, téléphones et adresses électroniques ne sont pas lus."""
import html, io, json, re, subprocess, sys, time, zipfile

NP = "licence non précisée"; CCBY = "CC BY 4.0"
AFF = re.compile(r"(?i)\b(?:limited|ltd|plc|lbg|inc|company|co|corp(?:oration)?|enterprises?|ent|ventures?|group|services?|association|agency|agencies|bank|construction|works|trading|industr(?:y|ies)|consult\w*|engineering|engineers|farms?|mining|mines|minerals?|gold|resources|holdings?|"
                 r"investments?|systems|solutions|technolog\w+|international|ghana|gh|motors?|press|printing|publications|pharm\w*|chemists?|hospital|clinic|hotel|lodge|supplies|suppliers|logistics|energy|petroleum|foundation|cooperative|co-operative|society|university|institute|partners|associates|"
                 r"contractors?|builders?|electricals?|furniture|stores?|shop|products?|global|impex|estates?|projects?|merchants?|traders?|communications?|computers?|networks?|media|studio|laborator\w+|medical|health\w*|school|centre|center)\b")
SOC = re.compile(r"(?i)\b(?:limited|ltd|plc|lbg|limited company|inc|corporation|association|foundation|society|union|cooperative|co-operative|university|institute)\b\.?")
VILLES = ("Accra", "Kumasi", "Tema", "Tamale", "Sekondi", "Takoradi", "Sunyani", "Koforidua", "Ho", "Cape Coast", "Wa", "Bolgatanga", "Techiman", "Obuasi", "Tarkwa", "Nkawkaw", "Bawku", "Kintampo", "Berekum", "Wenchi", "Hohoe", "Keta", "Aflao", "Winneba", "Kasoa", "Swedru", "Nsawam", "Mampong", "Konongo", "Dunkwa", "Goaso",
          "Yendi", "Navrongo", "Kpando", "Akosombo", "Suhum", "Oda", "Elmina", "Mankessim", "Salaga", "Damongo", "Nkoranza", "Bibiani", "Prestea", "Axim", "Ejura", "Bekwai", "Asamankese", "Kade", "Somanya", "Dormaa Ahenkro", "Sefwi Wiawso", "Agona Swedru")
RV = re.compile(r"(?<![\w])(" + "|".join(sorted(VILLES, key=len, reverse=True)) + r")(?![\w])", re.I)
MOIS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}


def propre(s):
    return re.sub(r"\s+", " ", str(s or "")).strip(" .,;:-\t")


def cle(n):
    n = " " + re.sub(r"[^A-Z0-9]+", " ", n.upper().replace("&", " AND ").replace("'", "").replace(".", "")) + " "
    n = re.sub(r"^ (?:M S|MS|MESSRS) ", " ", n)
    for a, b in ((" LIMITED ", " LTD "), (" COMPANY ", " CO "), (" GHANA ", " GH "), (" ENTERPRISES ", " ENT "), (" ENTERPRISE ", " ENT ")):
        n = n.replace(a, b)
    return n.replace(" ", "")


def date(s):   # 19-Jul-2024, 7-Feb-24, 15th March 2012, 12/02/2023 (jour d'abord), 2025-05-13
    s = re.sub(r"\s*([-/])\s*", r"\1", str(s or "").strip())
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)", s)
    if m:
        return m.group(0)
    m = re.match(r"(?i)(\d{1,2})(?:st|nd|rd|th)?[- ]+([A-Za-z]{3})[a-z]*[-, ]+(\d{4}|\d\d)\b", s)
    if m and m.group(2).lower() in MOIS:
        j, k, a = int(m.group(1)), MOIS[m.group(2).lower()], int(m.group(3))
    else:
        m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4}|\d\d)\b", s)
        if not m:
            return None
        j, k, a = (int(x) for x in m.groups())
    a += 0 if a > 99 else 2000 if a <= 45 else 1900
    return f"{a:04d}-{k:02d}-{j:02d}" if 1 <= k <= 12 and 1 <= j <= 31 and 1900 <= a <= 2060 else None


def ville(adr):
    m = RV.findall(adr or "")
    return m[-1].title() if m else None


def texte_pdf(b):
    subprocess.run("which pdftotext >/dev/null || sudo apt-get install -y -qq poppler-utils >/dev/null 2>&1", shell=True, check=True, stdout=subprocess.DEVNULL)
    open("/tmp/gh.pdf", "wb").write(b)
    return subprocess.run(["pdftotext", "-layout", "/tmp/gh.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")


def tables(b):   # pdf à bordures : lignes de cellules
    try:
        import pdfplumber
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=True, stdout=subprocess.DEVNULL); import pdfplumber
    with pdfplumber.open(io.BytesIO(b)) as p:
        return [[propre(c) for c in r] for g in p.pages for t in g.extract_tables() for r in t]


def lire_tout(R):
    """Rend (lignes, sources lues). Une source qui échoue est passée : ses lignes de la base d'avant restent."""
    P = R.Poli(); L = []; auj = time.strftime("%Y-%m-%d"); net = lambda c: propre(html.unescape(re.sub(r"<[^>]+>", " ", c)))

    def get(u, debut=None):
        c, e, b = P.lire(u)
        if c != 200 or (debut and not b.startswith(debut)):
            raise ValueError(f"HTTP {c}, {len(b)} o, forme inattendue")
        return b

    def add(src, lic, nom, **k):
        nom = propre(nom); nom = re.sub(r"(?i)^(?:m/s|messrs)\.?\s+", "", nom)
        if len(nom) < 3 or not re.search(r"[A-Za-z]{2}", nom) or len(nom) > 160:
            return
        L.append({"source": src, "licence": lic, "nom": nom, **{a: b for a, b in k.items() if b not in (None, "")}})

    def csvx(b, tete=0):
        return R.pd.read_csv(io.BytesIO(b), header=tete, dtype=str, encoding="latin-1", engine="python", on_bad_lines="skip").fillna("")

    DG = "https://data.gov.gh/sites/default/files/"

    def registre():
        d = R.pd.read_excel(io.BytesIO(get(DG + "clean%20data%202.xlsx", b"PK")), dtype=str, usecols=["RGD_NUMBER", "TIN", "BUSINESS_NAME", "INCORPORATION_DATE", "COMMENCEMENT_DATE", "ISIC_CODE DESCRIPTION", "PRINCIPAL_ACTIVITY"]).fillna("").drop_duplicates("RGD_NUMBER")
        F = {"CS": "Company limited by shares", "CG": "Company limited by guarantee", "BN": "Business name", "CA": "Company unlimited", "ET": "External company", "PT": "Partnership", "PL": "Partnership"}
        for r in d.to_dict("records"):
            n = r["RGD_NUMBER"].strip(); f = n[:2].upper(); i = date(r["INCORPORATION_DATE"]) or date(r["COMMENCEMENT_DATE"])
            add("Registrar General's Department, extrait du registre (data.gov.gh)", NP, r["BUSINESS_NAME"], numero=n or None, numero_registre=n, forme_brute=F.get(f), date_debut=i if i and i <= auj else None, activite_brute=r["ISIC_CODE DESCRIPTION"], x_activites=r["PRINCIPAL_ACTIVITY"][:400], ind=True if f == "BN" else False if f in F else None,
                x_numero_fiscal=r["TIN"] if r["TIN"].startswith("C") else None)

    def orc():
        S = "Office of the Registrar of Companies (orc.gov.gh)"; t = get("https://orc.gov.gh/dissolved-companies-search.php").decode("utf-8", "replace"); n = 0
        for x in re.findall(r'(?s)<li[^>]*dissolved-company-item[^>]*>(.*?)</li>', t):
            add(S, NP, net(x), statut="radie", ind=False); n += 1
        if n < 100:
            raise ValueError(f"{n} sociétés dissoutes seulement")
        t = get("https://orc.gov.gh/publications.php").decode("utf-8", "replace")
        for u in sorted(set(re.findall(r'publications/[\w.-]*bulletin[\w.-]*\.pdf', t))):
            b = get("https://orc.gov.gh/" + u, b"%PDF"); x = re.sub(r"\s+", " ", texte_pdf(b)[:3000]).upper(); m = re.search(r"(\d{1,2})(?:ST|ND|RD|TH)? ([A-Z]{3,9}),? (20\d\d)", x); j = date(" ".join(m.groups())) if m else None
            g = "radie" if "NOTICE OF DISSOLUTION" in x else "avis" if "INTENTION TO STRIKE" in x else None; k = 0
            if g:
                for r in tables(b):
                    if len(r) == 2 and r[0].isdigit():
                        add(S, NP, r[1], statut="radie" if g == "radie" else None, date_fin=j if g == "radie" else None, x_avis=f"Radiation annoncée par l'ORC le {j}" if g == "avis" else None, ind=False); k += 1
            print(f"[gh] {u} : {g}, {k} sociétés", flush=True)

    def gra():
        for j in (1, 2):
            x = zipfile.ZipFile(io.BytesIO(get(f"https://gra.gov.gh/wp-content/uploads/2024/05/DAY-{j}-List-of-VAT-registered-taxpayers-to-be-onboarded-on-the-E-VAT-system.docx", b"PK"))).read("word/document.xml").decode("utf-8")
            for r in re.findall(r"(?s)<w:tr[ >].*?</w:tr>", x):
                c = [propre(html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</w:p>", " ", q)))) for q in re.findall(r"(?s)<w:tc>.*?</w:tc>", r)]
                if len(c) > 2 and re.fullmatch(r"C\d{10}", c[1]):
                    add("Ghana Revenue Authority, assujettis à la TVA (e-VAT, 2024)", NP, c[2], tin=c[1], x_numero_fiscal=c[1], ind=False)

    def gipc():
        for r in csvx(get(DG + "DATASET%203%20FINAL.csv", b"COMP")).to_dict("records"):
            r = {k.strip().upper(): v for k, v in r.items()}; m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", r.get("REGISTERED DATE", ""))
            add("GIPC, investissements enregistrés 2014-2018 (data.gov.gh)", CCBY, r["COMPANY NAME"], ville=ville(r["LOCATION"]), x_region=r["REGION"].title(), x_localite=r["LOCATION"].title(), x_pays_investisseur=r["COUNTRY"].title(), x_propriete=r["OWNERSHIP"].title(), activite_brute=r["ACTIVITY"].capitalize() or r["SECTOR"].capitalize(),
                x_date_gipc=f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}" if m else None, ind=False)

    def routes():
        S = "Ministère des Routes, entrepreneurs classés (mrh.gov.gh)"; U = [x["source_url"] for x in json.loads(get("https://mrh.gov.gh/wp-json/wp/v2/media?search=Contractors&per_page=100&_fields=source_url", b"["))]
        def jour(u):
            m = re.search(r"(\d{1,2})(?:st|nd|rd|th)-([A-Za-z]+)-(\d{4})", u); return date(" ".join(m.groups())) if m else None
        U = sorted({u for u in U if re.search(r"List-of-Contractors-(?:in-(?:NOT-)?|NOT-in-)good", u) and u.endswith(".pdf") and jour(u)}, key=jour, reverse=True); der = next(jour(u) for u in U if "NOT" not in u)
        for u in U:
            T = [l for l in texte_pdf(get(u, b"%PDF")).splitlines() if re.match(r"\s*\d+\s+\S", l)]; k = 0
            for l in T:
                m = re.match(r"\s*\d+\s+(\S.*?)\s+([A-Z]{1,2}\d[A-Z0-9/]{0,6})(?:\s{2,}(.*))?$", l.rstrip())
                if not m:
                    continue
                q = [x for x in re.split(r"\s{2,}", m.group(3) or "") if x]; D = [date(x) for x in q if date(x)]; a = next((x for x in q if not date(x) and re.search(r"(?i)[a-z]{2}", x) and not re.match(r"(?i)(?:CL\b|valid|expired?|rene)", x)), None); k += 1
                add(S, NP, m.group(1), statut="actif" if "NOT" not in u and jour(u) == der else None, x_adresse=a, ville=ville(a), x_classe_travaux=m.group(2), x_licence_fin=max(D) if D else None, activite_brute="Road and civil works contractor")
            print(f"[gh] routes {jour(u)} {'hors règle' if 'NOT' in u else 'en règle'} : {k} sur {len(T)} lignes", flush=True)

    def fda():
        S = "Food and Drugs Authority, titulaires de licence (fdaghana.gov.gh)"; V = set()
        for q in ("LICENSED", "IMPORTERS"):
            for x in json.loads(get(f"https://fdaghana.gov.gh/wp-json/wp/v2/media?search={q}&per_page=100&_fields=source_url", b"[")):
                u = x["source_url"]
                if u.endswith(".pdf") and re.search(r"(?i)LICENSED-IMPORTERS|REGISTERED-IMPORTERS|STORAGE-FACILIT|LICENSED-LOCAL-PHARMA", u):
                    V.add(u)
        for u in sorted(V, reverse=True)[:16]:
            try:
                T = tables(get(u, b"%PDF"))
            except ValueError:
                continue
            h = {}; k = 0; act = "Pharmaceutical manufacturing" if re.search("(?i)local-pharma", u) else "Pharmaceutical storage" if re.search("(?i)storage", u) else "Import of medicines and regulated products"
            for r in T:
                R0 = [c.upper() for c in r]
                if any(re.fullmatch(r"(?:NAME OF )?COMPANY(?: NAME)?", c) for c in R0):
                    h = {"n": next(i for i, c in enumerate(R0) if re.fullmatch(r"(?:NAME OF )?COMPANY(?: NAME)?", c)), "r": next((i for i, c in enumerate(R0) if c == "REGION"), None), "a": next((i for i, c in enumerate(R0) if "LOCATION" in c), None)}; continue
                if h and len(r) > h["n"] and r[0].isdigit() and not re.search(r"(?i)finished pharm|FDA/|PPM/|raw material|medicines|cosmetics|^pharmaceuticals?$", r[h["n"]]):
                    f = date(r[-1]); a = r[h["a"]] if h["a"] is not None and h["a"] < len(r) else None; a = None if a and re.search("(?i)finished pharm|FDA/|medicines", a) else a; k += 1
                    add(S, NP, r[h["n"]], statut="actif" if f and f >= auj else None, x_region=re.sub(r"(?i) region$", "", r[h["r"]]).title() if h["r"] is not None and h["r"] < len(r) else None, x_adresse=a, ville=ville(a), activite_brute=act)
            print(f"[gh] fda {u.split('/uploads/')[1][:60]} : {k} lignes", flush=True)

    def banque():
        S = "Bank of Ghana, établissements agréés (bog.gov.gh)"; t = get("https://www.bog.gov.gh/supervision-regulation/all-institutions").decode("utf-8", "replace")
        for h in sorted(set(x for x in re.findall(r'href=["\']([^"\']+)', t) if re.search("register-of-licensed-inst|/ofisd/|all-institutions/devel", x))):
            x = get(h).decode("utf-8", "replace"); T = re.findall(r"(?is)<table.*?</table>", x); k = 0; typ = h.rstrip("/").split("/")[-1].replace("-", " ").capitalize()
            if not T:
                continue
            E = [net(q).upper() for q in re.findall(r"(?is)<th[^>]*>(.*?)</th>", (re.findall(r"(?is)<thead.*?</thead>", T[0]) or [T[0]])[0])]; i = next((i for i, c in enumerate(E) if re.search(r"\bNAME\b", c) and "ALIAS" not in c), None); a = next((i for i, c in enumerate(E) if "ADDRESS" in c and "MAIL" not in c), None); v = next((i for i, c in enumerate(E) if "LOCATION" in c), None)
            for r in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", T[0]):
                c = [net(q) for q in re.findall(r"(?is)<td[^>]*>(.*?)</td>", r)]
                if i is not None and len(c) > i:
                    ad = c[a] if a is not None and a < len(c) else None; lo = c[v] if v is not None and v < len(c) else None
                    add(S, NP, c[i], statut="actif", x_adresse=ad or lo, ville=ville(lo) or ville(ad), activite_brute=typ, ind=False); k += 1
            print(f"[gh] banque {typ} : {k}", flush=True)

    def energie():
        S = "Energy Commission, registre des licences (energycom.gov.gh)"
        for q, a in (("906:final-licence-register-2025-update", "Energy licence holder"), ("907:list-of-active-bulk-customers-december-2026", None)):
            for r in tables(get("https://www.energycom.gov.gh/index.php/licensing/license-register?download=" + q, b"%PDF")):
                c = [x for x in r if x]
                if len(c) > 2 and c[0].isdigit():
                    lo = c[3] if a and len(c) > 3 else c[2]; add(S, NP, re.sub(r"(?i)\s*\((?:billing|formerly).*", "", c[1]), statut="actif", ville=ville(lo), x_localite=lo.title(), activite_brute=(c[-1] + " licence") if a else None, ind=False)

    def mines():
        S = "Minerals Commission, titulaires de permis (mincom.gov.gh)"; W = "https://www.mincom.gov.gh/wp-content/uploads/"; n = 0
        for f, e in (("2025/07/Defaulting-SSM-Licenses-Publish.pdf", "Petite mine, permis en défaut (07.2025)"), ("2025/10/TERMINATION-OF-ASM-LICENCES.pdf", "Petite mine, permis ou demande visé par une résiliation (10.2025)")):
            for r in tables(get(W + f, b"%PDF")):
                c = [x for x in r if x]
                if len(c) > 1 and c[0].isdigit() and AFF.search(c[1]):
                    add(S, NP, c[1], x_permis=e, x_localite=c[2] if "07/Def" in f and len(c) > 3 else None, x_district=c[3] if "07/Def" in f and len(c) > 3 and not date(c[3]) else None, activite_brute="Small-scale mining"); n += 1
        for f, a in (("2021/07/Small-Scale-Licence-1.xlsx", "Small-scale mining"), ("2021/07/Prospecting-Licence.xlsx", "Mineral prospecting"), ("2021/07/Reconnaissance-Licence.xlsx", "Mineral reconnaissance")):
            d = R.pd.read_excel(io.BytesIO(get(W + f, b"PK")), dtype=str).fillna("")
            for x in d["Owner Name"]:
                x = re.sub(r"\s*\(?\d+(?:\.\d+)?\s*%\)?", "", x)
                if AFF.search(x):
                    add(S, NP, x, x_permis=f"Permis de 2021 : {a}", activite_brute=a)

    def sante():
        S = "Health Facilities Regulatory Agency, établissements licenciés (hefra.gov.gh)"; X = {k.strip().upper(): v.fillna("") for k, v in R.pd.read_excel(io.BytesIO(get("https://hefra.gov.gh/wp-content/uploads/2025/10/VALID-LICENCES-OF-FACILITIES.xlsx", b"PK")), sheet_name=None, dtype=str).items()}; pub = {}
        for r in X["VALID LICENSES"].rename(columns=lambda c: c.strip().upper()).to_dict("records"):
            pub[cle(propre(r["NAME OF FACILITY"]))] = bool(re.search(r"(?i)gov|public", r["OWNERSHIP"]))
        print(f"[gh] santé : {sum(pub.values())} établissements publics écartés sur {len(pub)}", flush=True)
        for f in ("LONG TERM", "PROVISIONAL", "EXPIRED LONG TERM", "EXPIRED"):
            for r in X[f].rename(columns=lambda c: c.strip().upper()).to_dict("records"):
                n, t = propre(r["NAME OF FACILITY"]), propre(r["TYPE OF FACILITY"]).upper(); p = pub.get(cle(n))
                if n.upper() == "NAME OF FACILITY" or p or re.search(r"(?i)\bCHPS\b|government|\bgovt|regional hosp|district hosp|municipal hosp|polyclinic|teaching hosp", n + " " + t) or (p is None and re.search("HEALTH (?:CENT|POST)", t) and not SOC.search(n)):
                    continue
                v = propre(r["TOWN"]).title(); add(S, NP, n, lieu=v, statut="actif" if "EXPIRED" not in f else None, ville=v, x_region=re.sub(r"(?i) region$", "", propre(r["REGION"])).title(), x_district=propre(r["DISTRICT"]).title(), activite_brute=t.capitalize(), x_licence_fin=date(r["DATE EXPIRY"]))

    def marches():
        for f, t, n, a in (("Open%20Tender%20Contracts%20from%202007-2012.csv", 0, 7, 8), ("Open%20Tender%20Contract%202013.csv", None, 7, 8), ("Restricted%20Tender%20Contract%20from%202008-2012.csv", 0, 4, 5), ("Restricted%20Contracts%202013.csv", None, 5, 6)):
            d = R.pd.read_csv(io.BytesIO(get(DG + f)), header=None, dtype=str, encoding="latin-1", engine="python", names=range(14), on_bad_lines="skip").fillna(""); k = 0
            if "AWARDED" in " ".join(d.iloc[0]).upper():   # en-tête présent : position exacte
                E = [x.upper() for x in d.iloc[0]]; n = next(i for i, x in enumerate(E) if "AWARDED TO" in x); a = next(i for i, x in enumerate(E) if x.strip() == "ADDRESS")
            for r in d.iloc[1:].itertuples(index=False):
                if AFF.search(r[n]) and not re.match(r"(?i)\s*(?:mr|mrs|miss|dr|prof)\b", r[n]):
                    ad = propre(r[a]); add("Public Procurement Authority, marchés attribués 2007-2013 (data.gov.gh)", CCBY, r[n], x_adresse=ad if re.search("(?i)box|road|street|avenue", ad) else None, ville=ville(ad)); k += 1
            print(f"[gh] marchés : {k} sur {len(d)}", flush=True)

    def hotels():
        for r in csvx(get(DG + "2012%20List%20Of%20Licensed%20Hotels-1.csv", b",,20"), 1).to_dict("records"):
            lo = propre(r["Physical Location"]); ad = propre(r["Postal Address"]); add("Ghana Tourism Authority, hôtels licenciés 2012 (data.gov.gh)", CCBY, r["Name"], lieu=lo, x_adresse=", ".join(x for x in (lo, ad) if x), ville=ville(lo) or ville(ad), x_region=r["Region"].strip().title(), activite_brute="Hotel, " + r["Grade"] if r["Grade"] else "Hotel", x_chambres=r["Rooms"] if r["Rooms"].isdigit() else None)

    for f in (registre, orc, gra, gipc, routes, fda, banque, energie, mines, marches, hotels):   # gra et sante restent hors lecture : ces deux sites ont répondu le 01.01.2027 une page inattendue à la place du fichier
        n = len(L)
        try:
            f(); print(f"[gh] {f.__name__} : {len(L) - n} lignes", flush=True)
        except Exception as e:   # source passée en entier : ses anciennes lignes restent
            del L[n:]; print(f"[gh] {f.__name__} : passée, {type(e).__name__} {str(e)[:120]}", flush=True)
    return L


def reunir(R, L):
    D = {}; rang = {"radie": 2, "actif": 1, None: 0}
    for r in L:
        k = cle(r["nom"]); lieu = r.pop("lieu", None)
        if lieu is not None and not SOC.search(r["nom"]) and k not in D:
            k += "-" + cle(lieu)[:20]
        q = D.setdefault(k, {"S": []})
        if rang[r.get("statut")] > rang[q.get("statut")]:
            q["statut"] = r["statut"]
        for a, b in r.items():
            if a != "statut":
                q.setdefault(a, b)
        if r["source"] not in q["S"]:
            q["S"].append(r["source"])
    N = []
    for k, q in D.items():
        n = q.pop("numero", None) or (("TIN-" + q["tin"]) if "tin" in q else "NOM-" + k[:70]); q.pop("tin", None); S = q.pop("S"); i = q.pop("ind", None)
        N.append({**q, "k": k, "numero": n, "x_sources": " ; ".join(S), "statut": q.get("statut") or "autre", "individuelle": i if i is not None else False if SOC.search(q["nom"]) else None})
    d = R.pd.DataFrame(N).drop_duplicates("numero"); d["pays"] = "gh"; d["id"] = "gh:" + d["numero"]
    return d


def avec_base(R, d, lues):   # base d'avant gardée avec ses identifiants ; une société déjà connue est complétée, pas doublée
    try:
        R.r2().download_file("openfirm-site", "_state/europe/gh/entreprises.parquet", "/tmp/gh_anc.parquet"); a = R.pd.read_parquet("/tmp/gh_anc.parquet")
    except Exception as e:
        if "404" in str(e) or "NoSuchKey" in str(e):
            return d
        raise
    n0 = len(a); a = a[~a["source"].isin(lues)].copy(); a["k"] = a["nom"].fillna("").map(cle); N = d.drop_duplicates("k").set_index("k"); m = a["k"].isin(N.index) & ~a["k"].duplicated()
    for c in d.columns:
        if c in ("k", "id", "numero", "nom", "pays", "source", "licence", "individuelle"):
            continue
        if c not in a:
            a[c] = None
        v = a["k"].map(N[c].to_dict())
        a[c] = a[c].astype(object)
        r = m & v.notna() & ((a[c].isna() | a[c].astype(str).eq("")) if c != "statut" else v.isin(["radie", "actif"])); a.loc[r, c] = v[r]
    a["ville"] = a["ville"].map(lambda v: v.title() if isinstance(v, str) and (v.isupper() or v.islower()) else v)
    z = R.pd.concat([a, d[~d["k"].isin(set(a["k"]))]], ignore_index=True).drop_duplicates("id")
    print(f"[gh] base d'avant {n0}, gardées {len(a)}, dont {int(m.sum())} complétées ; nouvelles {len(z) - len(a)} ; total {len(z)}", flush=True)
    return z


def sonde(R):
    L = lire_tout(R); lues = {r["source"] for r in L}; d = reunir(R, L); print(len(L), len(d), d["statut"].value_counts().to_dict(), d["source"].value_counts().to_dict())
    for s, g in d.groupby("source"):
        print("##", s)
        for r in g.iloc[:: max(1, len(g) // 5)][:5].to_dict("records"):
            print("  ", {k: str(v)[:60] for k, v in r.items() if k not in ("k", "id", "pays", "source", "licence", "x_sources") and not R.pd.isna(v)})
    z = avec_base(R, d, lues); print(z.notna().mean().round(3).to_dict()); print(z["individuelle"].astype(str).value_counts().to_dict(), z["statut"].value_counts().to_dict()); print(z["ville"].value_counts().head(30).to_dict())
    x = z["nom"].fillna(""); print("noms longs", x[x.str.len() > 90].head(6).tolist(), "douteux", x[~x.str.contains(AFF)].sample(25, random_state=1).tolist())


def recolte(R):
    L = lire_tout(R); lues = {r["source"] for r in L}
    if len(L) < 35000 or len(lues) < 9:
        raise RuntimeError(f"gh : {len(L)} lignes de {len(lues)} sources, lecture jugée incomplète")
    z = avec_base(R, reunir(R, L), lues).drop(columns=["k"])
    for c in R.COLS:
        if c not in z:
            z[c] = None
    print(f"[gh] sans nom {int(z['nom'].isna().sum())} ; avec ville {int(z['ville'].notna().sum())} ; avec date {int(z['date_debut'].notna().sum())} ; numéro du registre {int(z['numero_registre'].notna().sum())}", flush=True)
    R.ecrire("gh", z, {"source": "Listes officielles du Ghana (ORC, data.gov.gh, ministère des Routes, FDA, Bank of Ghana, Minerals Commission, Energy Commission) et marchés publics", "licence": "CC BY 4.0 (data.gov.gh, selon le jeu) ; licence non précisée ailleurs", "lu_le": time.strftime("%Y-%m-%d"), "registre": False, "partiel": True,
                       "note": "pas de registre ouvert : sociétés vues dans des listes officielles ; actif = licence en cours dans la dernière liste ; radié = dissolution publiée par l'ORC ; autre = statut inconnu"})
