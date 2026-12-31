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


def forme(c):
    p = lambda x: re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", x)).strip()
    T = [[p(x) for x in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", l)] for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", c)]
    t = p(re.sub(r"(?s)<(script|style).*?</\1>", "", c))
    print("   ", len(T), "lignes ; en-tête", T[:1], "; formes", [[masque(x)[:45] for x in l] for l in T[1:4]], "; pages", list(dict.fromkeys(re.findall(r'href="([^"]*(?:page|offset|start)[^"]*)"', c)))[-4:], re.findall(r"(?i)(?:showing|total|page \d+ of)[^A-Za-z]{0,3}[A-Za-z ]{0,30}[\d,]+[^<]{0,30}", t)[:4], "ajax", re.findall(r"(?:ajax|url|fetch)\W{1,6}['\"]([^'\"]{4,120})", c)[:6], "captcha" if "captcha" in c.lower() else "", flush=True)


def sonde(R):
    for u in ("https://registers.kmpdc.go.ke/healthFacilities/getLicensedPrivateHealthFacilities/", "https://registers.kmpdc.go.ke/healthFacilities/getClosedHealthFacilities/", "https://practice.pharmacyboardkenya.org/LicenseStatus?register=facilities&ftype=wholesale", "https://practice.pharmacyboardkenya.org/LicenseStatus?register=facilities&ftype=retail", "https://pbora.go.ke/list-prequalified-suppliers", "https://tra.go.ke/licensing-2/tra-licensing-class-b/"):
        b, _ = lire(R, u, 60000000)
        b and forme(b.decode("utf-8", "replace"))
    for h, qs in (("https://kerra.go.ke", ("Report", "reg", "register", "contractors", "prequalified", "suppliers")), ("https://www.kisumu.go.ke", ("suppliers", "registered", "list")), ("https://nakuru.go.ke", ("register", "business", "suppliers")), ("https://nema.go.ke", ("licensed", "register", "list")), ("https://tra.go.ke", ("licensed", "list")), ("https://kra.go.ke", ())):
        for q in qs:
            b, _ = lire(R, f"{h}/wp-json/wp/v2/media?per_page=100&_fields=source_url,date&search={q}")
            if not b:
                break
            try:
                print("   ", len(json.loads(b)), [(x["date"][:10], x["source_url"].split("/")[-1][:70]) for x in json.loads(b) if re.search("(?i)pdf|xls|csv", x["source_url"])][:70], flush=True)
            except Exception as e:
                print(type(e).__name__)
    for u in ("https://kerra.go.ke/wp-content/uploads/2025/01/Report70134-reg-kiambu.pdf", "https://www.kisumu.go.ke/wp-content/uploads/UPDATED-KISUMU-LIST-OF-REGISTERED-SUPPLIERS-2025-2027.53.pdf", "https://www.kisumu.go.ke/wp-content/uploads/AGPO-Registration-List.3-1.pdf", "https://www.kisumu.go.ke/wp-content/uploads/KCRB-SUPPLIER-REGISTRATION-LIST-1.pdf", "https://www.kra.go.ke/images/publications/USHURU-MASHINANI-SERVICE-PARTNERS-TO-BE-PUBLISHED-AS-AT-10AUG26.pdf", "https://www.sasra.go.ke/download/list-of-licensed-and-authorized-sacco-societies-in-kenya-for-the-financial-year-ending-31st-december-2026/", "https://www.ku.ac.ke/wp-content/uploads/2025/09/PREQUALIFIED-SUPPLIERS-FOR-CONSULTANTS-AND-CONTRACTORS-FOR-THE-FINANCIAL-YEAR-2024-2025.pdf"):
        b, ct = lire(R, u, 120000000)
        if b and b[:4] == b"%PDF":
            t, h = pdf(b, u[-40:]); L = [l for l in t.splitlines() if l.strip()]; print("   pages", t.count("\f"), "lignes", len(L), "LTD", len(re.findall(r"(?i)\b(?:ltd|limited)\b", t)), "PVT", len(re.findall(r"PVT|CPR", t)))
            print("\n".join("      " + masque(l)[:170] for l in L[:9] + L[len(L) // 2:len(L) // 2 + 8]), flush=True)
        elif b:
            print("   ", re.findall(r"https?://[^\"' ]*wpdmdl=[^\"' ]+", b.decode("utf-8", "replace"))[:3])


def recolte(R):
    raise RuntimeError("pas encore prêt")
