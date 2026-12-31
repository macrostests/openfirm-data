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
    def j():
        o = []; u = "https://techdestination.com/wp-json/wp/v2/"
        for t in ("registered-companies", "ai-companies", "pseb-management"):
            if R.permis(u + t):
                time.sleep(1.5); s, b, h, f = lire(R, u + t + "?per_page=2"); o.append(f"[pseb] {t} {s} total {h.get('X-WP-Total') if h else ''} {masque(b.decode('utf-8', 'replace'))[:1200]}")
                if b[:1] == b"[" and json.loads(b):
                    o.append(f"   clés {list(json.loads(b)[0])} acf {list(json.loads(b)[0].get('acf') or [])}")
        x = page(o, "pseb", "https://techdestination.com/pseb/member-directory/").decode("utf-8", "replace"); k = x.find("View profile"); o.append("   carte " + masque(re.sub(r"\s+", " ", x[k - 1500:k])))
        import base64
        for z in re.findall(r"<script[^>]+src=[\"']([^\"']+)", x):
            y = base64.b64decode(z.split(",", 1)[1]).decode("utf-8", "replace") if z.startswith("data:") else page([], "", z).decode("utf-8", "replace") if "litespeed/js" in z else ""
            if re.search("th26|company_search|member.directory", y):
                o.append(f"   {z[:90]} {len(y)}"); script(o, y, r"th26[^;]{0,400}(?:ajax|fetch)|action\s*[:=]\s*.[a-z_]*(?:compan|member|filter|search)", 900)
        return o
    def ch():   # serveurs à chaîne incomplète
        o = []
        for u in ("https://verification.pec.org.pk/v/constructor", "https://www.srb.gos.pk/"):
            if R.permis_chaine(u):
                h = urllib.parse.urlsplit(u).netloc; time.sleep(2)
                with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=60, context=R.contexte_chaine(h)) as r:
                    x = r.read(3000000).decode("utf-8", "replace")
                o.append(f"[{h}] {r.status} {len(x)} titre {txt(x)[:300]} ; champs {re.findall(r'<(?:input|select|textarea)[^>]*>', x)[:10]} ; formulaires {re.findall(r'<form[^>]*>', x)[:3]} captcha {bool(re.search('captcha|turnstile', x, re.I))}"); script(o, x, r"fetch\(|\$\.ajax|axios", 600)
                o += [f"   {txt(c)[:60]} -> {a[:150]}" for a, c in re.findall(r"(?is)<a[^>]+href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", x) if re.search("list|taxpayer|atl|regist", a + c, re.I)][:20]
        return o
    def z(nom, us):
        o = []
        for u in us:
            x = page(o, nom, u).decode("utf-8", "replace")
            if x:
                o.append(f"   {txt(' '.join(re.findall(r'(?is)<title.*?</title>', x)))[:70]} ; lignes {len(re.findall('<tr', x))}")
                o += [f"   {txt(c)[:60]} -> {a[:150]}" for a, c in dict.fromkeys(re.findall(r"(?is)<a[^>]+href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", x)) if re.search("director|voter|member.?list|list.of|our.?member|all.?member|members", a + txt(c), re.I)][:12]
        return o
    A = {"sarhad": ["https://scci.org.pk/"], "multan": ["https://mccimultan.com/", "https://www.mcci.org.pk/"], "hyderabad": ["https://hcci.org.pk/", "https://hyderabadchamber.com/"], "quetta": ["https://qcci.org.pk/"], "gujrat": ["https://gtcci.com.pk/", "https://gtcci.org.pk/"], "abad": ["https://abad.com.pk/", "https://www.abad.com.pk/members"],
         "kati": ["https://www.kati.com.pk/", "https://kati.pk/"], "site": ["https://sitesal.com/", "https://www.siteassociation.com.pk/"], "paapam": ["https://paapam.com/"], "ptea": ["https://ptea.org.pk/"], "tanneurs": ["https://pakistantanners.org/"], "oicci": ["https://www.oicci.org/"], "ppma": ["https://ppma.org.pk/"], "sukkur": ["https://sukkurchamber.com/"], "sheikhupura": ["https://sheikhupurachamber.com/"], "pasha": ["https://www.pasha.org.pk/"], "bahawalpur": ["https://bwpcci.com.pk/", "https://bcci.org.pk/"], "prgmea": ["https://prgmea.org/media-library"], "aptpma": ["https://aptpma.com.pk/"], "pcma": ["https://www.pcma.org.pk/"], "pfva": ["https://www.pfva.net/"], "rcci": ["https://rcci.org.pk/about-us/"], "simap": ["https://simap.org.pk/"], "fpcci": ["https://fpcci.org.pk/trade-bodies/"]}
    def sur(z):
        try:
            return "\n".join(z())
        except Exception as e:
            return f"[{z.__name__}] erreur {type(e).__name__} {str(e)[:200]}"
    with ThreadPoolExecutor(12) as ex:
        for o in ex.map(sur, [j, ch] + [(lambda n=n, us=us: z(n, us)) for n, us in A.items()]):
            print(o, flush=True)


def recolte(R):
    raise RuntimeError("pk : pas encore de lecture")
