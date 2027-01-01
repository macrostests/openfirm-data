"""Bahreïn : recherche de listes officielles d'entreprises."""
import json, re, subprocess, urllib.parse, urllib.request, urllib.error, time


def sonde(R):
    P = R.Poli()
    T = lambda t: re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", t)))
    def voir(u, n=0, lien=None, **k):
        try:
            c, e, b = P.lire(u, **k)
            if b[:4] == b"%PDF":
                open("/tmp/a.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")
                print("## PDF", u[:160], len(b), t.count("\f"), "pages", len(t)); print(t[:n]); return t
            t = b.decode("utf-8", "replace")
            print("##", u[:160], c, e.get("Content-Type"), len(b), (re.findall(r"(?is)<title[^>]*>(.*?)</title>", t) or [""])[0].strip()[:90], flush=True)
            if n:
                print("   ", T(t)[:n] if "<html" in t[:3000].lower() else t[:n])
            if lien:
                print("   liens", [q for q in dict.fromkeys(re.findall(r'(?:href|src|action)="([^"#]{2,200})"', t)) if re.search(lien, q)][:80])
                print("   tr", t.count("<tr"), "api", list(dict.fromkeys(re.findall(r"""["'](/?[\w/.:-]*(?:api|ajax|json|Get[A-Z]\w+|Handler)[\w/.?=&-]*)["']""", t)))[:25])
            return t
        except Exception as x:
            print("##", u[:160], type(x).__name__, str(x)[:160], flush=True)
    for h in ["www.data.gov.bh", "www.nbr.gov.bh", "www.nhra.bh", "www.cbb.gov.bh", "www.lmra.gov.bh", "www.moic.gov.bh", "www.rera.gov.bh", "www.tra.org.bh", "www.mlsd.gov.bh"]:
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://{h}/robots.txt", headers=R.UA), timeout=40) as r:
                print("robots", h, r.status, r.headers.get("Content-Type"), repr(r.read(500)))
        except Exception as x:
            print("robots", h, type(x).__name__, str(x)[:150], flush=True)
    for u in ["https://www.crpep.bh/licensees/" + k for k in ("bahraini-offices", "gcc-offices", "foreign-offices", "contractors", "statistics")]:
        voir(u, 1500, r"(?i)licens|page|api|\.js")
    voir("https://crpephrms.erpamthal.com/app/Upload/Website/Published%20Docs/List%20of%20Post%20Tensioning%20Companies.pdf", 800)
    for u in ["https://www.tenderboard.gov.bh/Tenders/AwardedTenders/", "https://www.tenderboard.gov.bh/Tenders/PrequalifiedVendors/"]:
        voir(u, 2500, r"(?i)tender|page|vendor|pdf|handler")
    for u in ["https://www.tenderboard.gov.bh/AR/Tenders/MediaHandler/ImageHandler/Pdf/prequlification/Prequalification%20Register%20Aug%202025.pdf", "https://www.tenderboard.gov.bh/AR/Tenders/MediaHandler/ImageHandler/Pdf/prequlification/Prequalification%20Register.pdf"]:
        voir(u, 2500)
    for u in ["https://www.bahrainchamber.bh/en/membership-dashboard2026", "https://www.bahrainchamber.bh/en/iga-open-data-data-by-location", "https://www.bahrainchamber.bh/en/official-gazette-of-bahrain", "https://www.bahrainchamber.bh/en/tender", "https://www.bahrainchamber.bh/sitemap.xml", "https://www.bahrainchamber.bh/en/international-chambers-directories"]:
        voir(u, 1500, r"(?i)data|direct|compan|member|gazet|api|pdf|xls|powerbi|iframe")
    voir("https://bahrainbusinessgate.bh/", 1500, r"(?i)compan|direct|list|categ|sitemap")
    voir("https://bahrainbusinessgate.bh/wp-json/wp/v2/types", 2500)
    voir("https://www.lloc.gov.bh/OfficialGazette", 800, r"(?i)OG|gazet")
    t = voir("https://www.lloc.gov.bh/OG/3904.pdf")
    if t:
        open("/tmp/g", "w").write(t)
        for m in list(re.finditer(r"القيد|شطب|W\.?L\.?L|ذ\.م\.م|CR", t))[:25]:
            print(m.start(), repr(t[max(0, m.start() - 150):m.start() + 200]))
    voir("https://bahrainbourse.com/en/Listed%20Securities/EquityMarket", 500, r"(?i)compan|secur")
    voir("https://www.btea.bh/en/licensing-requirements", 500, r"(?i)pdf|xls|list")
