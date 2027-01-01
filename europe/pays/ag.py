"""Antigua-et-Barbuda : avis de la Gazette officielle (sociétés immatriculées, renouvelées, radiées, dissoutes). Le registre lui-même n'est pas lu."""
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


G = "http://gazette.laws.gov.ag"
GAZ = "Antigua-et-Barbuda, avis de la Gazette officielle (registre des sociétés et Financial Services Regulatory Commission)"
OFF = "publication officielle, aucune licence écrite"
SUF = re.compile(r"(?i)\b(?:ltd|limited|inc|incorporated|llc|corp|corporation|s\.a|plc|company|co)\b")


def net(v):
    return re.sub(r"\s+", " ", str(v or "")).strip()


def cle(v):
    return re.sub(r"LIMITED$", "LTD", re.sub(r"[^\w]", "", str(v or "").upper().replace("&", "AND")))


DJ = re.compile(r"\d{1,2}[/-](?:\d{1,2}|[A-Z][a-z]{2})[/-]\d{2,4}$"); DJ2 = re.compile(r"\b\d{1,2}/\d{1,2}/\d{4}\b")
FIN = re.compile(r"(?i)(?:\b(?:ltd|limited|inc|incorporated|llc|corp|corporation|plc|s\.? ?a|company|gmbh|foundation|association|organi[sz]ation)\b\.?\s*(?:\([^)]*\)?)?\W*)$")
VIDE = re.compile(r"(?i)\b(?:ltd|limited|inc|incorporated|llc|corp|corporation|company|co|services?|management|trust|shipping|holdings?|trading|international|antigua|and|the|group)\b|\W")
PRESTATAIRE = re.compile(r"(?i)nautical management|cmt corporate|fitzgerald management|corporate & trust services|bird law|richards (?:&|and) co|ait management|ward associates|anaheim|t/a ")


def bon(v):
    v = net(v); return bool(5 < len(v) < 95 and FIN.search(v) and len(re.findall(r"(?i)\b(?:ltd|limited)\b", v)) < 2 and len(VIDE.sub("", v)) >= 2 and not re.search(r"(?i)\b(?:section|pursuant|notice|act|policy|street|road)\b|p\.? ?o\.? box", v) and not PRESTATAIRE.search(v))


def nature(t):
    """Nature du dernier avis annoncé dans le texte qui précède le tableau."""
    V = [(m.start(), k) for k, x in (("intention", r"(?i)intent(?:ion)? to (?:strike|dissolve)"), ("radiée", r"(?i)(?:have|has) been struck|struck[- ]off compan|companies struck|struck from the register"), ("immatriculée", r"(?i)were incorporated|was incorporated|incorporated in the month"), ("renouvelée", r"(?i)renew"), ("rétablie", r"(?i)reinstat|restored"), ("dissoute", r"(?i)(?:have|has) been dissolved|were dissolved|voluntarily dissolved")) for m in re.finditer(x, t)]
    return max(V)[1] if V else None


