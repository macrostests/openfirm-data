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
    subprocess.run("sudo apt-get install -y -q poppler-utils > /dev/null 2>&1", shell=True)
    def pdft(o, nom, u, pages=(3,)):
        b = page(o, nom, u); f = f"/tmp/{nom}{abs(hash(u))}.pdf"; open(f, "wb").write(b)
        for n in pages:
            o.append(f"   p{n} " + masque(subprocess.run(f"pdftotext -layout -f {n} -l {n} {f} - | head -24 | cut -c1-230", shell=True, capture_output=True, text=True).stdout))
        o.append("   " + subprocess.run(f"pdfinfo {f} | grep Pages", shell=True, capture_output=True, text=True).stdout)
    def a():
        o = []; pdft(o, "kcci", "https://www.kcci.com.pk/kccidownloads/election-2024-26/vl26corp.pdf"); pdft(o, "kcci", "https://www.kcci.com.pk/kccidownloads/election-2024-26/vl26asoci.pdf"); return o
    def g():
        o = []; pdft(o, "sialkot", "https://scci.com.pk/jotelab/2022/04/General-Body-Members-List.pdf", (1, 60)); return o
    def e():
        o = []; pdft(o, "tdap", "https://tdap.gov.pk/wp-content/uploads/2022/02/Chapter-03-FISH-AND-CRUSTACEANS.pdf", (2,)); return o
    def f():
        o = []; u = "https://gcci.org.pk/web/general_members_dt"
        d = {"draw": 1, "start": 100, "length": 3, "order[0][column]": 0, "order[0][dir]": "asc", "search[value]": ""}
        for i, n in enumerate(("id", "gcci_id", "rep_phone", "firm_address", "city")):
            d.update({f"columns[{i}][data]": n, f"columns[{i}][searchable]": "true", f"columns[{i}][orderable]": "true", f"columns[{i}][search][value]": ""})
        with urllib.request.urlopen(urllib.request.Request(u, data=urllib.parse.urlencode(d).encode(), headers=R.UA), timeout=60) as r:
            o += ["[gcci] " + str([(k, masque(str(v))) for k, v in l.items()]) for l in json.loads(r.read())["data"][:3]]
        return o
    def j():
        o = []; x = page(o, "pseb", "https://techdestination.com/pseb/member-directory/").decode("utf-8", "replace")
        for z in re.findall(r"(?s)<script[^>]*>(.*?)</script>", x):
            if "th26" in z:
                y = re.sub(r"\s+", " ", z); o.append(f"   script {len(y)} : " + (y if len(y) < 2600 else "")); script(o, y, r"fetch\(|XMLHttp|wp-json|ajaxurl|restUrl|apiUrl|https://api", 900)
        o.append("   adresses " + str([u for u in dict.fromkeys(re.findall(r"https?:(?:\\?/)+[^\"'\s<>]+", x)) if re.search("api|ajax|json|portal", u)][:20])); k = x.find('class="th26-more"'); o.append("   " + re.sub(r"\s+", " ", x[k - 200:k + 300]))
        o.append("   scripts " + str([u for u in re.findall(r"<script[^>]+src=[\"']([^\"']+)", x) if "wp-includes" not in u and "elementor" not in u][:20]))
        r = page(o, "pseb", "https://techdestination.com/wp-json/").decode("utf-8", "replace"); o.append("   routes " + str([k for k in re.findall(r'"(\\?/[a-z0-9\\/_-]+)":\{"namespace"', r) if re.search("pseb|compan|wolf|td", k)][:20])); return o
    def i():
        o = []; p, b, g = R._chrome(); vu = []
        g.goto("https://icci.app/ords/r/chamber/directory/directory", wait_until="load", timeout=90000); time.sleep(6); x = g.content()
        o.append(f"[icci] {g.url[:60]} ; boutons {[re.sub(r' +', ' ', (l.inner_text() or l.get_attribute('title') or l.get_attribute('aria-label') or '')).strip()[:25] for l in g.locator('button').all()][:20]} ; champs {[l.get_attribute('id') for l in g.locator('input:visible,select:visible').all()]}"); rangs(o, x)
        o.append("   " + masque(txt(x))[:600]); b.close(); return o
    def sur(z):
        try:
            return "\n".join(z())
        except Exception as e:
            return f"[{z.__name__}] erreur {type(e).__name__} {str(e)[:200]}"
    with ThreadPoolExecutor(7) as ex:
        for o in ex.map(sur, (a, e, f, g, i, j)):
            print(o, flush=True)


def recolte(R):
    raise RuntimeError("pk : pas encore de lecture")
