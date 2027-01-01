"""Bahreïn : recherche de listes officielles d'entreprises."""
import json, re, subprocess, urllib.parse


def sonde(R):
    P = R.Poli()
    T = lambda t: re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", t)))
    def voir(u, n=0, saut=0, **k):
        try:
            c, e, b = P.lire(u, **k); t = b.decode("utf-8", "replace")
            print("##", u[:160], c, e.get("Content-Type"), len(b), (re.findall(r"(?is)<title[^>]*>(.*?)</title>", t) or [""])[0].strip()[:90], flush=True)
            if n:
                print("   ", T(t)[saut:saut + n] if "<html" in t[:3000].lower() else t[saut:saut + n])
            return t
        except Exception as x:
            print("##", u[:160], type(x).__name__, str(x)[:160], flush=True)
    t = voir("https://www.data.gov.bh/sitemap.xml") or ""; J = sorted(set(re.findall(r"explore/dataset/([^/<]+)", t))); print(len(J))
    for i in range(0, len(J), 25):
        print(" ".join(J[i:i + 25]))
    t = voir("https://www.bahrainchamber.bh/en/businesses-search") or ""
    print(T(t)[1300:4500])
    i = t.find("businesses-search"); print(len(t)); print([m.group(0)[:300] for m in re.finditer(r"<(?:form|input|select)\b[^>]*>", t)][:40])
    for s in re.findall(r"(?s)<script[^>]*>(.*?)</script>", t):
        if re.search(r"(?i)ajax|fetch\(", s):
            print("SCRIPT", s[:3000])
    print([s for s in re.findall(r'src="([^"]+\.js[^"]*)"', t)])
    t = voir("https://www.crpep.bh/licensees/contractors") or ""
    i = t.find("application/json"); S = t[i:]
    print("etat cles", [(m.group(0)) for m in re.finditer(r'"(?:https?:|/|G\.|POST|GET)[^"]{3,150}"', S)][:60]); print(S[-3500:])
    F = list(dict.fromkeys(re.findall(r'(?:src|href)="((?:main|chunk)-[^"]+\.js)"', t)))
    for f in F:
        j = voir("https://www.crpep.bh/" + f) or ""
        for m in re.finditer(r"apiUrl|(?i:licensees?/|pageSize|perPage)", j):
            print("   ", f, repr(j[max(0, m.start() - 160):m.start() + 260]))
    voir("https://www.crpep.bh/robots.txt", 600); voir("https://www.crpep.bh/terms", 3000, 900)
    voir("https://crpepapi.erpamthal.com/", 300)
