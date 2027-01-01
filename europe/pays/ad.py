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
    import collections, io
    outils(); import pypdf
    P = R.Poli(); C = collections.Counter(); ex = {}
    for a, N in ((38, range(120, 156)), (37, (20, 60, 100, 140)), (36, (5, 30, 60, 90)), (34, (20, 60, 100)), (31, (10, 40, 70)), (28, (10, 30, 50)), (26, (20, 40))):
        for n in N:
            c, e, b = P.lire(f"{D}sumaris/{a:03d}/{a:03d}{n:03d}.pdf")
            if c != 200:
                continue
            t = re.sub(r"-\n\s*", "", texte(b)); t = re.sub(r"\n(?!\s*(?:»|[A-Z][\w’' ,·-]{2,60}\n))", " ", t); sec = ""
            for l in t.split("\n"):
                l = l.strip()
                if not l.startswith("»"):
                    sec = l[:50]; continue
                if re.search(r"(?i)societats|comer[çc]|empres|inversi|mercantil|liquidaci|dissol|contribuent|obligats tributaris|radiaci|baixa|marca|establiment", sec + l) and not re.search(r"(?i)sentència|aute al|provid[èe]ncia|plec de c|licitaci|concurs ", l):
                    k = re.sub(r"\d+", "9", l)[:130]; C[(sec, k)] += 1; ex[(sec, k)] = f"{a}{n}"
    for k, v in C.most_common(120):
        print(v, ex[k], k)
    c, e, b = P.lire(D + "sumaris/038/038149.pdf"); r = pypdf.PdfReader(io.BytesIO(b)); print(len(r.pages))
    L = sorted({str(x.get_object().get("/A", {}).get("/URI")).split("doc=")[-1] for p in r.pages for x in (p.get("/Annots") or [])}); G = [x for x in L if x.startswith("GR_2026_12_11")]; print(len(L), G[:60])
    for g in G[:1]:
        for u in (f"038149/pdf/{g}.pdf", f"xml/038149/{g}.xml", f"038149/xml/{g}.xml", f"038149/html/{g}.html"):
            c, e, b = P.lire(D + u); print(u, c, e.get("Content-Type"), len(b), b[:1500] if b"<" in b[:5] else "")
