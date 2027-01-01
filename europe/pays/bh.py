"""Bahreïn : recherche de listes officielles d'entreprises."""
import json, re, subprocess, urllib.parse


def sonde(R):
    subprocess.run("which pdftotext || sudo apt-get install -y -qq poppler-utils", shell=True, stdout=subprocess.DEVNULL)
    P = R.Poli()
    T = lambda t: re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", t)))
    def voir(u, n=0, saut=0, **k):
        try:
            c, e, b = P.lire(u, **k)
            if b[:4] == b"%PDF":
                open("/tmp/a.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")
                print("## PDF", u[:160], len(b), t.count("\f"), "pages", len(t)); print(t[saut:saut + n]); return t
            t = b.decode("utf-8", "replace")
            print("##", u[:160], c, e.get("Content-Type"), len(b), (re.findall(r"(?is)<title[^>]*>(.*?)</title>", t) or [""])[0].strip()[:90], flush=True)
            if n:
                print("   ", T(t)[saut:saut + n] if "<html" in t[:3000].lower() else t[saut:saut + n])
            return t
        except Exception as x:
            print("##", u[:160], type(x).__name__, str(x)[:160], flush=True)
    t = voir("https://www.crpep.bh/licensees/contractors?page=2&perPage=100") or ""
    i = t.find("<tr", t.find("<tr") + 5); print(t[i:i + 2500]); print(T(t)[900:1300])
    print("pagination", re.findall(r'<a[^>]*(?:page=|aria-label="[^"]*[Pp]age)[^>]*>', t)[:8])
    i = t.find("application/json"); print("etat", len(t) - i, t[i:i + 2500])
    for u in re.findall(r'src="(main-[^"]+\.js)"', t):
        voir("https://www.crpep.bh/" + u)
    t = voir("https://www.crpep.bh/env.js", 600)
    t = voir("https://www.crpep.bh/licensees/contractors/c-2012") or ""; print(T(t)[700:2200])
    for u in ["https://www.tenderboard.gov.bh/Tenders/PrequalifiedVendors/MediaHandler/ImageHandler/Pdf/prequlification/Prequalification%20Register.pdf", "https://www.tenderboard.gov.bh/MediaHandler/ImageHandler/Pdf/Awarded/Awarded%20Tenders%20Oct%202026.pdf"]:
        voir(u, 3000)
    t = voir("https://www.tenderboard.gov.bh/Tenders/AwardedTenders/") or ""
    L = list(dict.fromkeys(re.findall(r'href="([^"]*Awarded/[^"]+)"', t))); print(len(L), "rapports", L[-10:])
    t = voir("https://www.bahrainchamber.bh/en/member-portal") or ""
    for m in re.finditer(r"(?i)member directory|dashboard", t):
        print(repr(t[max(0, m.start() - 400):m.start() + 60]))
    t = voir("https://www.lloc.gov.bh/OG/3904.pdf")
    if t:
        for m in list(re.finditer(r"القيد|شطب|W\.?L\.?L|ذ\.م\.م", t))[::12][:25]:
            print(m.start(), repr(t[max(0, m.start() - 200):m.start() + 250]))
    t = voir("https://www.data.gov.bh/explore/?sort=title") or ""; print(T(t)[:1500])
    for q in ["company", "commercial+registration", "establishments", "license"]:
        t = voir("https://www.data.gov.bh/explore/?q=" + q) or ""; print(list(dict.fromkeys(re.findall(r"/explore/dataset/([\w.-]+)", t)))[:60])
    t = voir("https://www.data.gov.bh/sitemap.xml", 500) or ""; print(len(re.findall("<loc>", t)), re.findall(r"<loc>([^<]+)", t)[:400])
