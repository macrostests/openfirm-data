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


def sonde(R):
    P = R.Poli(); G = "http://gazette.laws.gov.ag"
    for q in ("gazette", "struck", "compan"):
        c, b = lire(R, P, f"{G}/wp-json/wp/v2/media?search={q}&per_page=100&_fields=source_url,date")
        if c == 200:
            J = json.loads(b); print(q, len(J), [x["source_url"][-80:] for x in J][:8])
        else:
            break
    c, e, b = P.lire(f"{G}/wp-json/wp/v2/media?per_page=100&_fields=source_url,date"); print(c, e.get("X-WP-Total"), e.get("X-WP-TotalPages"))
    c, b = lire(R, P, G + "/"); L = [x for x in liens(G, b)]; print(L); k = 0
    for u, _ in L:
        if ".pdf" in u and k < 5:
            T = voir(R, P, u, (0,), 1300) or []; k += 1
            for t in T:
                for m in list(re.finditer(r"(?i)struck off|companies act|incorporated|vat|ABST", t))[:2]:
                    print("   >>", re.sub(r"\s+", " ", t[max(0, m.start() - 200):m.end() + 300]))
    for u in ("https://cip.gov.ag/how-to-apply/licensed-agents/",):
        c, b = lire(R, P, u); s = b.decode("utf8", "replace"); i = s.find("<table"); print(s.count("<tr"), re.sub(r"\s+", " ", s[i:i + 1200]))
    c, b = lire(R, P, "https://abipco.gov.ag/wp-content/uploads/2025/03/No.-79-Official-Gazette-26th-December-2024-1.pdf"); print(pdf(b)[32].get_text("text", sort=True)[:3000], len(pdf(b)[32].get_images()))
    c, b = lire(R, P, "https://abipco.gov.ag/statistics/"); print(texte(b)[1900:5300])
