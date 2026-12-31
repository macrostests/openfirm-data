"""Nigeria : listes officielles de sociétés (radiations du CAC, certificats de conformité PenCom)."""
import datetime, difflib, hashlib, os, re, subprocess, sys, time, urllib.error, urllib.parse, urllib.request

L = "https://thenigerialawyer.com/wp-content/uploads/"
LOT1 = L + "2023/07/strikeoff-list-batch-001-July-2023_tHENIGERIAlAWYER.pdf"
LOT3 = L + "2024/11/ANNUAL_RETURNS-Complied-Defaulters-CAC-TheNigeriaLawyer.pdf"
LOT6 = "https://businesspost.ng/wp-content/uploads/2026/07/List-of-100k-Companies-6th-Batch.xlsx"
UNC = "https://www.pencom.gov.ng/wp-content/uploads/2026/04/UNCREDITED-CONTIBUTION-EMPLOYERS-LIST-2026.xlsx"
P = "https://www.pencom.gov.ng/wp-content/uploads/"
PCC = {2025: "2025/04/15-MAY-2025.pdf", 2024: "2024/12/23-DECEMBER-2024.pdf", 2023: "2023/01/27-DECEMBER-2023.pdf", 2022: "2022/01/21-DECEMBER-2022-3.pdf", 2021: "2021/01/24-DECEMBER-2021.pdf",
       2020: "2020/01/30-December-2020.pdf", 2019: "2019/01/2019-B.pdf", 2018: "2018/01/27-DECEMBER-2018.pdf", 2017: "2017/05/2017.pdf", 2016: "2017/04/List_of_Organisations_Issued_Compliance_Certificates2016.pdf",
       2015: "2017/04/List_of_Organisations_Issued_Compliance_Certificate2015.pdf", 2014: "2017/04/List_of_Organisations_Issued_Compliance_Certificate2014.pdf",
       2013: "2017/04/List_of_Organisations_Issued_Compliance_Certificate2013.pdf", 2012: "2017/04/List_of_Organisations_Issued_Compliance_Certificate2012.pdf"}


def masque(t):
    return re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t)))


def prendre(R, url, f):
    if not R.permis(url):
        print(f"[ng] robots.txt refuse {url}", flush=True); return None
    time.sleep(2)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=R.UA), timeout=600) as r, open(f, "wb") as s:
            t = r.headers.get("Content-Type")
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                s.write(b)
        print(f"[ng] {url} {r.status} {t} {os.path.getsize(f)} octets", flush=True); return f
    except urllib.error.HTTPError as e:
        print(f"[ng] {url} HTTP {e.code}", flush=True)
    except Exception as e:
        print(f"[ng] {url} {type(e).__name__} {str(e)[:150]}", flush=True)


def texte(f):
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, check=True, stdout=subprocess.DEVNULL)
    i = subprocess.run(["pdfinfo", f], capture_output=True, text=True).stdout
    t = subprocess.run(["pdftotext", "-layout", f, "-"], capture_output=True).stdout.decode("utf-8", "replace")
    return i, t


def exiger(R, url, f):
    if not prendre(R, url, f):
        raise RuntimeError("ng : fichier non lu " + url)
    return f


SANS_LIC = "publication officielle, licence non précisée"
S_CAC = "Nigeria, Corporate Affairs Commission, avis de radiation, "
FORMES = [(r"LIMITED BY GUARANTEE|(?:LTD|LIMITED)[ ./(]*GTE|\bGTE\b", "Company limited by guarantee"), (r"\bP\.?L\.?C\b|PUBLIC LIMITED", "Public limited company"), (r"\bU(?:N)?LTD\b|UNLIMITED", "Unlimited company"),
          (r"\bL\.?L\.?P\b", "Limited liability partnership"), (r"\b(?:LTD|LIMITED|LIMTED|LIMITD|LMTD)\b", "Private company limited by shares")]
net = lambda n: re.sub(r"\s+", " ", str(n)).strip(" .,;_-\t")
VIDES = re.compile(r"\b(?:LTD|LIMITED|LIMTED|LIMITD|LMTD|LIM|NIG|NIGERIA|NIGERIAN|PLC|CO|COMPANY|ENT|ENTERPRISES?|AND|THE|INTL|INTERNATIONAL|GTE|INT)\b")


def cle(n):
    x = re.sub(r"[^A-Z0-9 ]", " ", re.sub(r"[.'’]", "", str(n).upper()).replace("&", " AND ")); y = re.sub(r"\s+", "", VIDES.sub(" ", x)); return y or re.sub(r"\s+", "", x)


def proches(a, b):
    a, b = cle(a), cle(b); return a == b or a.startswith(b) and len(b) > 5 or b.startswith(a) and len(a) > 5 or difflib.SequenceMatcher(None, a, b).ratio() > 0.7


