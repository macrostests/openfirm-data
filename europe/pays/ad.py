"""Andorre : Butlletí Oficial del Principat d'Andorra."""
import json, re, urllib.parse


def voir(R, P, u, n=1500, **k):
    try:
        c, e, b = P.lire(u, **k); t = b.decode("utf-8", "replace"); print(f"== {u} : {c} {e.get('Content-Type')} {len(b)}\n   {re.sub(r'\s+', ' ', t)[:n]}"); return t
    except Exception as x:
        print(f"== {u} : {type(x).__name__} {str(x)[:200]}"); return ""


D = "https://documents.bopa.ad/bopa-documents/"


def outils():
    import shutil, subprocess
    if not shutil.which("pdftotext"):
        subprocess.run("sudo apt-get install -y -q poppler-utils", shell=True, capture_output=True)
    try:
        import pypdf
    except ImportError:
        subprocess.run("pip install -q pypdf", shell=True, capture_output=True)


def texte(b, mode="-raw"):
    import subprocess
    open("/tmp/s.pdf", "wb").write(b); return subprocess.run(["pdftotext", mode, "/tmp/s.pdf", "-"], capture_output=True, text=True).stdout


def sonde(R):
    import io
    outils(); import pypdf
    P = R.Poli(); vu = 0
    for a, n in ((38, 149), (38, 145), (38, 155), (36, 30), (30, 50), (28, 30), (27, 20), (26, 40)):
        c, e, b = P.lire(f"{D}sumaris/{a:03d}/{a:03d}{n:03d}.pdf")
        if c != 200:
            print(a, n, c); continue
        L = []
        for p in pypdf.PdfReader(io.BytesIO(b)).pages:
            for x in (p.get("/Annots") or []):
                u = str(x.get_object().get("/A", {}).get("/URI")); g = re.search(r"(?:doc=|Pagines/)([\w\-%]+)", u)
                if g and g.group(1) not in L:
                    L.append(g.group(1))
        t = texte(b); print("==", a, n, len(L), "docs ;", sorted({x.split("_")[0][:6] for x in L})); k = 0
        for g in L:
            if k > 45:
                break
            u = f"{D}{a:03d}{n:03d}/html/{g}.html"; c, e, b = P.lire(u); k += 1
            if c != 200:
                print("  html", g, c); k += 10; continue
            x = b.decode("utf-8", "replace"); T = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x)); N = re.findall(r"\b(?:SLU|SL|SAU|SA|S\.L\.U?\.?|S\.A\.U?\.?)\b", T)
            if re.search(r"(?i)liquidació\b.*societats|relació d.empreses|beneficiàri|avals", T[:700]) or len(N) > 12:
                print("  --", g, len(T), "noms", len(N), T[:300])
                if vu < 5:
                    vu += 1; j = x.find("SL"); print("     BRUT", re.sub(r"\s+", " ", x[max(0, j - 900):j + 900]))
