"""Saint-Christophe-et-Niévès : registre de la TVA publié par l'Inland Revenue Department (sociétés et commerces assujettis), et commerces agréés aux journées de TVA réduite. Le registre des sociétés n'est pas lu."""
import re, html, json, io, collections, urllib.parse


def lire(R, P, u, **k):
    try:
        u = urllib.parse.quote(u, safe=":/%?&=,+;~#!()"); c, e, b = P.lire(u, **k); print(f"{c} {len(b)} {e.get('Content-Type')} {u[:200]}", flush=True)
        return c, b
    except R.Refus as x:
        print(f"REFUS {x} {u[:120]}", flush=True)
    except Exception as x:
        print(f"{type(x).__name__} {str(x)[:110]} {u[:120]}", flush=True)
    return 0, b""


def texte(b):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", b.decode("utf8", "replace"))))).strip()


def liens(u, b):
    return [(urllib.parse.urljoin(u, html.unescape(l)), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()) for l, t in re.findall(r'(?s)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', b.decode("utf8", "replace"))]


def base(R, cc):
    try:
        s = R.r2_json(f"{cc}/stats.json"); print(cc, "stats", str(s)[:500])
    except Exception as x:
        print(cc, "stats", type(x).__name__, str(x)[:80])
    try:
        R.r2().download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/b.parquet"); d = R.pd.read_parquet("/tmp/b.parquet"); print(cc, len(d), d["source"].value_counts().to_dict(), d["statut"].value_counts().to_dict())
    except Exception as x:
        print(cc, "base", type(x).__name__, str(x)[:80])


def accueil(R, P, us, n=90, t=300):
    for u in us:
        c, b = lire(R, P, u)
        if c == 200 and b[:4] != b"%PDF":
            L = list(dict.fromkeys((a.replace("https://", ""), x[:60]) for a, x in liens(u, b))); print("  texte", texte(b)[:t]); print("  liens", len(L), L[:n])


def wp(R, P, site, mots):
    for q in mots:
        c, b = lire(R, P, f"{site}/wp-json/wp/v2/media?search={q}&per_page=100&_fields=source_url,date")
        if c != 200:
            return
        try:
            print("  ", q, [(x["date"][:10], x["source_url"].split("/uploads/")[-1]) for x in json.loads(b) if not re.search(r"(?i)\.(png|jpe?g|webp|gif)$", x["source_url"])][:60])
        except Exception as x:
            print("  ", type(x).__name__)

def pdf(b):
    import subprocess, sys
    try:
        import pymupdf
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pymupdf"], check=True); import pymupdf
    return pymupdf.open(stream=b, filetype="pdf")


def voir(R, P, u, pages=(0, 1, 2), n=900):
    c, b = lire(R, P, u)
    if b[:4] != b"%PDF":
        print("  pas un PDF", texte(b)[:200]); return
    D = pdf(b); T = [p.get_text("text", sort=True) for p in D]; print("  pages", len(D), "caractères", sum(map(len, T)), "LIMITED", sum(len(re.findall(r"(?i)\b(?:ltd|limited|inc|corp|llc|s\.?a)\b", t)) for t in T), "images", sum(len(p.get_images()) for p in D))
    for i in pages:
        if i < len(T):
            print(f"  --- p{i}", re.sub(r"[ \t]{3,}", "  |  ", T[i])[:n].replace("\n", " // "))
    return T


S = "https://www.sknird.com/wp-content/uploads/"
TVA = "Saint-Christophe-et-Niévès, registre de la TVA (Inland Revenue Department)"
JOURS = "Saint-Christophe-et-Niévès, commerces agréés aux journées de TVA réduite (Inland Revenue Department)"
OFF = "publication officielle, aucune licence écrite"
REG = [("2020/09/VAT-REG-NOV_2019.pdf", "2019-11-01"), ("2021/08/VAT-REGISTRY-AUGUST-01-2021.pdf", "2021-08-01"), ("2022/04/VAT-REG-APRIL-01_2022.pdf", "2022-04-01"), ("2023/04/VAT-REG-APRIL-01_2023.pdf", "2023-04-01")]
SOC = re.compile(r"(?i)\b(?:ltd|limited|inc|incorporated|llc|l\.l\.c|corp|corporation|company|co|plc|partners|partnership|association|society|union|university|school|college|ministry|department|church|trust|bank|authority|board|club|hotel|resort|foundation|government|group|enterprises?|services|associates|chambers|holdings)\b")
DUR = re.compile(r"(?i)\b(?:ltd|limited|inc|incorporated|llc|corp|corporation|plc)\b")
MOIS = {m: i for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split(), 1)}