def rc(v):
    m = re.fullmatch(r"(?:RC)?[ :.-]*0*([1-9][0-9]{0,7})(?:[.]0)?", str(v).strip().upper()); return m.group(1) if m else None


def lot1(R):
    i, t = texte(exiger(R, LOT1, "/tmp/ng1.pdf")); L = [x for x in t.replace(chr(12), "\n").splitlines() if x.strip()]; o = []; orph = []; attente = None; perdu = 0
    ent = re.compile(r"(?i)corporate affairs|public notice|list of companies|strik|generated|company name|registration|^[ x\W0-9/:]*$|page [0-9]|cama|section|register")
    for x in L:
        m = re.match(r"^\s*(\d{1,6})(?:\s+(.*?))?\s{2,}(\d{1,7})\s+(\d{1,2}/\d{1,2}/\d{4})\s*$", x)
        if m:
            n = (m.group(2) or "").strip()
            if not n:
                n = " ".join(orph); attente = None
                o.append([n, m.group(3), m.group(4)]); attente = o[-1]; orph = []
            else:
                o.append([n, m.group(3), m.group(4)]); attente = o[-1]; orph = []
        elif not ent.search(x) and not re.search(r"\d{4}\s*$", x):
            orph.append(x.strip()) if attente is None or attente[0] else None
            if attente is not None and not attente[0]:
                attente[0] = x.strip()
        else:
            perdu += bool(re.search(r"\d/\d{4}", x))
    d = R.pd.DataFrame(o, columns=["nom", "rc", "d"]); a = R.pd.to_numeric(d["d"].str.split("/").str[0]); b = R.pd.to_numeric(d["d"].str.split("/").str[1]); print(f"[ng] lot 1 : {len(d)} lignes, {perdu} non lues, vides {int(d['nom'].eq('').sum())}, premier nombre > 12 {int((a > 12).sum())}, second > 12 {int((b > 12).sum())}", flush=True)
    d["date_debut"] = R.pd.to_datetime(d["d"], format="%d/%m/%Y" if (a > 12).sum() > (b > 12).sum() else "%m/%d/%Y", errors="coerce").dt.strftime("%Y-%m-%d"); d["source"] = S_CAC + "juillet 2023"; d["x_situation_cac"] = "annoncée à radier, liste de juillet 2023"; return d


def lot3(R):
    i, t = texte(exiger(R, LOT3, "/tmp/ng3.pdf")); n = []; e = []
    for x in t.replace(chr(12), "\n").splitlines():
        m = re.match(r"^\s*(\d{1,8})\s+(ACTIVE|INACTIVE|[A-Z][A-Z -]*?)?\s*(\d{1,5}|\d{1,2}/\d{1,2}/\d{4})?\s*$", x) if e or "rc_number" in x else None
        if "rc_number" in x:
            e.append(None); continue
        if m:
            e.append((m.group(1), (m.group(2) or "").strip(), m.group(3) or "")); continue
        if not e:
            m = re.match(r"^\s*(\d{1,8})\s+(\S.*?)\s*$", x)
            if m:
                n.append((m.group(1), m.group(2)))
    e = e[1:]; noms = dict(n); meme = sum(a[0] == b[0] for a, b in zip(n, e)); txt = [v[2] for v in e if "/" in v[2]]; print(f"[ng] lot 3 : {len(n)} noms, {len(e)} états, {meme} dans le même ordre, dates texte {len(txt)} dont jour > 12 en premier {sum(int(v.split('/')[0]) > 12 for v in txt)}, dates chiffrées {sum(v[2].isdigit() for v in e)}", flush=True)
    seconds = sum(int(v.split("/")[1]) > 12 for v in txt)
    def date(v):   # le tableur a lu les jours 1 à 12 comme des mois : jour et mois à remettre dans l'ordre
        try:
            if "/" in v:
                a, b, c = map(int, v.split("/")); return (datetime.date(c, a, b) if b > 12 else datetime.date(c, b, a)).isoformat()
            if v:
                q = datetime.date(1899, 12, 30) + datetime.timedelta(int(v)); return (datetime.date(q.year, q.day, q.month) if txt and not seconds and q.day < 13 else q).isoformat()
        except ValueError:
            pass
    d = R.pd.DataFrame([(noms.get(a), a, b, date(c)) for a, b, c in e if a in noms], columns=["nom", "rc", "etat", "date_debut"]); q = R.pd.Series([(datetime.date(1899, 12, 30) + datetime.timedelta(int(v[2]))).day for v in e if v[2].isdigit()]); print(f"[ng] lot 3 : {len(d)} réunies, jours chiffrés de {q.min()} à {q.max()}, années {d['date_debut'].str[:4].min()} à {d['date_debut'].str[:4].max()}", flush=True)
    d["source"] = S_CAC + "novembre 2024"; d["x_situation_cac"] = "état " + d["etat"].str.capitalize() + ", liste des déclarations annuelles manquantes, novembre 2024"; return d


