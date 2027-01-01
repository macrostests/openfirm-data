"""Grenade : avis de la Gazette officielle (sociétés radiées) et marchés publics attribués. Le registre lui-même n'est pas lu."""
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


SUF = re.compile(r"(?i)\b(?:ltd|limited|inc|incorporated|llc|corp|corporation)\b")
G = "https://gazettes.gov.gd/index.php/publications"


def numeros(R, P):
    V = {}
    for a in range(2015, 2028):
        s = 0
        while True:
            c, b = lire(R, P, f"{G}/{a}" + (f"?start={s}" if s else "")); n = len(V); V.update({x[0]: a for x in liens(G, b) if "viewdocument" in x[0]})
            if c != 200 or len(V) == n or s > 200:
                break
            s += len(V) - n
    return V


def sonde(R):
    import contextlib
    P = R.Poli(); u = "https://procurement.gov.gd/contract-award/"; c, b = lire(R, P, u); s = b.decode("utf8", "replace")
    for m in list(re.finditer(r"(?i)pagination|page-numbers|load[- ]?more|next", s))[:6]:
        print("page", re.sub(r"\s+", " ", s[m.start() - 150:m.start() + 350]))
    print(len(re.findall('notice-title">', s)), re.findall(r"<form[^>]*>", s)[:4], re.findall(r'<(?:input|select)[^>]+name="[^"]+"', s)[:12])
    for v in ("https://procurement.gov.gd/wp-json/wp/v2/types", "https://procurement.gov.gd/robots.txt"):
        c, b = lire(R, P, v); print(re.findall(r'"rest_base":"([^"]+)"', b.decode("utf8", "replace")) or b[:600])
    with contextlib.redirect_stdout(io.StringIO()):
        V = numeros(R, P)
    k = 0
    for u, a in V.items():
        try:
            c, e, b = P.lire(u)
        except R.Refus as x:
            print("REFUS", x); break
        except Exception as x:
            continue
        if b[:4] != b"%PDF":
            continue
        try:
            t = re.sub(r"\s+", " ", "\n".join(p.get_text() for p in pdf(b)))
        except Exception:
            continue
        for m in re.finditer(r"(?i)(?:have|has) been struck off|will be struck off|be struck off the|company number|register of international companies", t):
            if k < 45 and (m.start() > (fin := locals().get("fin", 0) if locals().get("fu") == u else 0)):
                print(a, "|", t[max(0, m.start() - 100):m.start() + 700]); fin = m.start() + 900; fu = u; k += 1
