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
    def gh():
        import collections
        o = []
        for u in ("https://api.github.com/repos/hashirsafdar/pakistan-taxpayer", "https://api.github.com/repos/hashirsafdar/pakistan-taxpayer/contents/docs/data", "https://api.github.com/repos/hashirsafdar/pakistan-taxpayer/contents/"):
            J = json.loads(page(o, "gh", u)); o.append("   " + str([(z["name"], z["size"]) for z in J] if isinstance(J, list) else (J.get("license"), J.get("pushed_at"), J.get("description"))))
        x = page(o, "gh", "https://raw.githubusercontent.com/hashirsafdar/pakistan-taxpayer/HEAD/README.md").decode("utf-8", "replace"); o.append("   " + x[:2500])
        f = "/tmp/all.parquet"; R.telecharger("https://github.com/hashirsafdar/pakistan-taxpayer/raw/HEAD/docs/data/all.parquet", f); d = R.pd.read_parquet(f)
        o.append(f"   {d.shape} {dict(d.dtypes.astype(str))}")
        for c in d.columns:
            z = d[c].dropna().astype(str); o.append(f"   {c} vides {d[c].isna().mean():.2f} distincts {z.nunique()} formes {collections.Counter(z.sample(min(20000, len(z)), random_state=1).map(lambda v: re.sub('A+', 'A', re.sub('9+', lambda m: '9' + str(len(m.group(0))), masque(v.upper())))[:30])).most_common(6)}" + (f" valeurs {z.value_counts().to_dict()}" if z.nunique() < 40 else ""))
        return o
    def t():
        import zipfile
        o = []; b = page(o, "odp", "https://opendata.com.pk/api/3/action/package_show?id=tax-directory-of-pakistan-2018"); J = json.loads(b)["result"]
        o.append(f"   {J['title']} | {J.get('license_id')} {J.get('license_title')} | {J.get('author')} | {txt(J.get('notes') or '')[:400]}")
        o += [f"   {r['name']} {r.get('format')} {r.get('size')} {r['url']}" for r in J["resources"]]
        b = page(o, "odp", "https://opendata.com.pk/api/3/action/package_show?id=yellow-pages-of-pakistan"); J = json.loads(b)["result"]; o.append(f"   {J['title']} | {J.get('license_title')} | {txt(J.get('notes') or '')[:300]} | {[(r['name'], r.get('size'), r['url']) for r in J['resources']]}")
        for q in ("tax", "industries", "exporters", "registered", "factories", "business"):
            J = json.loads(page([], "", f"https://opendata.com.pk/api/3/action/package_search?q={q}&rows=60"))["result"]; o.append(f"   {q} {J['count']} : {[r['title'][:50] for r in J['results']]}")
        return o
    def m():
        o = []
        for nom, u in (("gtcci", "https://gtcci.org/member-directory/"), ("gtcci", "https://gtcci.org/voters-list/"), ("ppma", "https://ppma.org.pk/members/"), ("pfva", "https://pfva.net/members-list-and-contact-details/"), ("oicci", "https://www.oicci.org/members-directory/"), ("paapam", "https://paapam.com/members-a-e"), ("simap", "https://simap.org.pk/members-directory/"), ("ptta", "https://pakistantanners.org/member_directory.html")):
            x = page(o, nom, u).decode("utf-8", "replace"); rangs(o, x, 2); L = list(dict.fromkeys(re.findall(r"href=[\"']([^\"']+\.(?:pdf|xlsx?|csv))", x)))[:8]; o.append(f"   pdf {L} ; mots {len(txt(x).split())}")
        return o
    def ab():
        return pdfs("abad", ["https://abad.com.pk/wp-content/uploads/2026/11/LIST-ABAD-MEMBERS-AS-ON-28-11-2026.pdf"]) + pdfs("ptea", ["https://cdn.shopify.com/s/files/1/1062/0823/1584/files/List_of_Members.pdf"])
    def sur(z):
        try:
            return "\n".join(z())
        except Exception as e:
            return f"[{z.__name__}] erreur {type(e).__name__} {str(e)[:200]}"
    with ThreadPoolExecutor(12) as ex:
        for o in ex.map(sur, (gh, t, m, ab)):
            print(o, flush=True)


def recolte(R):
    raise RuntimeError("pk : pas encore de lecture")