def lot6(R):
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "openpyxl"], check=True)
    d = R.pd.read_excel(exiger(R, LOT6, "/tmp/ng6.xlsx"), dtype=str).rename(columns={"approved_name": "nom", "rc_number": "rc", "status": "etat"}); d["date_debut"] = d["registration_date"].str[:10]; d["source"] = S_CAC + "juillet 2026"
    d["x_situation_cac"] = "état " + d["etat"].str.capitalize() + ", annoncée à radier, juillet 2026"; d["x_annees_sans_declaration"] = d["consecutive_missing_years"]; print(f"[ng] lot 6 : {len(d)} lignes, années {d['date_debut'].str[:4].min()} à {d['date_debut'].str[:4].max()}", flush=True); return d


def pencom(R):
    o = []
    for a, u in sorted(PCC.items(), reverse=True):
        i, t = texte(exiger(R, P + u, f"/tmp/ngp{a}.pdf")); k = perdu = 0
        for x in t.replace(chr(12), "\n").splitlines():
            m = re.match(r"^\s*\d{1,6}\s+(\S.*?)\s+([A-Z]{2,6}[0-9]{6,})\s+(.*)$", x)
            if not m:
                perdu += bool(re.search(r"\d{2}[-/]\w+[-/]\d{2,4}", x)); continue
            r = m.group(3).split(); j = [q for q, v in enumerate(r) if re.fullmatch(r"\d{1,2}[-/](?:\w{3}|\d{1,2})[-/]\d{2,4}", v)]; av = r[:j[0]] if j else r[:2]; ap = r[j[-1] + 1:] if j else []
            o.append((a, m.group(1), m.group(2), rc(av[0]) if len(av) > 1 else None, ap[0].replace(",", "") if ap and re.fullmatch(r"[0-9,]{1,7}", ap[0]) else None)); k += 1
        print(f"[ng] PenCom {a} : {k} lignes, {perdu} non lues", flush=True)
        if not k:
            raise RuntimeError(f"ng : PenCom {a} vide")
    d = R.pd.DataFrame(o, columns=["an", "nom", "code", "rc", "eff"]); g = d.groupby("code")["an"]; d["x_certificats_pencom"] = d["code"].map(g.min()).astype(str) + "-" + d["code"].map(g.max()).astype(str)
    d["rc"] = d.groupby("code")["rc"].transform("first"); d = d.drop_duplicates("code"); d["x_effectif"] = d["eff"]; d["x_effectif_annee"] = d["an"].astype(str).where(d["eff"].notna()); d["source"] = "Nigeria, National Pension Commission, certificats de conformité"
    print(f"[ng] PenCom : {len(d)} employeurs, avec numéro RC {int(d['rc'].notna().sum())}", flush=True); return d


def non_credites(R):
    N = []
    for k, d in R.pd.read_excel(exiger(R, UNC, "/tmp/ngu.xlsx"), sheet_name=None, header=None, dtype=str).items():
        N += [net(x) for x in d.iloc[2:, 1].dropna()]
    n = R.pd.Series(N).drop_duplicates(); s = n[n.str.contains(r"(?i)\b(?:LTD|LIMITED|PLC|GTE|LLP)\b") & (n.str.len() < 120)]; print(f"[ng] employeurs non crédités : {len(N)} lignes, {len(n)} noms, {len(s)} avec une forme de société", flush=True)
    return R.pd.DataFrame({"nom": s, "source": "Nigeria, National Pension Commission, employeurs à cotisations non créditées 2026"})


