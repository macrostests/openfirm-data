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
    P = R.Poli()
    C = "https://cnmp.gouv.ht/"
    for u in ("list_beneficiaire", "marches/marches-passes", "documents/type/avis_attr_definitive", "marches/liste-noire", "actualites/journal-des-marches-publics"):
        c, b = lire(R, P, C + u); t = texte(b); i = t.find("Contact"); print("  ", len(t), t[1200:2600]); print([x for x in liens(C, b) if re.search(r"(?i)uploads|documents_|page=|\.pdf|benef", x[0])][:40])
    c, b = lire(R, P, C); print([x for x in liens(C, b)][20:112])
    voir(R, P, C + "public/marches/documents_beneficiaires/2025-06-18/marches-en-dessous-des-seuils-etat-durgence.pdf", (0, 1))
    voir(R, P, C + "uploads/documents/1785943063_Rapport_Annuel_2023_2024.pdf", (40, 60), 600)
    for u in ("https://adih.ht/members/", "https://www.mci.gouv.ht/"):
        c, b = lire(R, P, u); t = texte(b); print("  ", len(t), t[600:1800]); print([x for x in liens(u, b) if x[0].startswith("https")][20:110])
    wp(R, P, "https://conatel.gouv.ht", ["liste"])
