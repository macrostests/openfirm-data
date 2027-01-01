# Mariannes du Nord : annuaire public du registre des sociétés (portail de dépôt du registraire) ; listes officielles et fédérales à défaut


def sonde(R):
    import re, json, urllib.parse
    P = R.Poli(); B = "https://efs.registrar.cnmi.gov"
    def lire(u, **k):
        try:
            c, e, b = P.lire(u, timeout=90, **k); print("##", u[:150], "|", c, e.get("Content-Type"), len(b)); return b.decode("utf8", "replace")
        except Exception as x:
            print("##", u[:150], "|", type(x).__name__, str(x)[:150]); return ""
    txt = lambda t: re.sub(r"<[^>]+>|\s+", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", t))
    def dit(t, n=6000):
        t = re.sub(r" +", " ", t)[:n]
        for i in range(0, len(t), 1000): print("|", t[i:i + 1000])
    dit(lire(B + "/robots.txt"), 2000)
    h = lire("https://registrar.cnmi.gov/terms-and-conditions/"); i = txt(h); dit(i[i.find("Effective Date"):], 4000)
    h = lire("https://registrar.cnmi.gov/acceptable-use-policy/"); i = txt(h); dit(i[i.find("Users of the"):], 2000)
    for p in ("/directory", "/about", "/privacy", "/guides"):
        h = lire(B + p); dit(txt(h), 3000); print(sorted(set(re.findall(r'href="(/[^"]+)"', h)))[:60])
    h = lire(B + "/directory"); J = sorted(set(re.findall(r'["\'](/assets/[\w.-]+\.js)["\']', h))); print(J); vu = set()
    f = list(J)
    while f and len(vu) < 14:
        x = f.pop(0)
        if x in vu: continue
        vu.add(x); s = lire(B + x)
        for y in re.findall(r'["\'](?:\./|/?assets/)([\w.-]+\.js)["\']', s):
            if re.search(r"direct|busin|search|base44|api|client|entit", y, re.I) and "/assets/" + y not in vu: f.append("/assets/" + y)
        print("  morceaux", sorted(set(re.findall(r'["\'](?:\./|/?assets/)([\w.-]+\.js)["\']', s)))[:150])
        for m in re.finditer(r"functions\.invoke|entities\.\w+|\.invoke\(|/functions/|/entities/|appId|serverUrl", s):
            print("  >", s[max(0, m.start() - 60):m.end() + 160].replace("\n", " "))
    G = "https://docs.google.com/spreadsheets/d/1iao2f6VO7QVK9jnamU4_ZoIMwzfe87bCvsBDCXLsI38"
    for u in (G + "/export?format=csv", G + "/gviz/tq?tqx=out:csv", G + "/htmlview"):
        print(R.permis(u), lire(u)[:1500])
    h = lire("https://data.sba.gov/dataset/7a-504-foia"); print(re.findall(r'href="([^"]+\.(?:csv|xlsx|zip))"', h))
    h = lire("https://data.sba.gov/dataset/sbg-foia"); print(re.findall(r'href="([^"]+\.(?:csv|xlsx|zip))"', h))
