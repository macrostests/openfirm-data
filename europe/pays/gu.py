# Guam, et lecture commune aux territoires américains du Pacifique et à la Micronésie : listes fédérales américaines du domaine public (pas un registre du commerce)
import hashlib, io, json, re, subprocess, time, urllib.parse, zipfile

CODES = ("GU", "MP", "AS", "FM")
SUFFIXE = r"\b(?:L\.? ?L\.? ?C|INC|INCORPORATED|CORP|CORPORATION|LTD|LIMITED|L\.?L\.?P|L\.?P|P\.?L\.?L\.?C|P\.?C|COMPANY|ASSOCIATION|ASSOCIATES|FOUNDATION|CHURCH|MINISTRIES|SCHOOL|ACADEMY|UNIVERSITY|COLLEGE|SOCIETY|CLUB|COOPERATIVE|CO-OP|PARTNERSHIP|ENTERPRISES?|HOLDINGS|GROUP|SERVICES?)\b"
LARGE = SUFFIXE[:-3] + r"|CONSTRUCTION|BUILDERS|CONTRACTORS?|ENGINEERING|ENGINEERS|ARCHITECTS|CONSULTANTS|CONSULTING|RESTAURANT|CAFE|BAKERY|CATERING|STORE|MARKET|MART|SHOP|BOUTIQUE|SALON|SPA|HOTEL|RESORT|MOTEL|TRAVEL|TOURS|TRANSPORT|TRANSPORTATION|TRUCKING|FREIGHT|LOGISTICS|SHIPPING|AIRLINES|AUTO|AUTOMOTIVE|MOTORS|RENTALS?|REALTY|REAL ESTATE|PROPERTIES|DEVELOPMENT|INVESTMENTS?|INSURANCE|BANK|CREDIT UNION|TRADING|IMPORTS?|WHOLESALE|SUPPLY|SUPPLIES|EQUIPMENT|ELECTRICAL|ELECTRIC|PLUMBING|ELECTRONICS|TECHNOLOGIES|TECHNOLOGY|SYSTEMS|SOLUTIONS|COMMUNICATIONS|MEDIA|PRINTING|PUBLISHING|NEWS|CLINIC|DENTAL|MEDICAL|PHARMACY|HOSPITAL|HEALTH|LAUNDRY|CLEANING|SECURITY|FISHING|FARMS?|FISHERIES|INTERNATIONAL|PACIFIC|INDUSTRIES|PRODUCTIONS|DESIGNS?|STUDIO|FITNESS|CENTER|COUNCIL|LEAGUE|ORGANIZATION|INSTITUTE|PROGRAM|MISSION|PARISH|DIOCESE|AUTHORITY)\b"


def cle(s):
    return s.fillna("").str.upper().str.replace(r"\b(?:D\.?B\.?A\.?|D/B/A)\b.*|\b(?:THE|L\.? ?L\.? ?C|INC|CORP|CORPORATION|INCORPORATED|LTD|LIMITED|CO|COMPANY)\b|[^A-Z0-9]", "", regex=True)


def societe(s):   # nom d'organisation ; « personne DBA enseigne » écarté
    u = s.fillna("").str.upper(); avant = u.str.replace(r"\bD\.?/?B\.?/?A\b.*", "", regex=True)
    return (~u.str.contains(r"\bD\.?/?B\.?/?A\b", regex=True) & u.str.contains(LARGE, regex=True)) | avant.str.contains(SUFFIXE, regex=True)


def empreinte(pre, s):
    return s.map(lambda x: pre + hashlib.sha1(x.encode()).hexdigest()[:12])


def propre(s):
    return s.astype("string").fillna("").str.replace(r"\s+", " ", regex=True).str.strip()


def assembler(R, M):   # une ligne par société ; la première source l'emporte
    d = R.pd.concat(M, ignore_index=True); d["nom"] = propre(d["nom"]); d = d[d["nom"].str.len().gt(2)]; d["cle"] = cle(d["nom"]); d = d[d["cle"].str.len().gt(1) & d["numero"].notna()].reset_index(drop=True)
    for c in {"ville", "code_postal", "activite_brute", "x_adresse"} & set(d.columns):   # une source sans ville prend celle d'une autre liste
        d[c] = d[c].astype(object).where(d[c].notna(), d.assign(v=d[c].astype(object)).groupby("cle")["v"].transform("first"))
    d = d[~d["cle"].duplicated() | d["source"].str.startswith("CNMI Registrar")].drop_duplicates("numero")   # registre : deux sociétés de même nom réduit (Inc et LLC) restent deux
    return d.astype(object).where(d.notna(), None).reset_index(drop=True)


