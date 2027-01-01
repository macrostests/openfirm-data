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
    import fitz
    d = fitz.open(stream=b, filetype="pdf")
    return len(d), "\n".join(d[i].get_text() for i in range(len(d)) if pages is None or i in pages)


def sonde(R):
    P = R.Poli()
    try:
        import fitz; print("fitz", fitz.__doc__)
    except ImportError as x:
        print(x)
    def doc(u, pages=(0, 1), n=1200):
        b = voir(P, u)
        if b[:4] == b"%PDF":
            try:
                k, t = pdf(b, pages); print("PAGES", k, len(t), t[:n])
            except Exception as x:
                print(type(x).__name__, x)
    b = voir(P, "https://ciregistry.ky/", 10)
    t = b.decode("utf-8", "replace")
    L = {re.sub(r"<[^>]+>|\s+", " ", a[1]).strip(): a[0] for a in re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t)}
    for k, u in L.items():
        if re.search(r"(?i)struck|strike|cancel|stat|privacy|public|online|disclaim|terms", k):
            voir(P, u, 1500, r"(?i)document|pdf|xls|csv|struck|strike|terms|ajax")
    voir(P, "https://www.ciregistry.ky/terms-of-use/", 1500)
    b = voir(P, "https://www.cima.ky/search-entities-cima", 10)
    t = b.decode("utf-8", "replace"); i = t.find("get_search_data"); print(t[max(0, i - 6000):i + 9000])
    voir(P, "https://www.cima.ky/disclaimer", 2500)
    for u in ("https://www.cima.ky/terms-of-use", "https://www.dci.gov.ky/disclaimer", "https://www.dci.gov.ky/sitemap"):
        voir(P, u, 2000, r"(?i)report|document|licen|term")
    for u in ("https://www.dci.gov.ky/licensing/trade-business-licence/reports", "https://www.dci.gov.ky/press/dci-publishes-list-of-t-b-licence-holders"):
        voir(P, u, 1500, r"(?i)report|document")
    doc("https://dci.gov.ky/documents/2020-04-08-23-08-52-TBL-2019.PDF")
    doc("https://www.dci.gov.ky/documents/2022-09-13-10-31-43-LCCL-August-2022.pdf")
    voir(P, "https://gazettes.cigarchives.gov.ky/home", 1500, r".")
    voir(P, "https://gov.ky/w/2026-gazette-11", 500, r"(?i)documents")
    voir(P, "https://gov.ky/terms", 1000)


