"""Soudan : sources officielles publiées."""
import os, re, importlib.util


def _td():
    s = importlib.util.spec_from_file_location("pays_td_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "td.py")); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def corps(b, motif=None, n=3000):   # texte utile d'une page, après le menu
    x = re.sub(r"(?s)<(script|style|nav|header|footer)\b.*?</\1>", " ", b.decode("utf-8", "replace"))
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", x)); t = re.sub(r"[| ]*\|[| ]*", " | ", t); i = t.rfind(motif) if motif else 0
    return len(t), t[max(i, 0):max(i, 0) + n]


def sonde(R):
    T = _td(); P = R.Poli(); v = lambda *a: T.voir(R, P, *a)
    import subprocess, collections
    for i in (153, 134, 127, 18, 19, 20):
        try:
            c, e, b = P.lire(f"https://moj.gov.sd/files/download/{i}", timeout=300)
        except Exception as x:
            print("ERR", i, str(x)[:120]); continue
        print("==", i, c, len(b), e.get("Content-Type"), e.get("Content-Disposition"), b[:8])
        if b[:4] == b"%PDF":
            t = R._pdf_texte(b); open("/tmp/x.pdf", "wb").write(b); print("pages", t.count("\f"), "car", len(t), "شركة", t.count("شركة"), "ltd", len(re.findall(r"(?i)\bltd|limited", t)))
            print(t[2000:4500]); print("...", t[len(t) // 2:len(t) // 2 + 2000])
            print(subprocess.run(["pdfimages", "-list", "/tmp/x.pdf"], capture_output=True, text=True).stdout[:600])
    for u in ("content/authorized-exchange-bureaus", "content/operating-banks-sudan", "commercial-bank-locator"):
        b = v("https://cbos.gov.sd/en/" + u, 50, 10, "page=|upload|files"); x = b.decode("utf8", "replace"); print(x.count("<tr"), x.count("views-row")); i = x.find("<table"); print(corps(b[i if i > 0 else 0:] if i > 0 else b, None, 3000)); print(corps(b, "Operating Banks", 2500))