def federal(R):
    """Extrait des cinq codes en une seule lecture, gardé 25 jours dans R2 pour les autres territoires."""
    K = "_state/europe/gu-avance/federal2.parquet"
    try:
        o = R.r2().get_object(Bucket="openfirm-site", Key=K)
        if time.time() - o["LastModified"].timestamp() < 25 * 86400:
            d = R.pd.read_parquet(io.BytesIO(o["Body"].read())); print(f"[gu] extrait fédéral déjà lu : {len(d)} lignes", flush=True); return d
    except Exception as x:
        print(f"[gu] extrait fédéral à lire ({type(x).__name__})", flush=True)
    pd, P, M, ratés = R.pd, R.Poli(), [], []

    def tel(u, f):
        if not R.permis(u):
            raise R.Refus("robots.txt")
        time.sleep(1.1); R.telecharger(u, f); return f

    def garder(d, source, tri=True):
        d["etat"] = propre(d["etat"]).str.upper(); d = d[d["etat"].isin(CODES)].copy(); n = len(d); d["nom"] = propre(d["nom"]); d = d[societe(d["nom"])] if tri else d
        if len(d):
            M.append(d.assign(source=source))
        print(f"[gu] {source} : {n} lignes des territoires, {len(d)} gardées", flush=True)

    def irs():
        for k in range(1, 5):
            d = pd.read_csv(tel(f"https://www.irs.gov/pub/irs-soi/eo{k}.csv", "/tmp/eo.csv"), dtype=str, usecols=["EIN", "NAME", "STREET", "CITY", "STATE", "ZIP"], encoding_errors="replace")
            garder(pd.DataFrame({"numero": "EIN-" + d["EIN"], "nom": d["NAME"], "ville": d["CITY"], "etat": d["STATE"], "code_postal": d["ZIP"].str[:5], "forme_brute": "Exempt organization", "statut": "actif", "x_adresse": d["STREET"]}), "IRS, Exempt Organizations Business Master File", False)

    def ppp():
        B = "https://data.sba.gov/sites/default/files/distribution/SBA-OCA-2022-07-001/"; S = []
        for n in ["public_150k_plus_240930"] + [f"public_up_to_150k_{k}_240930" for k in range(1, 13)]:
            for d in pd.read_csv(tel(B + n + ".csv", "/tmp/ppp.csv"), dtype=str, usecols=["LoanNumber", "BorrowerName", "BorrowerAddress", "BorrowerCity", "BorrowerState", "BorrowerZip", "BusinessType", "NAICSCode", "JobsReported"], encoding_errors="replace", on_bad_lines="skip", chunksize=500000):
                S.append(d[d["BorrowerState"].isin(CODES)])
        d = pd.concat(S); d = d[d["BusinessType"].notna() & ~d["BusinessType"].fillna("").str.contains(r"sole|self.?employed|independent|individual|trust|tenant", case=False)]
        garder(pd.DataFrame({"numero": "PPP-" + d["LoanNumber"], "nom": d["BorrowerName"], "ville": d["BorrowerCity"], "etat": d["BorrowerState"], "code_postal": d["BorrowerZip"].str[:5], "forme_brute": propre(d["BusinessType"]), "activite_brute": d["NAICSCode"], "statut": "autre", "x_adresse": d["BorrowerAddress"], "x_effectif": d["JobsReported"]}), "SBA, PPP loan data (2020-2021)")

    def sba7a():
        h = P.lire("https://data.sba.gov/dataset/7a-504-foia")[2].decode("utf-8", "replace")
        for u in re.findall(r'href="(https://data\.sba\.gov/[^"]+FOIA_[^"]+\.csv)"', h):
            for d in pd.read_csv(tel(u, "/tmp/7a.csv"), dtype=str, encoding_errors="replace", on_bad_lines="skip", chunksize=300000):
                d.columns = [c.lower() for c in d.columns]; g = lambda c: d[c] if c in d else None
                d = d[d["borrstate"].isin(CODES) & ~d["businesstype"].fillna("").str.contains("individual", case=False)]
                if len(d):
                    garder(pd.DataFrame({"numero": empreinte("SBA-", cle(d["borrname"])), "nom": d["borrname"], "ville": g("borrcity"), "etat": d["borrstate"], "code_postal": d["borrzip"].str[:5], "forme_brute": d["businesstype"], "activite_brute": g("naicsdescription"), "statut": "autre", "x_adresse": g("borrstreet")}), "SBA, 7(a) and 504 loan data (FOIA)")

    def npi():
        U = "https://download.cms.gov/nppes/NPI_Files.html"; h = P.lire(U)[2].decode("utf-8", "replace")
        u = re.findall(r"""href=["']?([^"' >]*NPPES_Data_Dissemination_[A-Za-z]+_[0-9]{4}[^"' >]*[.]zip)""", h, re.I)[0]; z = zipfile.ZipFile(tel(urllib.parse.urljoin(U, u), "/tmp/npi.zip"))
        n = max((i for i in z.infolist() if re.search(r"npidata_pfile.*\.csv$", i.filename) and "header" not in i.filename.lower()), key=lambda i: i.file_size).filename
        L = "Provider Business Practice Location Address "; A = "Provider First Line Business Practice Location Address"; c = ["NPI", "Entity Type Code", "Provider Organization Name (Legal Business Name)", L + "City Name", L + "State Name", L + "Postal Code", "NPI Deactivation Date", A]; S = []
        with z.open(n) as f:
            for d in pd.read_csv(f, dtype=str, usecols=c, chunksize=1000000):
                S.append(d[d[c[1]].eq("2") & d[c[6]].isna() & d[c[4]].isin(CODES)])
        d = pd.concat(S); garder(pd.DataFrame({"numero": "NPI-" + d["NPI"], "nom": d[c[2]], "ville": d[c[3]], "etat": d[c[4]], "code_postal": d[c[5]].str[:5], "statut": "autre", "x_adresse": d[A]}), "CMS, NPPES (organisations)")

    def dol():
        for an in (2025, 2023, 2020, 2016, 2012):
            for t, pre in (("F_5500_SF", "SF_SPONS"), ("F_5500", "SPONS")):
                try:
                    z = zipfile.ZipFile(tel(f"https://askebsa.dol.gov/FOIA%20Files/{an}/Latest/{t}_{an}_Latest.zip", "/tmp/dol.zip")); n = next(x for x in z.namelist() if x.lower().endswith(".csv"))
                    d = pd.read_csv(z.open(n), dtype=str, encoding_errors="replace", on_bad_lines="skip", low_memory=False)
                    col = lambda r: next((x for x in d.columns if re.search(r, x)), None); k = {"nom": col(r"^" + pre + r"OR_(?:DFE_)?NAME$") or col(pre + r".*_NAME$"), "ville": col(pre + r".*(US|MAIL).*CITY"), "etat": col(pre + r".*(US|MAIL).*STATE"), "code_postal": col(pre + r".*(US|MAIL).*ZIP"), "numero": col(pre + r".*EIN$")}
                    garder(pd.DataFrame({x: d[v] for x, v in k.items()}).assign(numero=lambda x: "EIN-" + x["numero"], code_postal=lambda x: x["code_postal"].str[:5], statut="autre"), "U.S. Department of Labor, Form 5500")
                except R.Refus:
                    raise
                except Exception as x:
                    print(f"[gu] {t} {an} non lu : {type(x).__name__}", flush=True)

    def cw1():
        B = "https://www.dol.gov/agencies/eta/foreign-labor/performance"; h = P.lire(B)[2].decode("utf-8", "replace")
        for u in sorted(set(re.findall(r'href="([^"]*CW-?1_Disclosure[^"]*\.xlsx)"', h)), reverse=True):
            c, e, b = P.lire(urllib.parse.urljoin(B, u.replace(" ", "%20")), timeout=300); d = pd.read_excel(io.BytesIO(b), dtype=str); d.columns = [x.upper() for x in d.columns]
            col = lambda *r: next((d[x] for q in r for x in d.columns if re.fullmatch(q, x)), pd.Series(pd.NA, index=d.index, dtype="string"))
            fein = col("EMPLOYER_FEIN", ".*FEIN").str.replace(r"\D", "", regex=True); noms = col("LEGAL_BUSINESS_NAME", "EMPLOYER_NAME", ".*LEGAL.*NAME", "EMPLOYER.*NAME")
            garder(pd.DataFrame({"nom": noms, "numero": ("EIN-" + fein).where(fein.fillna("").str.len().eq(9), empreinte("CW1-", cle(noms))), "ville": col("EMPLOYER_CITY"), "etat": col("EMPLOYER_STATE"), "code_postal": col("EMPLOYER_POSTAL_CODE", "EMPLOYER_ZIP.*").str[:5], "activite_brute": col("NAICS_CODE", "NAIC.*"), "x_adresse": col("EMPLOYER_ADDRESS_?1", "EMPLOYER_ADDRESS.*")}).replace({"etat": {"NORTHERN MARIANA ISLANDS": "MP"}}).assign(statut="autre"), "U.S. Department of Labor, CW-1 disclosure data")

    def frs():
        for e in ("gu", "mp", "as"):
            z = zipfile.ZipFile(io.BytesIO(P.lire(f"https://ordsext.epa.gov/FLA/www3/state_files/state_combined_{e}.zip", timeout=300)[2])); n = next(x for x in z.namelist() if "ORGANIZATION_FILE" in x.upper())
            d = pd.read_csv(z.open(n), dtype=str, encoding_errors="replace", on_bad_lines="skip"); garder(pd.DataFrame({"numero": empreinte("FRS-", cle(d["ORG_NAME"])), "nom": d["ORG_NAME"], "ville": d["CITY_NAME"], "etat": d["STATE_CODE"], "code_postal": d["POSTAL_CODE"].str[:5], "statut": "autre", "x_adresse": d["MAILING_ADDRESS"]}), "EPA, Facility Registry Service")

    def depenses():
        U = "https://api.usaspending.gov/api/v2/search/spending_by_category/recipient/"; fin = time.strftime("%Y-%m-%d")
        for e, lieu in (("GU", {"country": "USA", "state": "GU"}), ("MP", {"country": "USA", "state": "MP"}), ("AS", {"country": "USA", "state": "AS"}), ("FM", {"country": "FSM"}), ("FM", {"country": "USA", "state": "FM"})):
            S = []
            for p in range(1, 101):
                q = {"filters": {"recipient_locations": [lieu], "time_period": [{"start_date": "2007-10-01", "end_date": fin}]}, "limit": 100, "page": p}
                c, _, b = P.lire(U, data=json.dumps(q).encode(), entetes={"Content-Type": "application/json"}); j = json.loads(b)
                if c != 200:
                    print(f"[gu] USAspending {e} page {p} : HTTP {c}", flush=True); break
                S += [(x["name"], x.get("uei")) for x in j["results"] if x.get("name") and not re.search(r"MULTIPLE|MISCELLANEOUS|REDACTED", x["name"])]
                if not j["page_metadata"]["hasNext"]:
                    break
            d = pd.DataFrame(S, columns=["nom", "uei"]); d = d[d["uei"].notna() | propre(d["nom"]).str.upper().str.contains(SUFFIXE, regex=True)]; u = d["uei"].astype("string"); garder(d.assign(numero=("UEI-" + u).where(u.notna(), empreinte("USA-", cle(d["nom"]))), etat=e, statut="autre", x_uei=d["uei"]), "USAspending (bénéficiaires de contrats, subventions et prêts fédéraux)")

    def fmcsa():   # fichier déjà gardé dans R2 par le fil des compléments
        R.r2().download_file("openfirm-site", "_state/europe/us/complements/us-transport.parquet", "/tmp/fm.parquet"); d = pd.read_parquet("/tmp/fm.parquet", columns=["numero", "nom", "etat"])
        garder(pd.DataFrame({"numero": "DOT-" + d["numero"].astype(str), "nom": d["nom"], "etat": d["etat"], "statut": "autre"}), "FMCSA, Company Census File")
    for f in (irs, ppp, npi, dol, cw1, sba7a, frs, depenses, fmcsa):
        try:
            f()
        except Exception as x:
            ratés.append(f.__name__); print(f"[gu] {f.__name__} non lu : {type(x).__name__} {str(x)[:100] if isinstance(x, R.Refus) else ''}", flush=True)
    d = pd.concat(M, ignore_index=True); print(f"[gu] extrait fédéral : {len(d)} lignes ; sources non lues : {ratés}", flush=True)
    for c in d.columns:
        d[c] = d[c].astype("string")
    if not set(ratés) & {"irs", "ppp", "npi", "depenses"}:
        b = io.BytesIO(); d.to_parquet(b, index=False); R.r2().put_object(Bucket="openfirm-site", Key=K, Body=b.getvalue())
    return d


