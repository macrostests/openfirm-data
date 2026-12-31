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
        o = []; x = page(o, "kcci", "https://www.kcci.com.pk/active-members.php").decode("utf-8", "replace"); rangs(o, x)
        return o + pdfs("kcci", ["https://www.kcci.com.pk/kccidownloads/election-2024-26/vl26corp.pdf", "https://www.kcci.com.pk/kccidownloads/election-2024-26/vl26asoci.pdf"])
    def b():
        return pdfs("lcci", ["https://lcci.com.pk/lcci_Corporate_class.pdf", "https://lcci.com.pk/lcci_Associate_class.pdf"])
    def c():
        o = []; x = page(o, "exp", "https://pakistanexportersdirectory.gov.pk/").decode("utf-8", "replace"); script(o, x, "api/get-companies"); script(o, x, "api/get-hs-code")
        if page(o, "exp", "https://pakistanexportersdirectory.gov.pk/top-exporter"):
            pass
        y = page(o, "exp", "https://pakistanexportersdirectory.gov.pk/api/get-companies/tex").decode("utf-8", "replace"); o.append("   " + masque(y[:300]))
        return o
    def d():
        return pdfs("doi", ["https://doi.punjab.gov.pk/system/files/Industrial%20Directory%20Lahore.pdf", "https://doi.punjab.gov.pk/system/files/Industrial%20Directory%20Attock.pdf"])
    def e():
        return pdfs("tdap", ["https://tdap.gov.pk/wp-content/uploads/2022/02/Chapter-03-FISH-AND-CRUSTACEANS.pdf"])
    def f():
        o = []; x = page(o, "gcci", "https://gcci.org.pk/about/6-generalbodymembers").decode("utf-8", "replace"); rangs(o, x); script(o, x, "general_members_dt", 1500); return o
    def g():
        return pdfs("sialkot", ["https://scci.com.pk/jotelab/2022/04/General-Body-Members-List.pdf"])
    def h():
        o = []; x = page(o, "sargodha", "https://www.scci.org.pk/directory").decode("utf-8", "replace"); rangs(o, x)
        x = page(o, "sargodha", "https://www.scci.org.pk/").decode("utf-8", "replace")
        L = [H.unescape(l) for l in re.findall(r"href=[\"']([^\"']*LIST (?:CORPORATE|ASSOCIATE) CLASS VOTERS[^\"']*)", x)]
        return o + pdfs("sargodha", [urllib.parse.urljoin("https://www.scci.org.pk/", urllib.parse.quote(l)) for l in dict.fromkeys(L)])
    def i():
        o = []; u = "https://icci.app/ords/r/chamber/directory/directory"
        if R.permis(u):
            op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            with op.open(urllib.request.Request(u, headers=R.UA), timeout=60) as r:
                x = r.read().decode("utf-8", "replace"); o.append(f"[icci] {r.status} {len(x)} {r.geturl()[:120]} {txt(x)[:200] if len(txt(x)) < 1500 else ''}"); rangs(o, x)
                o.append(f"   {re.findall(r'(?:[Pp]agination|a-IRR|t-Report)[^>]{0,60}', x)[:6]} {re.findall(r'<(?:input|select)[^>]*name=.([^ >]+)', x)[:20]} total {re.findall(r'[0-9]+ - [0-9]+(?: of [0-9,]+)?', txt(x))[:3]}")
        else:
            o.append("[icci] robots refuse")
        return o
    def j():
        o = []; x = page(o, "pseb", "https://techdestination.com/pseb/member-directory/").decode("utf-8", "replace"); script(o, x, r"fetch\(|admin-ajax|/api/", 700)
        o.append(f"   {[masque(z)[:80] for z in re.findall(r'data-[a-z-]+=.[^ >]{1,60}', x)[:8]]} profils {len(set(re.findall(r'user=company&(?:amp;|#038;)?id=([0-9a-f]+)', x)))} ; {re.findall(r'[0-9,]{3,}[^<>]{0,40}(?:compan|member)', x)[:6]}"); return o
    def k():
        o = []
        for u in ("https://www.phmaonline.com/all-members.php", "https://prgmea.org/all-members", "https://towelassociation.com/search.php?from=search&search=", "https://reap.com.pk/memberProfile", "https://www.pasha.org.pk/members-directory/", "https://aptma.org.pk/members/", "https://kpra.gov.pk/compulsory-registered-taxpayers/"):
            x = page(o, u.split("/")[2], u).decode("utf-8", "replace"); rangs(o, x, 2)
            o.append(f"   blocs {sorted(((n, c) for c, n in __import__('collections').Counter(re.findall(r'class=.([a-z][a-zA-Z0-9_ -]{4,50})', x)).items() if n > 40), reverse=True)[:8]} ; pages {re.findall(r'href=.([^ >]*(?:page|per_page)[=/][^ >]*)', x)[:4]}")
        return o + pdfs("pasha", ["https://www.pasha.org.pk/wp-content/uploads/PASHA-Provisional-Voter-List-2026.pdf"])
    def sur(z):
        try:
            return "\n".join(z())
        except Exception as e:
            return f"[{z.__name__}] erreur {type(e).__name__} {str(e)[:200]}"
    with ThreadPoolExecutor(11) as ex:
        for o in ex.map(sur, (a, b, c, d, e, f, g, h, i, j, k)):
            print(o, flush=True)


def recolte(R):
    raise RuntimeError("pk : pas encore de lecture")
