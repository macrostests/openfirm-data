import re, json, time, urllib.request, urllib.error, urllib.parse


def lire(R, u, m=6000000, t=90, **h):
    if not R.permis(u):
        print(f"[ke] {u} : robots.txt interdit", flush=True); return None, ""
    time.sleep(1.2)
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={**R.UA, **h}), timeout=t) as r:
            b = r.read(m); print(f"[ke] {u} : {r.status} {r.headers.get('Content-Type')} {len(b)} o ; {r.geturl() if r.geturl() != u else ''}", flush=True)
            return b, r.headers.get("Content-Type") or ""
    except urllib.error.HTTPError as e:
        print(f"[ke] {u} : HTTP {e.code} {e.headers.get('server')} {e.headers.get('cf-mitigated')}", flush=True)
    except Exception as e:
        print(f"[ke] {u} : {type(e).__name__} {str(e)[:120]}", flush=True)
    return None, ""


def masque(t):
    return re.sub(r"[a-z]", "x", re.sub(r"[A-Z]", "X", re.sub(r"\d", "9", t)))


def pdf(b, nom):
    import subprocess
    open("/tmp/g.pdf", "wb").write(b); subprocess.run("which pdftotext >/dev/null || (sudo apt-get -qq update && sudo apt-get -qq install -y poppler-utils) >/dev/null 2>&1; pdftotext -layout /tmp/g.pdf /tmp/g.txt; pdftotext /tmp/g.pdf /tmp/h.txt", shell=True)
    t = open("/tmp/g.txt", encoding="utf8", errors="replace").read(); h = open("/tmp/h.txt", encoding="utf8", errors="replace").read()
    print(f"   {nom} : texte {len(t)} ; Companies Act {len(re.findall('COMPANIES ACT', t))} ; dissol {len(re.findall('(?i)dissol', t))} ; struck {len(re.findall('(?i)struck off', t))}", flush=True)
    return t, h


def sonde(R):
    b, _ = lire(R, "https://libraryir.parliament.go.ke/robots.txt"); print((b or b"")[:1500].decode("utf-8", "replace"))
    for q in ("kenya gazette", "kenya gazette dissolution companies act"):
        b, _ = lire(R, "https://libraryir.parliament.go.ke/server/api/discover/search/objects?dsoType=item&size=20&query=" + urllib.parse.quote(q))
        if b:
            r = json.loads(b)["_embedded"]["searchResult"]; print("   total", r["page"])
            for o in r["_embedded"]["objects"][:12]:
                x = o["_embedded"]["indexableObject"]; m = x["metadata"]; print("   -", x["name"][:80], x["uuid"], (m.get("dc.date.issued") or [{}])[0].get("value"), [v["value"][:60] for k, w in m.items() if "rights" in k or "citation" in k or "alternative" in k for v in w], flush=True)
    b, _ = lire(R, "https://libraryir.parliament.go.ke/server/api/core/bitstreams/6b510924-6140-4e90-a662-ceff843a0138/content", 80000000)
    if b:
        t, h = pdf(b, "parlement"); i = t.find("COMPANIES ACT")
        k = [m.start() for m in re.finditer("(?i)struck off|dissol", h)][:3]
        for j in k:
            print(masque(h[max(0, j - 500):j + 900])); print("=====")
    b, _ = lire(R, "https://archive.gazettes.africa/robots.txt"); print((b or b"")[:600].decode("utf-8", "replace"))
    b, _ = lire(R, "https://archive.gazettes.africa/archive/ke/2024/ke-government-gazette-dated-2024-05-24-no-71.pdf", 80000000)
    if b:
        t, h = pdf(b, "archive")
        for j in [m.start() for m in re.finditer("(?i)struck off|dissol", h)][:2]:
            print(masque(h[max(0, j - 500):j + 900])); print("=====")
    for u in ("https://archive.gazettes.africa/archive/ke/", "https://archive.gazettes.africa/", "https://www.kebs.org/products-with-smarks/?index=9210", "https://www.kebs.org/products-with-smarks/", "https://www.ca.go.ke/node/255", "https://www.epra.go.ke/node/173", "https://brs.go.ke/", "https://agpo.go.ke/", "https://www.openduka.org/", "https://nca.go.ke/local-contractors", "https://kmhfl.health.go.ke/", "https://api.kmhfltest.health.go.ke/"):
        b, ct = lire(R, u)
        if b:
            c = b.decode("utf-8", "replace"); l = re.findall(r'(?:href|src|action)="([^"#]+)"', c)
            print("   titre", re.findall(r"<title>([^<]*)", c)[:1], "lignes", c.count("<tr"), "th", re.findall(r"<th[^>]*>\s*([^<]{1,40})", c)[:12], [x[-90:] for x in dict.fromkeys(l) if re.search(r"(?i)regist|licen|contract|list|index=|xls|csv|pdf|api", x)][:40], "captcha" if "captcha" in c.lower() else "", flush=True)


def recolte(R):
    raise RuntimeError("pas encore prêt")
