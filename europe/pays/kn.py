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
    """Lignes d'une page du registre : les colonnes commencent aux mots de l'en-tête, une ligne commence par un numéro."""
    M = [w[:5] for w in p.get_text("words")]; h = next((w for w in M if w[4] == "VTIN"), None)
    if not h:
        return []
    T = {w[4]: w for w in M if abs(w[1] - h[1]) < 9 and w[4] in ("EFFECTIVE", "REGION", "REGISTERED", "TRADE", "ADDRESS")}
    N = sorted((w for w in M if re.fullmatch(r"\d{6,10}", w[4]) and w[0] < T["EFFECTIVE"][0] and w[1] > h[1]), key=lambda w: w[1]); out = []
    for i, n in enumerate(N):
        bas = N[i + 1][1] - 2 if i + 1 < len(N) else n[1] + 22; out.append((n[4], [w for w in M if n[1] - 2.5 <= w[1] < bas and w is not n]))
    return out


def tva(R, P):
    L = []
    for f, j in REG:
        c, b = lire(R, P, S + f); k = 0
        if b[:4] != b"%PDF":
            raise RuntimeError("registre absent : " + f)
        for p in pdf(b):
            for t in p.find_tables().tables:
                for r in t.extract():
                    r = [net(x) for x in r if x is not None]
                    if len(r) >= 6 and re.fullmatch(r"\d{6,10}", r[0]):
                        L.append((j, *r[:5], " ".join(r[5:]))); k += 1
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
        elif DUR.search(r.nom):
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
