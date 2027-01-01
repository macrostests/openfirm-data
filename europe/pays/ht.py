"""Haïti : opérateurs économiques inscrits et bénéficiaires de marchés publiés par la Commission nationale des marchés publics. Le registre du commerce n'est pas lu (contrôle anti-robot)."""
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


C = "https://cnmp.gouv.ht/"


def ocr(b, n=4):
    import subprocess, shutil, os, tempfile
    if not shutil.which("tesseract"):
        subprocess.run("sudo apt-get update -qq && sudo apt-get install -y -qq tesseract-ocr tesseract-ocr-fra", shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    T = []
    for i, p in enumerate(pdf(b)):
        if i >= n:
            break
        f = tempfile.mktemp(suffix=".png"); p.get_pixmap(dpi=250).save(f); T.append(subprocess.run(["tesseract", f, "-", "-l", "fra", "--psm", "6"], capture_output=True, text=True).stdout); os.remove(f)
    return T


def sonde(R):
    P = R.Poli(); c, b = lire(R, P, C + "page/conditions-generales-d-utilisation"); t = texte(b)
    for i in range(1500, 16000, 1100):
        if t[i:]:
            print("CGU", t[i:i + 1100])
    for p in (1, 2, 20, 47):
        c, b = lire(R, P, C + f"acteurs/operateurs_economiques?page={p}"); print(re.findall(r'(?s)avis-card-title h5">\s*(.*?)\s*</h2>', b.decode("utf8", "replace")))
    for p in (1, 8, 20, 31):
        c, b = lire(R, P, C + f"list_beneficiaire?page={p}"); print(re.findall(r'(?s)company-name mt-3">\s*(.*?)\s*</h5>', b.decode("utf8", "replace")))
    for p in (1, 15, 35):
        c, b = lire(R, P, C + f"marches/marches-passes?page={p}"); print([x[0].rsplit("/", 1)[-1] for x in liens(C, b) if "/uploads/marches/" in x[0]])
    for f in ("1786286951_FAES.pdf", "1783017106_PNCS001.pdf", "1769708161_MICT_260129_013456.pdf", "1758722004_MTPTC_250901_031027.pdf", "1797525035_SEPTEMBRE_2026_March__s_valid__s_CNMP.pdf"):
        c, b = lire(R, P, C + "uploads/documents/" + f)
        for x in ocr(b, 2) if b[:4] == b"%PDF" else []:
            print("  ---", x[:1100].replace("\n", " // "))