def ecrire(R, cc, M, source, note, individuelle=None, licence=None):
    d = assembler(R, M); n = len(d); d = R.garder_numeros(d.assign(etat=cc, cle=cc + "|" + d["nom"].str.upper().str.replace(R.CLE_US, "", regex=True)), cc).drop_duplicates("numero"); S = d["nom"].str.upper().str.contains(SUFFIXE, regex=True)
    if "individuelle" not in d:
        d["individuelle"] = None
    d["individuelle"] = d["individuelle"].astype(object).where(d["individuelle"].notna(), S.map({True: False, False: None}).astype(object)); d["ville"] = propre(d["ville"]).str.replace(r"[,.]*\s*(?:GU|GUAM|MP|CNMI|AS|FM)?[.,]?\s*\d*$", "", regex=True).str.strip().replace("", None).str.title()
    for c in ("x_adresse", "x_adresse_postale"):   # adresse gardée pour les sociétés certaines seulement
        if c in d:
            d[c] = d[c].astype(object).where(d["individuelle"].eq(False), None)
    vide = d["forme_brute"].isna(); N = d["nom"].str.upper().str.replace(".", "", regex=False).str.strip(" ,"); d["forme_brute"] = d["forme_brute"].astype(object)
    for motif, forme in ((r"\b(?:LLC|L L C|PLLC)$", "Limited Liability Company(LLC)"), (r"\bL?LLP$", "Limited Liability Partnership"), (r"\b(?:PC|PROFESSIONAL CORPORATION)$", "Professional Corporation"), (r"\b(?:INC|INCORPORATED|CORP|CORPORATION)$", "Corporation")):
        o = vide & N.str.contains(motif, regex=True); d.loc[o, "forme_brute"] = forme; vide &= ~o
    if "licence" not in d:
        d["licence"] = None
    d["licence"] = d["licence"].astype(object).where(d["licence"].notna(), "domaine public (gouvernement fédéral des États-Unis)")
    d = d.drop(columns=["cle", "etat"], errors="ignore").assign(pays=cc, id=cc + ":" + d["numero"]).reset_index(drop=True)
    d = R.avec_ancienne(cc, d); print(f"[{cc}] {n} sociétés lues ; {d['source'].value_counts().to_dict()} ; villes vides {d['ville'].isna().mean():.0%}", flush=True)
    R.ecrire(cc, d, {"source": source, "licence": licence or "domaine public (gouvernement fédéral des États-Unis)", "lu_le": time.strftime("%Y-%m-%d"), "partiel": True, "note": note})


