"""Îles Caïmans : liste FATCA de l'IRS, SEC (EDGAR), Companies House, CIMA. Fonctions communes aux territoires vg, bm, gi, tc."""
import io, json, re, zipfile


def voir(P, u, n=1500, liens=None, **k):
    try:
        c, e, b = P.lire(u, **k)
    except Exception as x:
        print("##", u[:200], type(x).__name__, str(x)[:200], flush=True); return b""
    print("##", u[:200], c, e.get("Content-Type"), e.get("Content-Length"), len(b), flush=True)
    if b[:4] not in (b"%PDF", b"PK\x03\x04"):
        t = b.decode("utf-8", "replace")
        print(re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", t)))[:n])
        if liens:
            print("LIENS", sorted(set(x for x in re.findall(r'(?:href|action|src)="([^"]+)"', t) if re.search(liens, x)))[:120])
    return b


def pdf(b, pages=None):
    try:
        import pymupdf
    except ImportError:
        import subprocess, sys
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pymupdf"], check=True, stdout=subprocess.DEVNULL); import pymupdf
    d = pymupdf.open(stream=b, filetype="pdf")
    return len(d), "\n".join(d[i].get_text() for i in range(len(d)) if pages is None or i in pages)


def texte(b):
    return re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", b.decode("utf-8", "replace"))))


def sonde(R):
    P = R.Poli()
    v = lambda *a, **k: voir(P, *a, **k)
    def doc(u, pages=(0, 1), n=1500):
        b = v(u)
        if b[:4] == b"%PDF":
            try:
                k, t = pdf(b, pages); print("PAGES", k, len(t), t[:n])
            except Exception as x:
                print(type(x).__name__, x)
        return b
    for u in ("companies-register/companies-struck/", "partnerships-register/partnership-struck-off/", "pending-company-strike-offs/"):
        b = v("https://www.ciregistry.ky/" + u, 0); h = b.decode("utf-8", "replace")
        for t in re.findall(r"(?s)<table.*?</table>", h):
            r = re.findall(r"(?s)<tr.*?</tr>", t); print("TABLE", t[:200], len(r), [re.sub(r"\s+", " ", re.sub("<[^>]+>", "|", x))[:200] for x in r[:3] + r[-2:]])
        print(re.findall(r'(?s)<input type="hidden"[^>]+>', h)[:12])
        t = texte(b); i = t.find("Companies Act"); print(len(t), t[1000:3500]); print(t[len(t) // 2:][:1200]); print(t[-1500:])
    for s in ("trade-business-licensing/reports", "local-companies-control-licensing/reports", "special-economic-zones/seza-reports", "liquor-music-and-dance-licensing/reports", "tobacco-licensing/reports"):
        b = v("https://www.dci.gov.ky/licensing/" + s, 0).decode("utf-8", "replace")
        L = re.findall(r'(?i)href="([^"]*documents/[^"]+)"', b); print(len(L), L[:60])
    print(texte(v("https://www.cima.ky/terms-of-use", 0))[3800:9000])
    print(texte(v("https://www.dci.gov.ky/sitemap", 0))[2000:3800])
    doc("https://dci.gov.ky/documents/2020-04-08-23-08-52-TBL-2019.PDF")
    doc("https://dci.gov.ky/documents/2019-06-12-07-42-21-Trade--Business-Licenses-Monthly-List---November-2018.PDF")
    doc("https://www.dci.gov.ky/documents/2022-09-13-10-31-43-LCCL-August-2022.pdf")
    b = doc("https://gov.ky/documents/35692/0/Ga262026.pdf/acbe2b10-ef71-8f09-42eb-9fc6ef6214fc?t=1797873416978", range(8), 9000)
    print(texte(v("https://gov.ky/web/gazettes", 0))[1500:5000])
    for u in ("https://gov.ky/web/gazettes/gazettes", "https://gov.ky/web/gazettes/extraordinary-gazettes", "https://gazettes.cigarchives.gov.ky/gazettes", "https://gazettes.cigarchives.gov.ky/extraordinary-gazettes"):
        v(u, 1500, r"(?i)/w/|documents|gazette|page=|cur=")
