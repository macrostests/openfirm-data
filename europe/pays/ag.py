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


def sonde(R):
    import time
    P = R.Poli(); V = []; t0 = time.time()
    for p in range(1, 11):
        c, b = lire(R, P, f"{G}/wp-json/wp/v2/media?per_page=100&page={p}&_fields=source_url,date"); V += [(x["date"][:10], x["source_url"]) for x in json.loads(b)] if c == 200 else []
    V = [v for v in V if v[1].lower().endswith(".pdf")]; print(len(V), collections.Counter(d[:4] for d, _ in V)); k = 0; vu = 0
    for d, u in V:
        if time.time() - t0 > 900:
            break
        try:
            c, e, b = P.lire(urllib.parse.quote(u, safe=":/%"))
        except R.Refus as x:
            print("REFUS", x); break
        except Exception as x:
            print(type(x).__name__, u[-50:]); continue
        if b[:4] != b"%PDF":
            continue
        vu += 1; D = pdf(b); T = [p.get_text("text", sort=True) for p in D]; s = re.sub(r"\s+", " ", " ".join(T[:2]))
        for m in re.finditer(r"(?i)[^|_]{0,40}(?:strike|struck|dissol|international business corp|restor)[^|_]{0,60}", s):
            print(d, len(D), u[-60:], "|", m[0])
        for i, x in enumerate(T[2:], 2):
            if re.search(r"(?i)strike|struck", x) and k < 14:
                print("   p", i, re.sub(r"[ \t]{3,}", " | ", x)[:1500].replace("\n", " // ")); k += 1
    print("lus", vu, "sur", len(V), "dernier", d)
