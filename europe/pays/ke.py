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
    b, _ = lire(R, "https://practice.pharmacyboardkenya.org/LicenseStatus?register=facilities&ftype=retail")
    c = (b or b"").decode("utf-8", "replace"); print("   scripts", re.findall(r'src="([^"]+\.js[^"]*)"', c)[-12:]); j = "\n".join(re.findall(r"(?s)<script[^>]*>(.*?)</script>", c)); print("   appels", [masque(x) if "@" in x else x for x in re.findall(r"[^\n]*(?:fetch|ajax|axios|\.get\(|\.post\(|XMLHttp|url:|api)[^\n]*", j)][:14], flush=True)
    t = re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", c))); print("   ", [t[m.start():m.start() + 500] for m in re.finditer("Disclaimer", t)][:1])
    n = {}
    for q in ("Report", "registered", "contractors", "prequalified", "suppliers", "supplies", "register"):
        for p in range(1, 6):
            b, _ = lire(R, f"https://kerra.go.ke/wp-json/wp/v2/media?per_page=100&page={p}&_fields=source_url,date&search={q}")
            if not b or not json.loads(b):
                break
            for x in json.loads(b):
                if x["source_url"].lower().endswith(".pdf"):
                    n[x["source_url"]] = x["date"][:10]
            if len(json.loads(b)) < 60:
                break
    N = {u: d for u, d in n.items() if re.search(r"(?i)report7013|regist|preq|suppl", u.split("/")[-1])}; print(len(n), "fichiers", len(N), "retenus", sorted((d, u.split("/")[-1][:60]) for u, d in N.items()), flush=True)
    for u in [k for k in N if re.search("(?i)kiambu|HQ-registered-Supp|KILIFI-registered-contr|Kajiado-prequalified-list|EMBU-REGION-LIST", k)][:6]:
        b, _ = lire(R, u, 100000000)
        if b and b[:4] == b"%PDF":
            t, h = pdf(b, u[-40:]); L = [l for l in t.splitlines() if l.strip()]; V = re.findall(r"\b([A-Z]{3,5}\d{3,8})\b\s{2,}(\S.*)", t)
            print("   en-têtes", [re.sub(r"\s{3,}", " | ", l)[:300] for l in L if re.search("(?i)vendor|supplier n|expiry|category desc", l) and not re.search(r"\d", l)][:3], "codes", len(V), len({v[0] for v in V}), sorted({re.sub(r"\d", "", v[0]) for v in V})[:10], flush=True)
            k = [i for i, l in enumerate(L) if re.search(r"\b[A-Z]{3,5}\d{3,8}\b\s{2,}", l)]; sauts = [L[i + 1] for i in k[:-1] if i + 1 < len(L) and not re.search(r"\b[A-Z]{3,5}\d{3,8}\b\s{2,}", L[i + 1])]
            print("   suites", len(sauts), "\n".join("      " + masque(l)[:200] for l in sauts[5:25]), "\n   milieu\n", "\n".join("      " + masque(l)[:230] for l in L[len(L) // 3:len(L) // 3 + 14]), flush=True)
    b, _ = lire(R, "https://nema.go.ke/wp-json/wp/v2/media?per_page=100&_fields=source_url,date&search=licensed")
    for u in ("https://nema.go.ke/wp-content/uploads/2024/10/List-of-waste-transporters.xlsx", *[x["source_url"] for x in json.loads(b or b"[]") if "Collectors" in x["source_url"]]):
        b, _ = lire(R, u)
        if b and b[:4] == b"%PDF":
            t, h = pdf(b, u[-40:]); print("\n".join("      " + masque(l)[:170] for l in t.splitlines()[:25] if l.strip()))
        elif b:
            import io; d = R.pd.read_excel(io.BytesIO(b), dtype=str, header=None); print("   ", d.shape, [[masque(str(x))[:30] for x in r] for r in d.head(5).values.tolist()])


def recolte(R):
    raise RuntimeError("pas encore prêt")
