"""Bahreïn : recherche de listes officielles d'entreprises."""
import json, re, subprocess, urllib.parse


def sonde(R):
    subprocess.run("which pdftotext || sudo apt-get install -y -qq poppler-utils", shell=True, stdout=subprocess.DEVNULL)
    P = R.Poli()
    T = lambda t: re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", t)))
    def voir(u, **k):
        try:
            c, e, b = P.lire(u, **k); t = b.decode("utf-8", "replace")
            print("##", u[:160], c, e.get("Content-Type"), len(b), b[:8], flush=True)
            return t
        except Exception as x:
            print("##", u[:160], type(x).__name__, str(x)[:160], flush=True)
    B = "https://www.tenderboard.gov.bh"
    for u in ("/Terms/", "/PrivacyPolicy/"):
        x = T(voir(B + u) or ""); i = x.find("The moderation") if u == "/Terms/" else 3000; print(x[max(i, 0):max(i, 0) + 4500]); print("   mots", [x[max(0, m.start() - 150):m.start() + 200] for m in re.finditer(r"(?i)commercial|reproduc|copyright|intellectual|permission|scrap|automat", x)][:8])
    t = voir(B + "/Tenders/OpenedBids/") or ""
    i = t.find("All Sections"); print([m.group(0)[:250] for m in re.finditer(r"<(?:form|input|button)\b[^>]*>", t)][:30])
    L = list(dict.fromkeys(re.findall(r'href="([^"#]*(?:Opened|Tender|Bid)[^"#]*)"', t))); print(len(L), L[-40:])
    for m in list(re.finditer(r"(?i)view detail|more details|page=|pagination", t))[:4]:
        print(repr(t[max(0, m.start() - 900):m.start() + 400]))
    D = [l for l in L if re.search(r"(?i)detail|\?|/\d+", l)]
    for l in D[:2] + D[-1:]:
        x = voir(urllib.parse.urljoin(B + "/Tenders/OpenedBids/", l.replace("&amp;", "&"))) or ""; i = x.find("<table"); print(T(x)[1200:4200]); print(x[i:i + 2500])
    h = voir(B + "/") or ""; print(re.findall(r'href="([^"]*(?:rchiv|Live|lan)[^"]*)"', h)[:10])
    for l in list(dict.fromkeys(re.findall(r'href="(/[^"]*rchiv[^"]*)"', h)))[:1]:
        x = voir(B + l) or ""; print(T(x)[1000:2500]); print(list(dict.fromkeys(re.findall(r'href="([^"#]+)"', x)))[-40:])
    t = voir(B + "/Tenders/AwardedTenders/") or ""; L = list(dict.fromkeys(re.findall(r'href="([^"]*Awarded/[^"]+)"', t)))
    for i in (0, 90):
        c, e, b = P.lire(B + urllib.parse.quote(L[i])); open("/tmp/a.pdf", "wb").write(b)
        for a in ([], ["-bbox-layout"], ["-raw"]):
            x = subprocess.run(["pdftotext", *a, "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace"); k = x.find("SAMHAAN"); k = k if k > 0 else 3000
            print("=====", i, a); print(x[max(0, k - 900):k + 1100])