def gazettes(R, P, T0=2700):
    import time
    V = []; t0 = time.time()
    for p in range(1, 15):
        try:
            c, _, b = P.lire(f"{G}/wp-json/wp/v2/media?per_page=100&page={p}&_fields=source_url,date")
        except R.Refus as x:
            print("[ag]", x); break
        if c != 200:
            break
        V += [(x["date"][:10], x["source_url"]) for x in json.loads(b)]
    V = [v for v in V if v[1].lower().endswith(".pdf")]; print(f"[ag] {len(V)} numéros", flush=True); L = []; H = collections.Counter(); n = 0; ex = {}
    for d, u in V:
        if time.time() - t0 > T0:
            break
        try:
            c, _, b = P.lire(urllib.parse.quote(u, safe=":/%"))
        except R.Refus as x:
            print("[ag] REFUS", x); break
        except Exception as x:
            print("[ag]", type(x).__name__); continue
        if b[:4] != b"%PDF":
            continue
        n += 1; m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?-([A-Z][a-z]+)-(20\d\d)", u); j = f"{m[3]}-{['', *'January February March April May June July August September October November December'.split()].index(m[2]):02d}-{int(m[1]):02d}" if m and m[2] in "January February March April May June July August September October November December".split() else d
        try:
            D = pdf(b); nat = None; h = None
            for p in D:
                t = p.get_text()
                if nat is None and not re.search(r"(?i)struck|strike|dissol|incorporat|renew|reinstat", t):
                    continue
                bas = 0; tables = p.find_tables().tables
                if re.search(r"(?i)abandoned property|lost polic|trade ?marks?\b|claims and objections|subject to levy|electoral|polling", t) and not re.search(r"(?i)struck|strike|dissol|incorporated|reinstat", t):
                    nat = None
                for tb in sorted(tables, key=lambda x: x.bbox[1]):
                    nat = nature(p.get_text("text", clip=(0, bas, p.rect.width, tb.bbox[1]))) or nat; bas = tb.bbox[3]
                    if nat:
                        for r in tb.extract():
                            r = [net(x) for x in r if net(x)]; i = next((i for i, x in enumerate(r) if bon(x)), None)
                            if i is not None and i <= 3 and re.match(r"\d{1,6}\b", r[0]):
                                q = " ".join(r[:i]); m = re.search(r"(?<!\S)(\d{1,4}/\d\d|\d{3,6})\+?$", q) if i > 1 or not re.search(r"\.$", q) else None; z = next((x for x in r[i + 1:] if DJ.match(x)), ""); L.append((j, nat, m[1] if m else "", r[i], z))
                nat = nat or nature(t)
                if nat:   # lignes de texte : « 12. 17161 NOM LTD. »
                    for l in p.get_text("text", sort=True).split("\n"):
                        for m in re.finditer(r"(?:^|\s{2,})\s*\d{1,5}\.?\s+(?:(\d{1,4}/\d\d|\d{3,6})\+?\s+)?([^\s|](?:(?!\s{2,}).)*?)(?=\s{2,}|\s*$)", l):
                            n_ = net(m[2])
                            if bon(n_):
                                z = DJ2.search(l[m.end():]); L.append((j, nat, m[1] or "", n_, z[0] if z else ""))
        except Exception as x:
            print("[ag] fichier illisible", type(x).__name__, str(x)[:60], flush=True)
    print(f"[ag] {n} numéros lus, {len(L)} lignes de société", flush=True); return R.pd.DataFrame(L, columns=["jour", "nature", "num", "nom", "date"]), H, ex


def jour(v, avis):
    """Date d'un avis : l'ordre jour/mois varie selon les années, on garde la lecture la plus proche avant la parution."""
    import datetime
    m = re.match(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})$", net(v)); C = []
    for a, b in ((m[1], m[2]), (m[2], m[1])) if m else ():
        try:
            x = datetime.date(int(m[3]), int(b), int(a)).isoformat()
        except ValueError:
            continue
        if x <= avis:
            C.append(x)
    return max(C) if C else None


