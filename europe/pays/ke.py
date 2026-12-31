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


def avec_chaine(R, u, m=20000000):
    if not R.permis_chaine(u):
        return ""
    time.sleep(1.5)
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=90, context=R.contexte_chaine(urllib.parse.urlsplit(u).hostname)) as r:
            b = r.read(m); print(f"[ke] {u} : {r.status} {len(b)} o", flush=True); return b.decode("utf-8", "replace")
    except Exception as e:
        print(f"[ke] {u} : {type(e).__name__} {str(e)[:120]}", flush=True); return ""


def page(c, k=40):
    l = re.findall(r'(?:href|src|action)="([^"#]+)"', c)
    print("   titre", re.findall(r"<title>([^<]*)", c)[:1], "lignes", c.count("<tr"), "th", re.findall(r"<th[^>]*>\s*([^<]{1,40})", c)[:12], [x[-110:] for x in dict.fromkeys(l) if re.search(r"(?i)regist|licen|contract|list|page=|xls|csv|pdf|api|firm|enter", x) and not re.search("[.]css|googleapis", x)][:k], "captcha" if "captcha" in c.lower() else "", flush=True)


def sonde(R):
    for u in ("https://registers.kmpdc.go.ke/", "https://kmpdc.go.ke/health-facilities/", "https://tra.go.ke/licensing-2/list-of-entities/", "https://licensing.tra.go.ke/", "https://www.sasra.go.ke/licensed-dt-saccos/", "https://licensing.nema.go.ke/", "https://licensing.nema.go.ke/public_opinion_applications", "https://practice.pharmacyboardkenya.org/LicenseStatus", "https://www.kisumu.go.ke/", "https://pbora.go.ke/list-prequalified-suppliers", "https://www.kra.go.ke/publications", "https://www.kra.go.ke/news-center/public-notices", "https://nema.go.ke/general-downloads/", "https://dataportal.odpc.go.ke/", "https://www.odpc.go.ke/data-protection-compliance/"):
        b, _ = lire(R, u)
        if b:
            c = b.decode("utf-8", "replace"); l = re.findall(r'(?:href|src|action|data-url)="([^"#]+)"', c)
            t = re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", c)))
            print("   lignes", c.count("<tr"), "th", re.findall(r"<th[^>]*>\s*([^<]{1,40})", c)[:14], "captcha" if "captcha" in c.lower() else "", "| ajax", re.findall(r"(?:ajax|url|fetch)\W{1,6}['\"]([^'\"]{4,120})", c)[:8], re.findall(r"(?i)(?:showing|total|entries|results)[^<]{0,60}\d[^<]{0,30}", t)[:3], flush=True)
            print("   ", [x[-120:] for x in dict.fromkeys(l) if re.search(r"(?i)\.(pdf|xlsx?|csv)|page=|register|facilit|entit|iframe|licen[cs]ed|list", x) and not re.search("(?i)[.]css|[.]js|googleapis|tender-doc|charter|policy|guide|act-", x)][:45], flush=True)


def recolte(R):
    raise RuntimeError("pas encore prêt")
