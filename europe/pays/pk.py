"""Pakistan : listes publiques de sociétés (SECP, autorités provinciales, chambres, données ouvertes)."""
import re, io, sys, subprocess, time, json, html as H, urllib.request, urllib.error, urllib.parse
from concurrent.futures import ThreadPoolExecutor

SORTI = {}
txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()


def lire(R, u, m=6000000, t=50):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=t) as r:
            return r.status, r.read(m), r.headers, r.geturl()
    except urllib.error.HTTPError as e:
        return e.code, b"", e.headers, u
    except Exception as e:
        return f"{type(e).__name__} {str(e)[:110]}", b"", {}, u


def pdf(b):   # forme seulement : lettres et chiffres masqués
    import pdfplumber
    with pdfplumber.open(io.BytesIO(b)) as p:
        n = len(p.pages); q = p.pages[min(1, n - 1)]; w = q.extract_text() or ""; t = q.extract_table()
        return f"{n} pages ; page 2 : {len(w)} car., {len(w.splitlines())} lignes ; tableau {len(t) if t else 0} x {len(t[0]) if t else 0} ; entêtes {(p.pages[0].extract_table() or [[]])[0]} ; forme {[re.sub('[a-z]', 'a', re.sub('[A-Z]', 'A', re.sub('[0-9]', '9', l)))[:110] for l in w.splitlines()[3:7]]}"


def masque(c):
    return re.sub("[a-z]", "a", re.sub("[A-Z]", "A", re.sub("[0-9]", "9", c)))


