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
    for h in ("libraryir.parliament.go.ke", "www.kebs.org", "kebs.org", "agpo.go.ke", "www.agpo.go.ke", "openduka.org", "nca.go.ke", "www.nca.go.ke", "kmhfl.health.go.ke", "api.kmhfl.health.go.ke", "www.ca.go.ke", "tra.go.ke", "www.ira.go.ke", "www.nema.go.ke", "www.centralbank.go.ke", "www.sasra.go.ke", "ngobureau.go.ke", "pbora.go.ke", "www.kiseb.or.ke", "portal.epra.go.ke", "www.kentrade.go.ke", "nairobi.go.ke", "www.tourism.go.ke", "competition.go.ke", "www.kipi.go.ke", "gaa.go.ke"):
        try:
            time.sleep(1)
            with urllib.request.urlopen(urllib.request.Request(f"https://{h}/robots.txt", headers=R.UA), timeout=40) as r:
                x = r.read(20000).decode("utf-8", "replace"); print(h, r.status, r.headers.get("Content-Type"), re.sub(r"\s*\n\s*", " | ", "\n".join(l for l in x.splitlines() if re.match("(?i)user-agent|disallow|allow|crawl", l)))[:900], flush=True)
        except Exception as e:
            print(h, type(e).__name__, str(e)[:160], getattr(e, "headers", None) and e.headers.get("server"), flush=True)
    for u in ("https://www.ca.go.ke/licensee-register", "https://www.epra.go.ke/electricity-registers", "https://www.epra.go.ke/petroleum-registers", "https://www.epra.go.ke/renewable-energy-registers", "https://www.epra.go.ke/energy-efficiency-registers", "https://brs.go.ke/entities-registered/", "https://brs.go.ke/companies-registry-statistics/"):
        b, ct = lire(R, u)
        if b:
            c = b.decode("utf-8", "replace"); l = re.findall(r'href="([^"#]+\.(?:pdf|xlsx?|csv)[^"]*)"', c); print("   ", len(l), "\n    ".join(x.split("/files/")[-1][:140] for x in dict.fromkeys(l)))
            if "brs" in u:
                t = re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", c))); print("   ", t[-3500:])


def recolte(R):
    raise RuntimeError("pas encore prêt")
