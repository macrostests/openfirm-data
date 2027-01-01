"""Andorre : Butlletí Oficial del Principat d'Andorra."""
import json, re, urllib.parse


def voir(R, P, u, n=1500, **k):
    try:
        c, e, b = P.lire(u, **k); t = b.decode("utf-8", "replace"); print(f"== {u} : {c} {e.get('Content-Type')} {len(b)}\n   {re.sub(r'\s+', ' ', t)[:n]}"); return t
    except Exception as x:
        print(f"== {u} : {type(x).__name__} {str(x)[:200]}"); return ""


def sonde(R):
    import subprocess, shutil
    P = R.Poli(); D = "https://documents.bopa.ad/bopa-documents/"
    if not shutil.which("pdftotext"):
        subprocess.run("sudo apt-get install -y -q poppler-utils", shell=True, capture_output=True)
    for a, n in ((38, 155), (38, 149), (30, 50), (20, 50), (5, 10)):
        u = f"{D}sumaris/{a:03d}/{a:03d}{n:03d}.pdf"; c, e, b = P.lire(u); print("==", u, c, e.get("Content-Type"), len(b))
        if c == 200:
            open("/tmp/s.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/s.pdf", "-"], capture_output=True, text=True).stdout
            print(len(t), t[:2500]); print("SOC", [t[max(0, m.start() - 150):m.start() + 250] for m in re.finditer(r"(?i)societat", t)][:12])
            try:
                import pypdf
            except ImportError:
                subprocess.run("pip install -q pypdf", shell=True)
                import pypdf
            L = [str(x.get_object().get("/A", {}).get("/URI")) for p in pypdf.PdfReader("/tmp/s.pdf").pages for x in (p.get("/Annots") or [])]; print("LIENS", len(L), L[:8])
