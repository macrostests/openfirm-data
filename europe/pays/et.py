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


def morceaux(R, P, base, runtime, nums, motif, large=300, maxn=10):
    c, t = texte(P, base + runtime); noms = dict(re.findall(r'(\d+):"([0-9a-f]{16,24})"', t)); print(f"\n[et] {runtime} {c} : {len(noms)} morceaux ; {re.findall(r'.{0,40}[.]js.{0,30}', t)[:3]}")
    for n in nums:
        if n in noms:
            c, y = texte(P, f"{base}{n}{'-es2015' if 'es2015' in runtime else ''}.{noms[n]}.js"); print(f"[et] morceau {n} : {c} {len(y)}")
            for m in list(re.finditer(motif, y))[:maxn]:
                print("   >", re.sub(r"\s+", " ", y[max(0, m.start() - large):m.end() + large]), flush=True)


def sonde(R):
    P = R.Poli(); M = "https://members.ethiopianchamber.com"
    for u in ("/_next/static/chunks/8703999571500b54.js", "/_next/static/chunks/e509c1412190ee1a.js"):
        c, y = texte(P, M + u); i = y.find('"/api/cities"'); print(f"\n[et] {u}", y[max(0, i - 200):i + 3500] if i > 0 else "")
        print([y[max(0, m.start() - 200):m.end() + 300] for m in re.finditer(r"/api/(?!cities|regions|chambers)[\w/`$]|companies", y)][:6])
    morceaux(R, P, "https://production.egp.gov.et/egp/", "runtime-es2015.7ecf3c750cfb5a377187.js", ["65", "0"], r"(?i)(?:get|public)[\w-]*supplier|supplier[\w-]*/api|api/[\w/-]*supplier|/api/", maxn=14)
    c, t = texte(P, "https://eris.efda.gov.et/runtime.4f889280b2d83803f643.js"); print(t[:200], re.findall(r".{0,30}\.js.{0,20}", t)[:4])
    morceaux(R, P, "https://eris.efda.gov.et/", "runtime.4f889280b2d83803f643.js", ["15", "2", "0", "3", "1", "11", "14"], r"(?i)baseUrl|iLicenseApiUrl|licensed.facilit", large=260, maxn=16)
    for h in ("https://api.eris.efda.gov.et/", "https://ilicense.api.efda.gov.et/"):
        print(h, R.permis(h))
    c, t = texte(P, "https://www.eca.gov.et/registered-contractors/"); L = sorted(set(re.findall(r'href=["\'](https://www\.eca\.gov\.et/(?!wp-|feed|comments)[^"\'#]+)', t))); print("[et] ECA", [urllib.parse.unquote(x)[23:] for x in L])
    for u in L:
        if u != "https://www.eca.gov.et/" and not re.search("contact|about-us|/news|/services|documents|registered-contractors", u):
            c, y = texte(P, u); z = re.sub(r"(?s)<[^>]+>", " ", y); print("  ", urllib.parse.unquote(u)[23:], c, len(y), "tables", y.count("<table"), "tr", y.count("<tr"), [re.sub("<[^>]+>", "", h).strip()[:40] for h in re.findall(r"(?s)<th[^>]*>(.*?)</th>", y)][:15], "fichiers", [urllib.parse.unquote(x)[-90:] for x in set(re.findall(r'["\']([^"\']+\.(?:pdf|xlsx?|csv|docx?))["\']', y))][:12], "cadres", [x[:150] for x in re.findall(r'<iframe[^>]+src=["\']([^"\']+)', y)][:4], flush=True)
    T = {}
    for p in range(1, 12):
        c, t = texte(P, f"https://www.eca.gov.et/wp-json/wp/v2/media?per_page=100&page={p}&_fields=source_url,mime_type")
        if c != 200 or t[:1] != "[":
            break
        for x in json.loads(t):
            if "image" not in x["mime_type"]:
                T[x["source_url"]] = x["mime_type"]
    print("[et] ECA médias", len(T), [urllib.parse.unquote(x)[-90:] for x in T][:80])
    import subprocess
    subprocess.run("sudo apt-get -qq update && sudo apt-get -qq install -y poppler-utils", shell=True, capture_output=True)
    for f in ("2022/08/list-of-foreign-CSOs-1.pdf", "2024/03/Lists-of-CSOs-for-verification-of-existance.pdf", "2026/01/Lists-of-Non-Profit-Organizations-NPOs.pdf", "2026/02/List-of-Foreign-Civil-Society-Organizations-registered-in-ACSO.pdf", "2026/10/List-of-organizations-closed-because-of-re-registeration.pdf"):
        try:
            c, e, b = P.lire("https://acso.gov.et/wp-content/uploads/" + f); open("/tmp/a.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True, text=True).stdout
            i = subprocess.run(["pdfinfo", "/tmp/a.pdf"], capture_output=True, text=True).stdout; print("[et] ACSO", f, c, len(b), "pages", re.findall(r"Pages:\s+(\d+)", i), "texte", len(t)); print("\n".join("     " + re.sub(r"\S(?=\S*)", lambda m: "9" if m.group(0).isdigit() else "a", l)[:150] for l in [l for l in t.split("\n") if l.strip()][2:14]))
        except Exception as x:
            print(f, type(x).__name__, str(x)[:120])
