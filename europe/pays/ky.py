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


def sonde(R):
    P = R.Poli()
    for cc in ("ky", "vg", "bm", "gi", "tc"):
        try:
            print(cc, R.r2_json(f"{cc}/stats.json"))
        except Exception as x:
            print(cc, type(x).__name__, x)
    for u in ("https://apps.irs.gov/app/fatcaFfiList/data/FFIListFull.csv", "https://www.sec.gov/Archives/edgar/daily-index/bulkdata/submissions.zip"):
        voir(P, u, 600, maxi=3000)
    voir(P, "https://apps.irs.gov/app/fatcaFfiList/flu.jsf", 1500, r"(?i)csv|xml|zip|flu|ffi")
    b = voir(P, "https://download.companieshouse.gov.uk/en_output.html", 300, r"zip")
    voir(P, "https://ciregistry.ky/", 1500, r".")
    voir(P, "https://www.cima.ky/search-entities-cima", 2500, r"(?i)search|list|xls|csv|entit|regul")
    voir(P, "https://www.dci.gov.ky/", 800, r"(?i)licen|list|pdf|xls")
    voir(P, "https://www.gov.ky/gazettes", 1500, r"(?i)gazette|pdf")
    voir(P, "https://www.gov.bm/notice-type/striking?page=13", 3000, r"(?i)notice|page=")
    voir(P, "https://www.gov.bm/print/html/node/1237846", 3000)
    voir(P, "https://www.bma.bm/regulated-entities", 1500, r"(?i)list|regul|xls|csv|pdf")
    voir(P, "https://www.bvifsc.vg/regulated-entities", 2000, r"(?i)entit|list|xls|csv|page=")
    voir(P, "https://www.bvifsc.vg/search?page=1607", 1500, r"(?i)page=|pdf")
    voir(P, "https://eservices.gov.vg/gazette/", 1500, r".")
    for n in ("C0013", "C0015", "NEWS075", "FOC26"):
        voir(P, f"https://www.companieshouse.gi/publications/{n}.pdf", 100)
    voir(P, "https://companieshouse.gi/NewsSel1", 4000, r".")
    voir(P, "https://companieshouse.gi/COACTMiscSel", 3000, r".")
    voir(P, "https://www.fsc.gi/regulated-entities", 1500, r"(?i)regul|page|csv|entit")
    voir(P, "https://www.gibraltarlaws.gov.gi/gazette", 1500, r"(?i)gazette|pdf")
    for n in ("Registry-Notice-2-of-2023-November-16-2023-Website-003-20240516235535", "Registry-Notice-1-of-2024-20241106201808"):
        b = voir(P, f"https://www.tcifsc.tc/assets/documents/{n}.pdf", 100)
        try:
            import subprocess
            open("/tmp/a.pdf", "wb").write(b)
            t = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True, text=True).stdout
            print(len(t), t[:2500])
        except Exception as x:
            print(type(x).__name__, x)
    voir(P, "https://www.tcifsc.tc/", 800, r"(?i)pdf|list|regist|licen|notice")