def cle(v):
    return re.sub(r"LIMITED$", "LTD", re.sub(r"[^\w]", "", str(v or "").upper().replace("&", "AND")))


def net(v):
    return re.sub(r"\s+", " ", str(v or "")).strip()


def jour(v):
    m = re.match(r"(\d{1,2})-([A-Z]{3})[A-Z]*-(\d\d(?:\d\d)?)$", net(v).upper())
    return f"{int(m[3][-2:]) + 2000}-{MOIS[m[2]]:02d}-{int(m[1]):02d}" if m and m[2] in MOIS else None


def page_tva(p):
    """Lignes d'une page du registre : numéro à gauche, puis colonnes repérées par l'alignement à gauche le plus fréquent."""
    M = []
    for w in p.get_text("words"):
        import pymupdf
        r = (pymupdf.Rect(w[:4]) * p.rotation_matrix).normalize() if p.rotation else w; M.append((r[0], r[1], r[2], r[3], w[4]))
    D = [w for w in M if re.fullmatch(r"\d{1,2}-[A-Z]{3}-\d\d", w[4].upper())]
    if not D:
        return []
    xd = sorted(w[0] for w in D)[len(D) // 2]; N = sorted((w for w in M if re.fullmatch(r"\d{6,10}", w[4]) and w[0] < xd), key=lambda w: w[1]); G = collections.Counter()
    reg = sorted(w[0] for w in M if w[4].upper() in ("NEVIS", "ST.") and xd + 20 < w[0] < xd + 110 and any(abs(w[1] - d[1]) < 3 for d in D)); xr = reg[len(reg) // 2] if reg else xd + 45
    L = collections.defaultdict(list)
    for w in M:
        L[round(w[1] / 2)].append(w)
    for v in L.values():
        v.sort(); fin = None
        for w in v:
            if w[0] > xr + 30 and (fin is None or w[0] - fin > 4.5):
                G[round(w[0] / 2)] += 1
            fin = w[2]
    C = []
    for x, n in G.most_common():
        if len(C) < 3 and all(abs(x - c) > 12 for c in C):
            C.append(x)
    if len(C) < 3:
        return []
    a, b, c = (x * 2 - 3 for x in sorted(C)); out = []
    for i, n in enumerate(N):
        haut = n[1] - 3; bas = N[i + 1][1] - 3 if i + 1 < len(N) else n[1] + 20; Z = sorted((w for w in M if haut <= w[1] < bas and w is not n), key=lambda w: (round((w[1] - n[1]) / 4), w[0])); col = lambda g, d: net(" ".join(w[4] for w in Z if g <= w[0] < d))
        out.append((n[4], col(xd - 4, xr - 4), col(xr - 4, a), col(a, b), col(b, c), col(c, 1e9)))
    return out


def tva(R, P):
    L = []
    for f, j in REG:
        c, b = lire(R, P, S + f); k = 0
        if b[:4] != b"%PDF":
            raise RuntimeError("registre absent : " + f)
        for p in pdf(b):
            r = page_tva(p); k += len(r); L += [(j, *x) for x in r if x[3]]
        print(f"[kn] registre {j} : {k} lignes", flush=True)
    return R.pd.DataFrame(L, columns=["vu", "vtin", "debut", "region", "nom", "enseigne", "adresse"])


def jours(R, P):
    c, b = lire(R, P, "https://www.sknird.com/wp-json/wp/v2/media?search=approved&per_page=100&_fields=source_url,date"); L = []
    for x in json.loads(b) if c == 200 else []:
        u = x["source_url"]; c, b = lire(R, P, u); k = len(L); T = []
        if b[:4] == b"%PDF":
            T = [r for p in pdf(b) for t in p.find_tables().tables for r in t.extract()]
        elif b[:2] == b"PK" and u.endswith("xlsx"):
            T = R.pd.read_excel(io.BytesIO(b), header=None, dtype=str).fillna("").values.tolist()
        h = None
        for r in T:
            r = [net(v) for v in r]; i = next((i for i, v in enumerate(r) if re.search(r"(?i)(?:registered|rigistered|taxpayer) ?(?:taxpayer)? ?names?", v)), None); h = i if i is not None else h
            if i is None and h is not None and h < len(r) and len(r[h]) > 3:
                L.append((x["date"][:10], r[h], r[h + 1] if h + 1 < len(r) else "", r[h + 2] if h + 2 < len(r) else ""))
        print(f"[kn] {u.rsplit('/', 1)[-1]} : {len(L) - k} lignes", flush=True)
    return R.pd.DataFrame(L, columns=["vu", "nom", "enseigne", "adresse"])


def base_kn(R, P):
    import hashlib
    d = tva(R, P).sort_values("vu", kind="stable"); J = jours(R, P).sort_values("vu", kind="stable"); O = []; pris = {}
    for v, g in d.groupby("vtin", sort=True):
        r = g.iloc[-1]; soc = bool(SOC.search(r["nom"])) and not (re.match(r"^[^,]+[,.] [A-Z]+(?: [A-Z.]+)?$", r["nom"]) and not DUR.search(r["nom"])); nom = r["nom"] if soc or len(cle(r["enseigne"])) < 4 else r["enseigne"]
        O.append({"numero": v if soc else "TVA-" + hashlib.sha1(v.encode()).hexdigest()[:10], "nom": nom, "statut": "autre", "date_debut": None, "x_tva_depuis": jour(r["debut"]), "x_enseigne": r["enseigne"] if soc and cle(r["enseigne"]) != cle(nom) else None, "x_region": {"ST. KITTS": "Saint-Christophe", "NEVIS": "Niévès"}.get(r["region"].upper()), "x_adresse": r["adresse"] or None, "x_vu_le": r["vu"], "individuelle": False if soc else None, "source": TVA}); pris[cle(r["nom"])] = pris[cle(nom)] = len(O) - 1
    for r in J.itertuples():
        k = cle(r.nom)
        if k in pris:
            O[pris[k]]["x_vu_le"] = max(r.vu, O[pris[k]]["x_vu_le"]); O[pris[k]]["statut"] = "actif" if r.vu >= "2025-01-01" else O[pris[k]]["statut"]
        elif len(DUR.findall(r.nom)) == 1 and len(r.nom) < 75 and len(re.sub(DUR, '', r.nom)) > 4:
            O.append({"numero": "N" + hashlib.sha1(k.encode()).hexdigest()[:10], "nom": r.nom, "statut": "actif" if r.vu >= "2025-01-01" else "autre", "x_enseigne": r.enseigne if cle(r.enseigne) != k else None, "x_adresse": r.adresse or None, "x_vu_le": r.vu, "individuelle": False, "source": JOURS}); pris[k] = len(O) - 1
    o = R.pd.DataFrame(O); a = o["x_adresse"].fillna("").str.upper(); o["ville"] = None
    for v in ("Basseterre", "Charlestown"):
        o.loc[a.str.contains(v.upper()), "ville"] = v
    o["pays"] = "kn"; o["id"] = "kn:" + o["numero"]; o["licence"] = OFF; return o.drop_duplicates("id")


def sonde(R):
    P = R.Poli(); o = base_kn(R, P); print(len(o), o["source"].value_counts().to_dict(), o["statut"].value_counts().to_dict(), o["individuelle"].value_counts(dropna=False).to_dict(), {c: int(o[c].notna().sum()) for c in o.columns})
    print(o[o["individuelle"].eq(False)].sample(30, random_state=1)[["numero", "nom", "x_enseigne", "x_tva_depuis", "ville", "x_adresse", "x_vu_le"]].to_string()); print(o[~o["individuelle"].eq(False)]["nom"].sample(40, random_state=1).map(lambda v: v[:30]).tolist()); print(o[o["source"].eq(JOURS)]["nom"].tolist()[:60]); print(o.loc[o["nom"].str.len().sort_values(ascending=False).index[:8], "nom"].tolist())


def recolte(R):
    P = R.Poli(); o = base_kn(R, P)
    if len(o) < 1200:
        raise RuntimeError("lecture incomplète")
    R.ecrire("kn", R.avec_ancienne("kn", o), {"source": TVA + " ; GLEIF", "licence": OFF, "lu_le": "2027-01-01", "partiel": True, "note": "registre de la TVA publié jusqu'en avril 2023, commerces agréés jusqu'en 2026, LEI ; le registre des sociétés n'est pas lu"})