def construire(R):
    pd = R.pd; C = pd.concat([lot6(R), lot3(R), lot1(R)], ignore_index=True); C["rc"] = C["rc"].map(rc); C["nom"] = C["nom"].fillna("").map(net); C = C[C["rc"].notna()]
    n = len(C); C["_v"] = C["nom"].eq(""); C = C.sort_values("_v", kind="stable").drop_duplicates("rc"); print(f"[ng] CAC : {n} lignes, {len(C)} numéros, sans nom {int(C['nom'].eq('').sum())}", flush=True)
    C = C[C["nom"].ne("")].drop(columns="_v"); C["numero"] = C["rc"]; pris = dict(zip(C["rc"], C["nom"])); E = pencom(R); E["nom"] = E["nom"].map(net); num = []; aj = {}; conflit = 0
    for r, nm, code, ef, ea, ce in E[["rc", "nom", "code", "x_effectif", "x_effectif_annee", "x_certificats_pencom"]].itertuples(index=False):
        if r is None or r != r:
            num.append(code)
        elif r not in pris:
            pris[r] = nm; num.append(r)
        elif proches(nm, pris[r]):
            aj.setdefault(r, (ef, ea, ce)); num.append(None)
        else:
            conflit += 1; num.append(code)
    E["numero"] = num; print(f"[ng] PenCom : {len(aj)} fusionnées avec un numéro connu, {conflit} numéros RC déjà pris par un autre nom, gardées sous leur code employeur", flush=True)
    for i, c in enumerate(("x_effectif", "x_effectif_annee", "x_certificats_pencom")):
        C[c] = C["rc"].map({k: v[i] for k, v in aj.items()})
    E = E[E["numero"].notna()]; m = E["numero"].isin(set(C["rc"])); E = E[~m]; D = pd.concat([C, E], ignore_index=True); K = set(D["nom"].map(cle)); x = D["rc"].isna() & D["nom"].map(cle).isin(set(D.loc[D["rc"].notna(), "nom"].map(cle))); print(f"[ng] sans numéro RC et déjà connues par le nom : {int(x.sum())} retirées", flush=True); D = D[~x]
    U = non_credites(R); U["k"] = U["nom"].map(cle); U = U[~U["k"].isin(K) & U["k"].str.len().gt(2)].drop_duplicates("k"); U["numero"] = "N" + U["k"].map(lambda v: hashlib.sha1(v.encode()).hexdigest()[:12]); print(f"[ng] employeurs non crédités ajoutés : {len(U)}", flush=True)
    D = pd.concat([D, U], ignore_index=True).drop_duplicates("numero"); D["pays"] = "ng"; D["id"] = "ng:" + D["numero"]; D["numero_registre"] = D["rc"]; D["licence"] = SANS_LIC; D["individuelle"] = False; D["date_fin"] = None
    D["statut"] = D["etat"].map({"ACTIVE": "actif", "STRUCK-OFF": "radie"}).fillna("autre"); h = D["nom"].str.upper(); D["forme_brute"] = None
    for r, f in FORMES:
        D.loc[D["forme_brute"].isna() & h.str.contains(r), "forme_brute"] = f
    D["date_debut"] = D["date_debut"].where(D["date_debut"].between("1900-01-01", "2026-12-31"))
    print(f"[ng] total {len(D)} ; formes {D['forme_brute'].value_counts(dropna=False).to_dict()} ; sources {D['source'].value_counts().to_dict()} ; dates {int(D['date_debut'].notna().sum())} ; effectif {int(D['x_effectif'].notna().sum())} ; longueur des noms {D['nom'].str.len().describe().round(1).to_dict()}", flush=True)
    return D.drop(columns=[c for c in D.columns if c not in R.COLS and not c.startswith("x_")]).reset_index(drop=True)


def recolte(R):
    d = R.avec_ancienne("ng", R.avec_gleif("ng", construire(R)))
    R.ecrire("ng", d, {"source": "Corporate Affairs Commission (listes de radiation) et National Pension Commission (certificats de conformité, employeurs)", "licence": SANS_LIC, "lu_le": time.strftime("%Y-%m-%d"), "partiel": True,
                       "note": "listes officielles, pas le registre complet ; listes du CAC lues chez TheNigeriaLawyer et Business Post, le CAC ne les héberge plus ; situation au registre le plus souvent non connue"})


def sonde(R):
    construire(R)
    for u in ("https://arbiterz.com/?p=46629", "https://techeconomy.ng/?p=163985", "https://techeconomy.ng/cac-to-delist-100000-dormant-companies/", "https://www.premiumtimesng.com/?p=895765", "https://economicconfidential.com/cac-companies-dormant/", "https://thenigerialawyer.com/?p=365917",
              "https://www.legit.ng/business-economy/economy/1634388-cac-set-strike-100000-companies-register-compliance", "https://www.mondaq.com/nigeria/corporate-and-company-law/1499758/corporate-affairs-commission-notice-of-intention-to-strike-off-company-names-from-the-register",
              "https://businesspost.ng/wp-content/uploads/2025/07/List-of-100k-Companies-5th-Batch.xlsx", "https://nigeriaminingcadastre.gov.ng/", "https://nogicjqs.gov.ng/", "https://ngxgroup.com/exchange/data/company-profile/"):
        f = prendre(R, u, "/tmp/ng_x")
        if f:
            t = open(f, encoding="utf8", errors="replace").read().replace(chr(92), ""); print(f"[ng] fichiers {sorted(set(re.findall(r'https?:[^\"<> ]+?[.](?:pdf|xlsx?|csv)|https?://(?:docs|drive)[.]google[^\"<> ]+', t)))[:30]}", flush=True)