def base_ag(R, d):
    import hashlib
    d = d.copy(); d["cle"] = d["nom"].map(cle); d = d[d["nature"].notna()].sort_values("jour", kind="stable"); O = []
    d = d[~(d["nature"].eq("renouvelée") & d["jour"].lt("2026-01-01")) & ~d["nom"].str.match(r"(?:[a-z]+ |\W)")]
    d["num"] = d["num"].where(d["num"].str.fullmatch(r"\d{4,5}|\d{1,4}/\d\d"), "")
    m = d["nature"].isin(["intention", "radiée"]) & d["jour"].between("2024-10-01", "2025-01-31") & ~d["num"].str.contains("/"); d.loc[m, "nature"] = "radiée, dissolution annoncée"   # listes de la FSRC : « struck prior to May 23rd, 2024, will be dissolved »
    parnum = d[d["num"].str.fullmatch(r"\d{4,6}")].groupby("num")["cle"].agg(lambda s: s.value_counts().index[0]).to_dict()   # une graphie par numéro
    d["cle"] = [parnum.get(n, k) for n, k in zip(d["num"], d["cle"])]
    for k, g in d.groupby("cle", sort=True):
        num = g["num"][g["num"].ne("")]; num = num.value_counts().index[0] if len(num) else None; e = g[g["nature"].ne("renouvelée")]; n = (e if len(e) else g).iloc[-1]; deb = [jour(x, j) for x, j in zip(g["date"][g["nature"].eq("immatriculée")], g["jour"][g["nature"].eq("immatriculée")])]; deb = [x for x in deb if x]
        st = {"radiée": "radie", "dissoute": "radie", "immatriculée": "actif", "rétablie": "actif", "renouvelée": "actif"}.get(n["nature"], "radie" if n["nature"].startswith("radiée") else "autre")
        O.append({"numero": num and (("IBC-" if "/" not in num else "LC-") + num) or "N" + hashlib.sha1(k.encode()).hexdigest()[:10], "numero_registre": num, "nom": g["nom"].iloc[-1], "statut": st, "date_debut": min(deb) if deb else None, "date_fin": (jour(n["date"], n["jour"]) or n["jour"]) if st == "radie" and "annoncée" not in n["nature"] else None, "x_avis": n["nature"], "x_date_avis": n["jour"]})
    o = R.pd.DataFrame(O); o["pays"] = "ag"; o["id"] = "ag:" + o["numero"]; o["source"] = GAZ; o["licence"] = OFF; o["individuelle"] = False
    return o.sort_values("x_date_avis", kind="stable").drop_duplicates("id", keep="last")


def sonde(R):
    P = R.Poli(); d, H, ex = gazettes(R, P); print(d.groupby([d["jour"].str[:7], d["nature"].fillna("?")]).size()[lambda s: s > 60].to_dict()); o = base_ag(R, d); print(len(d), len(o), o["statut"].value_counts().to_dict(), o["x_avis"].value_counts().to_dict(), {c: int(o[c].notna().sum()) for c in o.columns}, o["numero"].str.replace(r"\d", "9", regex=True).str[:9].value_counts().head(12).to_dict())
    for k, g in o.groupby("x_avis"):
        print(k, g.sample(min(25, len(g)), random_state=3)[["numero", "nom", "date_debut", "date_fin", "x_date_avis"]].values.tolist())
    print(sorted(o["nom"], key=len)[:60], sorted(o["nom"], key=len)[-15:])
    c, _, b = P.lire(f"{G}/wp-json/wp/v2/media?search=extraordinary&per_page=100&_fields=source_url,date"); U = [x["source_url"] for x in json.loads(b) if re.search(r"(?:November-2024|January-2025)", x["source_url"])]
    for u in U[:5]:
        D = pdf(P.lire(urllib.parse.quote(u, safe=":/%"))[2]); print(u[-60:], len(D), [re.sub(r"\s+", " ", D[i].get_text())[:900] for i in (2, 3) if i < len(D)])


def recolte(R):
    P = R.Poli(); d, H, ex = gazettes(R, P); o = base_ag(R, d); print(f"[ag] {len(o)} sociétés ; {o['x_avis'].value_counts().to_dict()}", flush=True)
    if len(o) < 12000:
        raise RuntimeError("lecture incomplète")
    R.ecrire("ag", R.avec_gleif("ag", R.avec_ancienne("ag", o)).drop_duplicates("id"), {"source": GAZ + " ; GLEIF", "licence": OFF, "lu_le": "2027-01-01", "partiel": True, "note": "sociétés citées dans les avis publiés de 2017 à 2026, et LEI ; le registre complet n'est pas lu"})