def sonde(R):
    import http.cookiejar
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=True)
    def page(o, nom, u):
        if not R.permis(u):
            o.append(f"[{nom}] robots refuse {u}"); return b""
        time.sleep(1.5); s, b, h, f = lire(R, u, 80000000, 240); o.append(f"[{nom}] {s} {len(b)} o {(h.get('Content-Type') if h else '')} {f[:140]}"); return b
    def rangs(o, x, k=3):
        T = [[masque(txt(c))[:45] for c in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", l)] for l in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", x)]
        o.append(f"   {len(T)} lignes ; {T[1:1 + k]} ; milieu {T[len(T) // 2:len(T) // 2 + 2]}")
    def script(o, x, mot, n=900):
        for m in list(re.finditer(mot, x))[:3]:
            o.append("   js : " + re.sub(r"\s+", " ", x[max(0, m.start() - n // 2):m.end() + n]))
    def pdfs(nom, us):
        o = []
        for u in us:
            b = page(o, nom, u)
            if b[:4] == b"%PDF":
                import pdfplumber
                with pdfplumber.open(io.BytesIO(b)) as p:
                    n = len(p.pages); o.append(f"   {n} pages")
                    for i in sorted({0, 1, n // 2}):
                        if i < n:
                            q = p.pages[i]; w = q.extract_text() or ""; t = q.extract_table()
                            o.append(f"   p{i + 1} : {len(w)} car. ; tableau {len(t) if t else 0} x {len(t[0]) if t else 0} ; {[[masque(c or '')[:40] for c in l] for l in (t or [])[:4]]} ; entête {[masque(l)[:0] or l[:120] for l in w.splitlines()[:2] if i == 0]} ; forme {[masque(l)[:130] for l in w.splitlines()[4:8]]}")
        return o
    def a():
        o = []; x = page(o, "kcci", "https://www.kcci.com.pk/active-members.php").decode("utf-8", "replace"); rangs(o, x, 5); i = x.find("<table"); o.append("   " + re.sub(r"\s+", " ", x[i:i + 500])[:500])
        b = page(o, "kcci", "https://www.kcci.com.pk/kccidownloads/election-2024-26/vl26corp.pdf"); open("/tmp/k.pdf", "wb").write(b)
        o.append(f"   fin {b[-40:]!r} " + masque(subprocess.run("which pdftotext; pdftotext -layout -f 3 -l 3 /tmp/k.pdf - | head -30 | cut -c1-200", shell=True, capture_output=True, text=True).stdout)[:2500]); return o
    def c():
        o = []; V = {}
        for q in "abcdefghijklmnopqrstuvwxyz0123456789":
            y = page([], "exp", "https://pakistanexportersdirectory.gov.pk/api/get-companies/" + q)
            try:
                L = json.loads(y); V.update({l["key"]: l["name"] for l in L}); o.append(f"{q}:{len(L)}")
            except Exception as e:
                o.append(f"{q}:{type(e).__name__} {y[:60]!r}")
        o = [f"[exp] {' '.join(o)} ; clés {len(V)} (max {max(V)}) ; noms {len({re.sub(r'[^A-Z0-9]', '', n.upper()) for n in V.values()})} ; sociétés {sum(bool(re.search(r'LTD|LIMITED|PVT', n, re.I)) for n in V.values())}"]
        x = page(o, "exp", "https://pakistanexportersdirectory.gov.pk/").decode("utf-8", "replace"); k = x.find("var companies"); script(o, x, r"/company/|companyprofile|searchbycompany", 500)
        x = page(o, "exp", "https://pakistanexportersdirectory.gov.pk/searchbycompany?company_name=" + str(max(V))).decode("utf-8", "replace"); t = txt(x); o.append("   " + masque(t)[:900] + f" ; libellés {sorted(set(re.findall(r'(?:NTN|Address|City|Website|Province|HS Code|Phone|Email|Exports?)', t)))}")
        return o
    def d():
        o = []
        for u in ("https://fbr.gov.pk/Categ/income-tax-directory/742", "https://www.fbr.gov.pk/Categ/income-tax-directory/742"):
            x = page(o, "fbr", u).decode("utf-8", "replace")
            o += [f"   {txt(c)[:100]} -> {a[:200]}" for a, c in re.findall(r"(?is)<a[^>]+href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", x) if re.search("direct|Docs|download", a + c, re.I)][:50]
            if x:
                break
        return o
    def e():
        return pdfs("fbr1", ["https://download1.fbr.gov.pk/Docs/AllTaxpayersDirectory2013-2.pdf"])
    def f():
        o = []; u = "https://gcci.org.pk/web/general_members_dt"
        if R.permis(u):
            d = {"draw": 1, "start": 0, "length": 25, "order[0][column]": 0, "order[0][dir]": "desc", "search[value]": ""}
            for i, n in enumerate(("id", "gcci_id", "rep_phone", "firm_address", "city")):
                d.update({f"columns[{i}][data]": n, f"columns[{i}][searchable]": "true", f"columns[{i}][orderable]": "true", f"columns[{i}][search][value]": ""})
            with urllib.request.urlopen(urllib.request.Request(u, data=urllib.parse.urlencode(d).encode(), headers=R.UA), timeout=60) as r:
                b = r.read(); j = json.loads(b); o.append(f"[gcci] {r.status} {len(b)} total {j.get('recordsTotal')} filtre {j.get('recordsFiltered')} {[(k, masque(txt(str(v)))[:60]) for k, v in j['data'][0].items()] if j.get('data') else b[:200]}")
        return o
    def j():
        o = []; x = page(o, "pseb", "https://techdestination.com/pseb/member-directory/").decode("utf-8", "replace")
        S = [z for z in dict.fromkeys(re.findall(r"<script[^>]+src=[\"']([^\"']+)", x)) if "wolfiz" in z]; o.append(f"   scripts {S}")
        k = x.find("user=company"); o.append("   carte " + masque(re.sub(r"\s+", " ", txt(x[k - 1800:k + 300])))[:600]); o.append("   page " + str(re.findall(r"<(?:nav|button|a)[^>]*(?:pag|next|more)[^>]*>", x)[:6]))
        o += [f"   var {v[:900]}" for v in re.findall(r"var \w+ = (\{.{20,}?\});", x) if "ajax" in v][:4]
        for z in S[:4]:
            y = page(o, "pseb-js", urllib.parse.urljoin("https://techdestination.com/", H.unescape(z))).decode("utf-8", "replace"); script(o, y, r"fetch\(|\$\.ajax|\$\.post|\.get\(", 1300)
        return o
    def i():
        o = []; u = "https://icci.app/ords/r/chamber/directory/directory"
        p, b, g = R._chrome(); g.goto(u, wait_until="networkidle", timeout=90000); time.sleep(3); x = g.content(); o.append(f"[icci] {g.url[:90]}"); rangs(o, x)
        o.append(f"   pagination {[l.inner_text()[:60] for l in g.locator('.a-IRR-pagination-label').all()][:3]} ; entêtes {[l.inner_text()[:30] for l in g.locator('.a-IRR-header').all()][:15]}")
        g.click(".a-IRR-button--actions"); time.sleep(2); o.append(f"   menu {[l.inner_text()[:30] for l in g.locator('.a-Menu-label').all()][:25]}"); b.close(); return o
    def sur(z):
        try:
            return "\n".join(z())
        except Exception as e:
            return f"[{z.__name__}] erreur {type(e).__name__} {str(e)[:200]}"
    with ThreadPoolExecutor(7) as ex:
        for o in ex.map(sur, (a, c, d, e, f, i, j)):
            print(o, flush=True)


def recolte(R):
    raise RuntimeError("pk : pas encore de lecture")
