"""Îles Caïmans : liste FATCA de l'IRS, SEC (EDGAR), Companies House, CIMA. Fonctions communes aux territoires vg, bm, gi, tc."""
import io, json, re, zipfile


def voir(P, u, n=1500, liens=None, **k):
    try:
        c, e, b = P.lire(u, **k)
    except Exception as x:
        print("##", u[:200], type(x).__name__, str(x)[:200], flush=True); return b""
    print("##", u[:200], c, e.get("Content-Type"), e.get("Content-Length"), len(b), flush=True)
    if b[:4] not in (b"%PDF", b"PK\x03\x04"):
        t = b.decode("utf-8", "replace")
        print(re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", t)))[:n])
        if liens:
            print("LIENS", sorted(set(x for x in re.findall(r'(?:href|action|src)="([^"]+)"', t) if re.search(liens, x)))[:120])
    return b


def pdf(b, pages=None):
    try:
        import pymupdf
    except ImportError:
        import subprocess, sys
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pymupdf"], check=True, stdout=subprocess.DEVNULL); import pymupdf
    d = pymupdf.open(stream=b, filetype="pdf")
    return len(d), "\n".join(d[i].get_text() for i in range(len(d)) if pages is None or i in pages)


def texte(b):
    return re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", b.decode("utf-8", "replace"))))


PAYS5 = {"ky": r"cayman", "vg": r"british virgin|virgin islands.{0,3}british|^b\.?\s?v\.?\s?i\.?$|\bbvi\b|tortola", "bm": r"bermuda", "gi": r"gibraltar", "tc": r"turks"}
JETON = re.compile(r"(?i)\b(ltd|limited|llc|l\.l\.c|inc|incorporated|corp|corporation|company|co|plc|lp|l\.p|llp|partnership|fund|funds|spc|gmbh|s\.?a|n\.?v|b\.?v|holdings?|bank|trustees?|capital|group|partners|investments?|ventures?|foundation|pcc|assurance|insurance|finance|master|feeder|notes|clo)\b")
SOC = "IRS, liste FATCA des institutions financières étrangères (GIIN)", "SEC, EDGAR (sociétés étrangères déposantes)", "Companies House, sociétés étrangères (Free Company Data Product)", "Companies House, personnes morales exerçant un contrôle (PSC)"
US, OGL = "Domaine public (États-Unis)", "Open Government Licence v3.0"


def texte(b):
    return re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", b.decode("utf-8", "replace"))))


def cle(n):   # même société, graphies voisines (LIMITED et LTD, & et AND)
    n = re.sub(r"[.,'’`\"]", "", str(n or "").upper().replace("&", " AND "))
    for a, b in (("LIMITED", "LTD"), ("INCORPORATED", "INC"), ("CORPORATION", "CORP"), ("COMPANY", "CO"), ("LIMITED PARTNERSHIP", "LP"), ("LTD PARTNERSHIP", "LP"), ("L P", "LP"), ("L L C", "LLC")):
        n = re.sub(rf"\b{a}\b", b, n)
    return re.sub(r"[^\w]|_", "", re.sub(r"^THE ", "", n.strip()))


def sans_numero(n):
    import hashlib
    return "N-" + hashlib.sha1(cle(n).encode()).hexdigest()[:12].upper()


def numero(cc, n):   # numéro de registre écrit à la main dans les dépôts britanniques
    n = re.sub(r"[\s]", "", str(n or "").upper())
    n = re.sub(r"^(COMPANY|REG(ISTRATION)?|BVI|BC|NO|NUMBER|N)[.:#]*(NO|NUMBER)?[.:#]*(?=\d)", "", n)
    if cc == "vg":
        return n if re.fullmatch(r"[1-9]\d{2,6}", n) else None
    if cc == "ky":
        m = re.fullmatch(r"([A-Z]{2})?-?(\d{3,6})", n); return (f"{m[1]}-{m[2]}" if m[1] else m[2]) if m else None
    if cc == "tc":
        m = re.fullmatch(r"(?:TC|E)?[.-]?0*(\d{3,6})", n); return f"TC.{int(m[1]):06d}" if m else None
    return n.lstrip("0") if re.fullmatch(r"\d{2,6}", n) else None


def quel(t):
    t = str(t or "").lower().strip()
    return next((c for c, r in PAYS5.items() if re.search(r, t)), None) if t else None


def communs(R, refaire=False):
    """Listes officielles mondiales, lues une fois pour les cinq territoires et gardées 20 jours dans l'espace privé."""
    import csv, os, time
    from botocore.exceptions import ClientError
    K, z = "_state/europe/ky-sources/communs.parquet", "/tmp/communs.parquet"
    if not refaire:
        try:
            o = R.r2().head_object(Bucket="openfirm-site", Key=K)
            if time.time() - o["LastModified"].timestamp() < 20 * 86400:
                R.r2().download_file("openfirm-site", K, z); return R.pd.read_parquet(z)
        except ClientError:
            pass
    P = R.Poli(); L = []
    def compte(nom):
        from collections import Counter
        print(nom, dict(Counter((x["pays"]) for x in L)), flush=True)
    def prendre(u, f):
        c, e, b = P.lire(u, maxi=4)   # règles du site et réponse contrôlées avant le gros fichier
        if c != 200 or b[:2] != b"PK":
            raise RuntimeError(f"réponse inattendue {c}")
        n = R.telecharger(u, f); print(u.split("/")[-1], n, flush=True)
    # 1. IRS
    prendre("https://apps.irs.gov/app/fatcaFfiList/data/FFIListFullCsv.zip", "/tmp/ffi.zip")
    with zipfile.ZipFile("/tmp/ffi.zip") as a:
        for x in csv.DictReader(io.TextIOWrapper(a.open(a.namelist()[0]), "utf-8-sig", errors="replace")):
            c, g, n = quel(x["CountryNm"]), x["GIIN"], (x["FINm"] or "").strip()
            if not c or ".BR." in g or not n:   # succursale : pas une société de plus
                continue
            if re.search(r"(?i)\b(trust|settlement|estate)\b", n) and not JETON.search(re.sub(r"(?i)\btrustees?\b", "", n)):
                continue   # trust familial : pas une société
            L.append({"pays": c, "numero": g, "nom": n, "source": SOC[0], "licence": US, "x_giin": g})
    compte("IRS")
    # 2. Companies House
    b = P.lire("https://download.companieshouse.gov.uk/en_output.html")[2].decode()
    for p in sorted(set(re.findall(r"BasicCompanyData-[\d-]+part\d+_\d+\.zip", b))):
        prendre("https://download.companieshouse.gov.uk/" + p, "/tmp/ch.zip")
        with zipfile.ZipFile("/tmp/ch.zip") as a:
            for x in csv.DictReader(io.TextIOWrapper(a.open(a.namelist()[0]), "utf-8", errors="replace"), skipinitialspace=True):
                k = (x.get("CompanyNumber") or "").strip()
                if k[:2] in ("OE", "FC", "SF", "NF"):
                    c = quel(x.get("CountryOfOrigin"))
                    if c:
                        ad = ", ".join(v for v in (x.get("RegAddress." + q) for q in ("AddressLine1", "AddressLine2", "PostTown", "County", "Country", "PostCode")) if v)
                        L.append({"pays": c, "numero": k, "nom": x["CompanyName"], "source": SOC[2], "licence": OGL, "x_numero_uk": k, "x_adresse": ad or None, "forme_brute": x.get("CompanyCategory")})
        os.remove("/tmp/ch.zip")
    compte("+ Companies House")
    b = P.lire("https://download.companieshouse.gov.uk/en_pscdata.html")[2].decode()
    F = sorted(set(re.findall(r"psc-snapshot-[\d-]+_\d+of\d+\.zip", b))) or sorted(set(re.findall(r'href="([^"]*significant[^"]+\.zip)"', b))); print("PSC", len(F), F[:2])
    vu = set()
    for p in F:
        prendre("https://download.companieshouse.gov.uk/" + p, "/tmp/psc.zip")
        with zipfile.ZipFile("/tmp/psc.zip") as a:
            for l in a.open(a.namelist()[0]):
                if b'"kind":"corporate-entity' not in l and b'"kind":"legal-person' not in l:
                    continue
                d = json.loads(l)["data"]; i = d.get("identification") or {}; n = (d.get("name") or "").strip()
                c = quel(i.get("country_registered")) or quel(i.get("place_registered"))
                if not c or not JETON.search(n):
                    continue
                k = numero(c, i.get("registration_number")); q = (c, k or cle(n))
                if q in vu:
                    continue
                vu.add(q); ad = d.get("address") or {}
                L.append({"pays": c, "numero": k or sans_numero(n), "nom": n, "source": SOC[3], "licence": OGL, "numero_registre": k, "forme_brute": i.get("legal_form"),
                          "x_adresse": ", ".join(str(ad[q]) for q in ("premises", "address_line_1", "address_line_2", "locality", "region", "country", "postal_code") if ad.get(q)) or None})
        os.remove("/tmp/psc.zip")
    compte("+ PSC")
    # 3. SEC
    E = {"E9": "ky", "D8": "vg", "D0": "bm", "J1": "gi"}; libelles = {}
    prendre("https://www.sec.gov/Archives/edgar/daily-index/bulkdata/submissions.zip", "/tmp/sec.zip")
    with zipfile.ZipFile("/tmp/sec.zip") as a:
        for f in a.namelist():
            if "-submissions-" in f or not f.startswith("CIK"):
                continue
            with a.open(f) as h:
                t = h.read()
            m = re.search(rb'"stateOfIncorporation":\s*"([^"]*)"', t); m2 = re.search(rb'"stateOfIncorporationDescription":\s*"([^"]*)"', t)
            if not m or not m[1]:
                continue
            q = (m2[1].decode() if m2 else ""); c = quel(q) or E.get(m[1].decode())
            if not c:
                continue
            libelles[(c, m[1].decode(), q)] = libelles.get((c, m[1].decode(), q), 0) + 1
            d = json.loads(t); n = (d.get("name") or "").strip()
            if not n or (not JETON.search(n) and (d.get("insiderTransactionForOwnerExists") or not d.get("entityType"))):
                continue
            ad = (d.get("addresses") or {}).get("business") or {}; k = str(d["cik"]).lstrip("0")
            L.append({"pays": c, "numero": "CIK" + k, "nom": n, "source": SOC[1], "licence": US, "x_cik": k, "activite_brute": d.get("sicDescription") or None, "x_sic": d.get("sic") or None,
                      "x_adresse": ", ".join(str(ad[q]) for q in ("street1", "street2", "city", "stateOrCountryDescription", "zipCode") if ad.get(q)) or None,
                      "x_anciens_noms": " | ".join(z["name"] for z in d.get("formerNames") or [] if z.get("name")) or None})
    print("codes SEC", libelles); compte("+ SEC")
    d = R.pd.DataFrame(L).astype(object); d.to_parquet(z, index=False); R.r2().upload_file(z, "openfirm-site", K)
    return d


def reunir(R, cc, avis, note, sources):
    """Base d'avant (identifiants LEI) gardée telle quelle, puis avis officiels, puis listes mondiales ; une société par numéro et par nom."""
    pd = R.pd
    try:
        R.r2().download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/avant.parquet"); a = pd.read_parquet("/tmp/avant.parquet")
    except Exception as e:
        if "404" not in str(e) and "NoSuchKey" not in str(e):
            raise
        a = pd.DataFrame(columns=R.COLS)
    a = a[a["source"].fillna("").str.contains("LEI")].copy(); n0 = len(a)
    c = communs(R); c = c[c["pays"] == cc]; ordre = {SOC[3]: 0, SOC[2]: 1, SOC[1]: 2, SOC[0]: 3}
    c = c.assign(_o=c["source"].map(ordre)).sort_values("_o", kind="stable").drop(columns="_o")
    v = pd.DataFrame(avis) if avis else pd.DataFrame(columns=["nom", "numero", "statut", "date_fin"])
    d = pd.concat([a.assign(_lei=True), v, c], ignore_index=True); d["_k"] = d["nom"].map(cle); d["statut"] = d["statut"].fillna("autre")
    # radiation publiée par le registre : elle s'applique aussi à la ligne LEI du même nom, si l'identifiant est plus ancien que la radiation
    if len(v):
        r = v[v["statut"].eq("radie")].assign(_k=lambda t: t["nom"].map(cle)).sort_values("date_fin", na_position="first").drop_duplicates("_k", keep="last").set_index("_k")["date_fin"]
        f = d["_k"].map(r); m = d["_lei"].eq(True) & d["_k"].isin(r.index) & d["statut"].ne("radie") & f.notna() & (d["date_debut"].fillna("") < f.fillna(""))
        d.loc[m, "statut"] = "radie"; d.loc[m, "date_fin"] = f[m]; print("radiations reportées sur une ligne LEI :", int(m.sum()))
        d["_s"] = d["statut"].eq("radie") & ~d["_lei"].eq(True); v2 = d[~d["_lei"].eq(True)].sort_values(["_s", "date_fin"], ascending=[False, False], kind="stable"); d = pd.concat([d[d["_lei"].eq(True)], v2])
    R_ = lambda s: s.fillna("").astype(str).str.upper().str.replace(r"^0+|[^\w]", "", regex=True)
    connus = set(R_(a["numero_registre"])) - {""}
    libre = ~d["_lei"].eq(True); d = d[~(libre & R_(d["numero"]).isin(connus))]
    g = d[["nom", "_k"] + [x for x in ("x_giin", "x_cik", "x_sic", "x_adresse", "x_anciens_noms", "x_numero_uk", "activite_brute", "numero_registre") if x in d]]
    libre = ~d["_lei"].eq(True); d = d[~libre | (~d["_k"].duplicated() & d["_k"].ne(""))].copy()
    for x in ("x_giin", "x_cik", "x_sic", "x_adresse", "x_anciens_noms", "x_numero_uk", "activite_brute", "numero_registre"):   # ce qu'une autre liste sait de la même société
        if x in g:
            s = g.dropna(subset=[x]).drop_duplicates("_k").set_index("_k")[x]; d[x] = d[x].where(d[x].notna(), d["_k"].map(s))
    d = d.drop_duplicates("numero"); d["pays"] = cc; d["id"] = cc + ":" + d["numero"].astype(str)
    i = d["individuelle"] if "individuelle" in d else None
    d["individuelle"] = [None if s == "nom" else False for s in (d["_type"] if "_type" in d else [""] * len(d))]
    d = d.drop(columns=[x for x in ("_k", "_lei", "_s", "_type") if x in d]); d = d.reindex(columns=R.cols_x(d)).astype(object); d = d.where(d.notna(), None)
    print("total", len(d), "; lignes LEI", n0, "gardées", int(d["source"].fillna("").str.contains("LEI").sum()), "; par source", d["source"].value_counts().to_dict(), "; statuts", d["statut"].value_counts().to_dict(), "; noms vides", int(d["nom"].isna().sum()), "; remplies", d.notna().sum().to_dict())
    R.ecrire(cc, d, {"source": sources, "licence": "Domaine public (États-Unis) ; Open Government Licence v3.0 ; CC0 1.0 ; avis officiels : licence non précisée", "partiel": True, "note": note})


def date_iso(t):
    import datetime
    t = str(t).strip()
    for f in ("%d-%m-%Y", "%d-%m-%y", "%d-%b-%Y", "%d %B, %Y", "%d/%m/%Y"):
        try:
            return datetime.datetime.strptime(t, f).strftime("%Y-%m-%d")
        except ValueError:
            pass
    return None


def tables_ky(R, P, voirplus=False):
    """Registre général : sociétés et partnerships radiés (2020 et après), entités dont la radiation est annoncée. Tables publiques des pages, lues par leurs propres demandes."""
    import html as H, urllib.parse
    net = lambda x: H.unescape(re.sub(r"<[^>]+>", "", str(x or ""))).strip(); S = "Cayman Islands General Registry, listes de radiation"; L = []
    def ligne(nom, forme, fin, statut):
        if nom and nom.upper() not in ("COMPANY", "NAME"):
            L.append({"nom": nom, "numero": sans_numero(nom), "forme_brute": forme, "date_fin": fin, "statut": statut, "source": S, "licence": "licence non précisée"})
    for u, f0 in (("companies-register/companies-struck/", None), ("partnerships-register/partnership-struck-off/", "Partnership")):
        u = "https://www.ciregistry.ky/" + u; h = P.lire(u)[2].decode("utf-8", "replace")
        for k, v in re.findall(r"(?s)<input type=\"hidden\" id=\"(table_\d+)_desc\"\s+value='(.*?)'\s*/>", h):
            d = json.loads(H.unescape(v)); t = d["tableWpId"]; p = d["dataTableParams"]; no = re.search(rf'wdtNonceFrontendServerSide_{t}" value="(\w+)"', h)
            x = (p.get("ajax") or {}).get("url"); col = p.get("columnDefs") or []
            if voirplus:
                print(k, t, x, [(c.get("origHeader"), c.get("name")) for c in col], bool(no))
            deb, tot = 0, None
            while x and no and (tot is None or deb < tot):
                q = {"draw": 1, "start": deb, "length": 500, "search[value]": "", "search[regex]": "false", "order[0][column]": 0, "order[0][dir]": "asc", "wdtNonce": no[1]}
                for i, c in enumerate(col):
                    q.update({f"columns[{i}][data]": i, f"columns[{i}][name]": c.get("name") or "", f"columns[{i}][searchable]": "true", f"columns[{i}][orderable]": "true", f"columns[{i}][search][value]": "", f"columns[{i}][search][regex]": "false"})
                c, e, b = P.lire(urllib.parse.urljoin(u, x), data=urllib.parse.urlencode(q).encode(), entetes={"Referer": u, "X-Requested-With": "XMLHttpRequest"})
                try:
                    j = json.loads(b); r = j["data"]; tot = int(j["recordsTotal"])
                except Exception as z:
                    print(k, "réponse", c, len(b), type(z).__name__); break
                for w in r:
                    w = [net(y) for y in w]; ligne(w[1], f0 or (w[2].title() if len(w) > 3 else None), date_iso(w[-1]), "radie")
                deb += 500
                if not r or voirplus:
                    break
            print(k, "total", tot, "lues", len(L), flush=True)
    h = P.lire("https://www.ciregistry.ky/pending-company-strike-offs/")[2].decode("utf-8", "replace")
    for n, t in enumerate(re.findall(r"(?s)<table[^>]+wpdtSimpleTable.*?</table>", h)):
        for w in re.findall(r"(?s)<td[^>]*>(.*?)</td>", t):
            ligne(net(w), ("Exempted", "Resident", "Non Resident", "Limited Liability", "Exempted Limited Partnership")[n] if n < 5 else None, None, "autre")
    print("avec les radiations annoncées", len(L), flush=True)
    return L


def sonde(R):
    P = R.Poli(); v = lambda *a, **k: voir(P, *a, **k)
    L = tables_ky(R, P, True); print(len(L), sum(1 for x in L if x["date_fin"]))
    v("https://www.dci.gov.ky/terms-conditions", 200)
    b = v("https://www.dci.gov.ky/search-reports", 1500, r"(?i)report|document")
    b = v("https://www.dci.gov.ky/licensing/trade-business-licensing/reports", 0).decode("utf-8", "replace"); i = b.find("Report", 60000); print(re.findall(r'href="([^"]+)"', b)[-90:])
    b = v("https://www.sec.gov/foia-services/frequently-requested-documents/form-adv-data", 1500, r"(?i)zip")
    for u in ("https://www.tcifsc.tc/notice", "https://www.tcifsc.tc/business-name-notices", "https://www.tcifsc.tc/fsc-notices", "https://www.tcifsc.tc/list-of-approved-dnfbps", "https://www.tcifsc.tc/list-of-approved-non-profit-organizations", "https://www.tcifsc.tc/trust-companies-licensed-trust-companies"):
        b = v(u, 0, r"(?i)\.pdf"); print(len(re.findall("<tr", b.decode("utf-8", "replace"))), texte(b)[3500:5000])
    import urllib.parse
    b = P.lire("https://busreg.gov.tc/busreg/SearchBusinessLicence.aspx")[2].decode("utf-8", "replace")
    q = {k: re.search(rf'id="{k}" value="([^"]*)"', b)[1] for k in ("__VIEWSTATE", "__VIEWSTATEGENERATOR", "__EVENTVALIDATION")}
    try:
        b = P.lire("https://busreg.gov.tc/busreg/SearchBusinessLicence.aspx", data=urllib.parse.urlencode({**q, "TextBoxSearch": "ltd", "ButtonSearch": "Search"}).encode())[2].decode("utf-8", "replace")
        r = re.findall(r"(?s)<tr.*?</tr>", b); print("busreg", len(b), len(r), [re.sub(r"\s+", " ", re.sub("<[^>]+>", "|", x))[:250] for x in r[:3] + r[-2:]])
    except Exception as x:
        print(type(x).__name__, x)
    v("https://www.gov.bm/roc/services/data", 2500, r"(?i)data|csv|xls|pdf"); v("https://www.gov.bm/roc/news-notices", 800, r"(?i)notice|pdf")
    d = communs(R, True); print(d.groupby(["pays", "source"]).size(), d.groupby("source")["numero_registre"].count())


def recolte(R):
    L = tables_ky(R, R.Poli())
    reunir(R, "ky", L, "Pas de registre ouvert (registre public payant). Institutions financières et fonds (liste FATCA), déposants SEC, sociétés connues de Companies House, listes de radiation du registre depuis 2020.",
           "Listes officielles réunies : IRS (FATCA), SEC (EDGAR), Companies House, Cayman Islands General Registry, identifiants LEI")
