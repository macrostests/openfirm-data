"""Éthiopie : sources officielles publiques d'entreprises."""
import re, json, urllib.parse


def forme(R, u, c, e, b, liens=45):
    t = b.decode("utf-8", "replace"); ty = (e.get("Content-Type") or "")[:40]
    print(f"\n[et] {u} : HTTP {c} {ty} {len(b)} o ; captcha={'captcha' in t.lower()}", flush=True)
    if "html" in ty:
        ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t); print("   titre", ti and ti.group(1).strip()[:100], "; tableaux", t.count("<table"), "lignes", t.count("<tr"))
        L = sorted(set(re.findall(r'(?:href|src)=["\']([^"\'#]+)', t)))
        F = [x for x in L if re.search(r"(?i)\.(xlsx?|csv|zip|pdf|js)(\?|$)", x)]; print("   fichiers", [x[-110:] for x in F][:liens]); print("   liens", [x[:90] for x in L if x not in F and not re.search(r"(?i)\.(css|png|jpg|svg|ico|webp|woff2?)|fonts\.|facebook|twitter|mailto|tel:", x)][:liens])
    elif "json" in ty:
        try:
            j = json.loads(t); print("   json", type(j).__name__, list(j)[:20] if isinstance(j, dict) else (len(j), list(j[0])[:30] if j and isinstance(j[0], dict) else ""))
        except Exception as x:
            print("   json illisible", type(x).__name__)
    else:
        print("   début", R.masque(t[:60]))


def essai(R, P, U, **k):
    for u in U:
        try:
            c, e, b = P.lire(u, timeout=45, maxi=3000000); forme(R, u, c, e, b, **k)
        except Exception as x:
            print(f"[et] {u} : {type(x).__name__} {str(x)[:160]}", flush=True)


def texte(P, u, **k):
    try:
        c, e, b = P.lire(u, timeout=90, **k); return c, b.decode("utf-8", "replace")
    except Exception as x:
        print(f"[et] {u} : {type(x).__name__} {str(x)[:120]}", flush=True); return 0, ""


def pdf(P, u):
    import subprocess
    c, e, b = P.lire(urllib.parse.quote(u, safe=":/%?=&"), timeout=300); open("/tmp/a.pdf", "wb").write(b)
    t = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace"); i = subprocess.run(["pdfinfo", "/tmp/a.pdf"], capture_output=True).stdout.decode("utf-8", "replace")
    print(f"\n[et] {urllib.parse.unquote(u)[-80:]} : HTTP {c} {len(b)} o ; pages {re.findall(r'Pages: +([0-9]+)', i)} ; texte {len(t)}", flush=True)
    return t


masq = lambda l: re.sub(r"[^\W\d_]", "a", re.sub(r"\d", "9", l))


def sonde(R):
    import subprocess
    P = R.Poli()
    subprocess.run("sudo apt-get -qq update && sudo apt-get -qq install -y poppler-utils", shell=True, capture_output=True)
    c, y = texte(P, "https://production.egp.gov.et/egp/65-es2015." + re.findall(r'65:"([0-9a-f]+)"', texte(P, "https://production.egp.gov.et/egp/runtime-es2015.7ecf3c750cfb5a377187.js")[1])[0] + ".js")
    for m in list(re.finditer(r"getEncrypt\w*\(\)\{|secretCode=|getCounter\(\)\{|current-server-time", y))[:9]:
        print("   >", re.sub(r"\s+", " ", y[max(0, m.start() - 150):m.end() + 450]), flush=True)
    G = {}
    for p in (1, 2):
        c, t = texte(P, f"https://www.eca.gov.et/wp-json/wp/v2/media?per_page=100&page={p}&_fields=source_url,mime_type,date")
        if c != 200 or t[:1] != "[":
            break
        for x in json.loads(t):
            if "image" not in x["mime_type"]:
                G[x["source_url"]] = x["date"][:10]
    print("[et] ECA médias", [(urllib.parse.unquote(x).split("/")[-1][:75], d) for x, d in G.items()])
    for u in G:
        if re.search(r"(?i)contractor|consultant|system-report|web-report|" + urllib.parse.quote("ምዝገባ") + "|ምዝገባ", u):
            try:
                t = pdf(P, u); L = [l for l in t.split("\n") if l.strip()]; print("   lignes", len(L), "entêtes", L[:3] if not re.search(r"\d{6}", " ".join(L[:3])) else "")
                for l in L[3:13] + L[len(L) // 2:len(L) // 2 + 6]:
                    print("     ", masq(l)[:230])
            except Exception as x:
                print(u[-60:], type(x).__name__, str(x)[:120])
    for f in ("2024/03/Lists-of-CSOs-for-verification-of-existance.pdf", "2026/01/Lists-of-Non-Profit-Organizations-NPOs.pdf", "2026/02/List-of-Foreign-Civil-Society-Organizations-registered-in-ACSO.pdf", "2026/10/List-of-organizations-closed-because-of-re-registeration.pdf"):
        try:
            t = pdf(P, "https://acso.gov.et/wp-content/uploads/" + f); L = [l for l in t.split("\n") if l.strip()]; print("   lignes", len(L))
            for l in L[:14]:
                print("     ", masq(l)[:200])
        except Exception as x:
            print(f, type(x).__name__, str(x)[:120])
    essai(R, P, ["https://mfr.moh.gov.et/", "https://mfrv2.moh.gov.et/", "https://api.eris.efda.gov.et/api/public/health", "https://ilicense.eris.efda.gov.et/", "https://ilicense.efda.gov.et/", "https://eca.et/", "https://www.ecta.gov.et/", "https://ethiocoffeeexporters.org/", "https://ecma.gov.et/", "https://www.ppa.gov.et/documents", "https://www.ecc.gov.et/", "https://cocl.gov.et/", "https://investethiopia.gov.et/resources/publications/", "https://fmoh.gov.et/", "https://ethiopianshippinglines.com.et/", "https://www.insa.gov.et/"], liens=30)