VILLAGES = "HAGATNA HEIGHTS|ASAN|BARRIGADA|CHALAN PAGO|ORDOT|DEDEDO|HAGATNA|AGANA|INARAJAN|INALAHAN|MANGILAO|MERIZO|MONGMONG|PITI|SANTA RITA|SINAJANA|TALOFOFO|TAMUNING|TUMON|UMATAC|YIGO|YONA|AGAT|MAITE|TOTO"


def locales(R):   # entrepreneurs du bâtiment licenciés, organisations exonérées : jamais le propriétaire, le responsable, le téléphone ni l'e-mail
    pd, P, M, L = R.pd, R.Poli(), [], "licence non précisée (source officielle)"
    try:
        h = P.lire("https://clb.guam.gov/contractors-listing/")[2].decode("utf-8", "replace").replace("\\/", "/")
        for i in dict.fromkeys(re.findall(r"docs\.google\.com/spreadsheets/d/([\w-]{30,})", h)):
            c, e, b = P.lire(f"https://docs.google.com/spreadsheets/d/{i}/export?format=csv")
            if c != 200 or "csv" not in str(e.get("Content-Type")):
                print(f"[gu] liste des entrepreneurs : HTTP {c}", flush=True); continue
            d = pd.read_csv(io.BytesIO(b), dtype=str); d.columns = [re.sub(r"\s+", " ", str(x)).strip().lower() for x in d.columns]; n = len(d); col = lambda r: d[next(x for x in d.columns if re.search(r, x))]
            t = propre(col("type of business")); a = propre(col("physical address")).replace("", pd.NA); m = propre(col("mailing address")).replace("", pd.NA); nom = propre(col("company name")); seul = t.str.contains(r"sole|individual", case=False)
            o = pd.DataFrame({"numero": "CLB-" + propre(col("company license")), "nom": nom, "forme_brute": t.replace("", None), "statut": "actif", "x_licence_du": pd.to_datetime(col("^license issued$"), errors="coerce").dt.strftime("%Y-%m-%d"), "x_adresse": a.fillna(m), "x_adresse_postale": m, "x_classes": propre(col("classification")), "ville": a.fillna(m).str.upper().str.findall(r"\b(" + VILLAGES + r")\b").str[-1], "code_postal": m.str.extract(r"\b(969\d\d)\b")[0], "activite_brute": "Licensed contractor", "individuelle": seul.map({True: True, False: None}).astype(object)})
            o = o[o["numero"].str.len().gt(4) & nom.ne("") & (societe(nom) | t.str.contains(r"corp|llc|limited|partner", case=False))]; o.loc[o["forme_brute"].fillna("").str.contains(r"corp|llc|limited", case=False), "individuelle"] = False
            print(f"[gu] entrepreneurs licenciés : {n} lignes, {len(o)} gardées ; formes {len(set(t))}", flush=True); M.append(o.assign(source="Guam Contractors License Board", licence=L))
    except Exception as x:
        print(f"[gu] entrepreneurs non lus : {type(x).__name__}", flush=True)
    try:
        subprocess.run("which pdftotext >/dev/null || sudo apt-get install -y -qq poppler-utils >/dev/null 2>&1", shell=True); h = P.lire("https://www.guamtax.com/")[2].decode("latin-1")
        u = re.findall(r'href="([^"]*TaxExemptforPublishing[^"]*\.pdf)"', h)[0]; open("/tmp/ex.pdf", "wb").write(P.lire(urllib.parse.urljoin("https://www.guamtax.com/", u))[2]); S = []; pos = 48
        for l in subprocess.run(["pdftotext", "-layout", "/tmp/ex.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace").split("\n"):
            m = re.match(r"\s*\f?(50\S+)\s{2,}(\S.*?)\s{2,}([AR])(?=\s|$)(.*)", l)
            if m:
                S.append([m.group(2), m.group(3), (re.findall(r"\b\d\d-\d{7}\b", m.group(4)) or [None])[0], (re.findall(r"\b(969\d\d)\b", m.group(4)) or [None])[0], (re.findall(r"\b(" + VILLAGES + r")\b", m.group(4).upper()) or [None])[-1]]); pos = m.start(3)
            elif S and re.match(r" {6,11}\S", l) and "Listing" not in l:
                S[-1][0] += " " + l[:pos].strip()
            elif re.search(r"Page \d+ of", l):
                S.append(["", "", None, None, None])   # fin de page : pas de suite de nom
        d = pd.DataFrame([x for x in S if x[0]], columns=["nom", "s", "ein", "code_postal", "ville"]); o = d.drop(columns=["s", "ein"]).assign(numero=("EIN-" + d["ein"].str.replace("-", "")).where(d["ein"].notna(), empreinte("DRT-", cle(d["nom"]))), statut=d["s"].map({"A": "actif", "R": "autre"}), forme_brute="Tax-exempt organization", individuelle=False, source="Guam Department of Revenue and Taxation, tax-exempt organizations", licence=L)
        print(f"[gu] organisations exonérées : {len(o)} lignes, {int((o['statut'] == 'actif').sum())} en vigueur", flush=True); M.append(o)
    except Exception as x:
        print(f"[gu] organisations exonérées non lues : {type(x).__name__}", flush=True)
    return M


def sonde(R):
    d = locales(R)
    for x in d:
        print(len(x), x["nom"].str.len().describe().to_dict(), x["ville"].value_counts().head(8).to_dict(), x["forme_brute"].value_counts().head(8).to_dict(), x.iloc[:, :8].head(4).to_dict("records"))


def recolte(R):
    M = locales(R); f = federal(R)
    ecrire(R, "gu", M + [f[f["etat"] == "GU"]], "listes officielles de Guam (entrepreneurs licenciés, organisations exonérées) et listes fédérales américaines (IRS, SBA, CMS, DOL, EPA, FMCSA, USAspending)", "listes publiques locales et fédérales, pas le registre : partiel ; situation connue seulement pour les entrepreneurs licenciés et les organisations exonérées", licence="domaine public (listes fédérales) ; licence non précisée (listes officielles de Guam)")
