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
                if not re.search(r"(?i)struck|strike|dissol|incorporat|renew|reinstat", t) and h is None:
                    nat = None; continue
                bas = 0; h_av = h; tables = p.find_tables().tables; h = None
                for tb in sorted(tables, key=lambda x: x.bbox[1]):
                    nat = nature(p.get_text("text", clip=(0, bas, p.rect.width, tb.bbox[1]))) or nat; bas = tb.bbox[3]; h = h or h_av
                    for r in tb.extract():
                        r = [net(x) for x in r]; s = " | ".join(x.upper() for x in r)
                        if "NAME" in s and re.search(r"IBC|COMPAN|CORPORATION|BUSINESS|DATE|NO", s) and not re.search(r"\d{4}", s):
                            k = [i for i, x in enumerate(r) if "NAME" in x.upper() and not re.search(r"(?i)service|provider|agent|manage", x)]; num = [i for i, x in enumerate(r) if re.search(r"(?i)IBC|(?:company|reg\w*|corporation) ?(?:no|num)", x) and "NAME" not in x.upper()]; dt = [i for i, x in enumerate(r) if "DATE" in x.upper()]
                            h = (k[0], num[0] if num else None, dt[0] if dt else None, len(r)) if k else None; H[s[:140]] += 1; continue
                        if h and h[0] < len(r) and len(r) == h[3] and len(r[h[0]]) > 3:
                            L.append((j, nat, r[h[1]] if h[1] is not None else "", r[h[0]], r[h[2]] if h[2] is not None else ""))
                        else:
                            a = (j[:4], nat, len(r)); ex.setdefault(a, []).append(r)
        except Exception as x:
            print("[ag] fichier illisible", type(x).__name__, str(x)[:60], flush=True)
    print(f"[ag] {n} numéros lus, {len(L)} lignes de société", flush=True); return R.pd.DataFrame(L, columns=["jour", "nature", "num", "nom", "date"]), H, ex


def sonde(R):
    P = R.Poli(); d, H, ex = gazettes(R, P); print(H.most_common(60)); print(d.groupby([d["jour"].str[:4], d["nature"].fillna("?")]).size().to_dict()); print("numéros", d["num"].str.replace(r"\d", "9", regex=True).value_counts().head(20).to_dict()); print("dates", d["date"].str.replace(r"\d", "9", regex=True).value_counts().head(12).to_dict(), "différents", d["nom"].map(cle).nunique())
    for k, g in d.groupby("nature", dropna=False):
        print(k, g.sample(min(12, len(g)), random_state=1).values.tolist())
    for k, v in sorted(ex.items(), key=lambda x: -len(x[1]))[:25]:
        print(k, len(v), v[:3])
