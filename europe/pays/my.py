import collections, html, json, re, time, urllib.error, urllib.parse, urllib.request

SSM = "https://www.ssm.com.my/Pages/Services/Other-Services/"


def _lire(R, u, n=None, permis=True):
    if permis and not R.permis(u):
        return None, "", "robots"
    time.sleep(1.2)
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=90) as r:
            return r.status, r.headers.get("Content-Type"), r.read(n) if n else r.read()
    except urllib.error.HTTPError as e:
        return e.code, "", b""
    except Exception as e:
        return None, "", f"{type(e).__name__} {str(e)[:120]}"


def _texte(b):
    x = b.decode("utf-8", "replace"); t = re.sub(r"(?is)<(script|style).*?</\1>", " ", x)
    return x, re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))


def sonde(R):
    def liens(x, m):
        return sorted({(html.unescape(p)[:170], re.sub(r"<[^>]+>|\s+", " ", q).strip()[:50]) for p, q in re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', x) if re.search(m, p + q)})
    def page(u):
        c, t, b = _lire(R, u); print("==", u, c, t, len(b), b if isinstance(b, str) else "", flush=True)
        return _texte(b)[0] if c == 200 else ""
    def squelette(x, i, av=200, ap=1500):
        return re.sub(r"\s+", " ", re.sub(r">[^<]*[A-Za-z0-9]{3}[^<]*<", ">T<", x[max(0, i - av):i + ap]))
    def js(u):
        c, t, b = _lire(R, u)
        if c != 200:
            print("==", u, c, b if isinstance(b, str) else b[:150], flush=True); return None
        try:
            return json.loads(b)
        except Exception:
            print("==", u, "pas du JSON", b[:80], flush=True)
    def forme(o, k=0):
        if isinstance(o, dict):
            return {q: (forme(v, k + 1) if k < 3 else type(v).__name__) for q, v in list(o.items())[:40]}
        if isinstance(o, list):
            return [len(o)] + ([forme(o[0], k + 1)] if o else [])
        return o if isinstance(o, int) and k < 3 else type(o).__name__
    import http.cookiejar
    P = "https://myprocurement.treasury.gov.my/"
    x = page(P + "archive/results-tender"); z = re.sub(r"\s+", " ", x); i = z.find("function procurements()"); print("  JS", z[i:i + 6500], flush=True)
    # ECOS : formulaire des paramètres, puis une recherche vide
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); op.addheaders = list(R.UA.items())
    B = "https://ecos.st.gov.my/ms/senarai-kontraktor-elektrik-berdaftar"; x = op.open(B, timeout=90).read().decode("utf-8", "replace")
    u = re.search(r'\$\.get\("([^"]+RESOURCE_PARAM_FORM[^"]*)"', x).group(1); time.sleep(1.2)
    try:
        j = op.open(u + "&uiId=2", timeout=90).read().decode("utf-8", "replace"); j = json.loads(j); print("== ecos", j.get("path"), [re.sub(r"\s+", " ", q.get("element", ""))[:700] for q in j["output"]], flush=True)
    except Exception as e:
        print("== ecos", type(e).__name__, str(e)[:100])
    # MOTAC
    for k in ("agensi-pelancongan-tobtab", "agensi-pelancongan-umrah", "hotel-berdaftar", "penggredan-hotel"):
        time.sleep(1.2)
        try:
            j = json.loads(urllib.request.urlopen(urllib.request.Request("https://www.motac.gov.my/wp-admin/admin-ajax.php", data=urllib.parse.urlencode({"action": "motac_semakan_filter", "kategori": k, "search": "", "negeri": "", "klasifikasi": "", "jenis": "", "page": 2, "per_page": 200}).encode(), headers=R.UA), timeout=90).read())
            d = j.get("data") or {}; h = d.get("html", ""); print("== motac", k, R.permis("https://www.motac.gov.my/wp-admin/admin-ajax.php"), j.get("success"), d.get("total"), d.get("showing"), "cartes", h.count('class="motac-card"'), collections.Counter(re.findall(r'class="([^"]+)"', h)).most_common(20), flush=True)
        except Exception as e:
            print("== motac", k, type(e).__name__, str(e)[:100], flush=True)
    # FSQ
    for w in ("senarai-pemegang-sijil-trust-mycatering", "senarai-pemegang-sijil-mesti", "senarai-pemegang-sijil-gmp", "senarai-pemegang-sijil-haccp", "senarai-premis-mendapat-pengiktirafan-bess"):
        x = page("https://hq.moh.gov.my/fsq/" + w); print("  ", [q[0] for q in liens(x, r"dl\.php")])
        for q in sorted({q[0] for q in liens(x, r"dl\.php.*xls")})[:1]:
            c, t, d = _lire(R, "https://hq.moh.gov.my" + q.replace(" ", "%20"))
            if c == 200:
                import io
                for nom, f in R.pd.read_excel(io.BytesIO(d), sheet_name=None, header=None, dtype=str).items():
                    print("   ", f.shape, [str(v)[:25] for v in f.iloc[:6].values.ravel() if isinstance(v, str) and not re.search(r"(?i)sdn|bhd|\d{4}|enterprise", v)][:16])
    x = page("https://hq.moh.gov.my/fsq/"); print("  ", [q[0] for q in liens(x, r"(?i)senarai|pemegang")])


def _pdf(b):
    import subprocess
    open("/tmp/s.pdf", "wb").write(b)
    try:
        import pypdf
    except ImportError:
        subprocess.run(["python3", "-m", "pip", "install", "-q", "pypdf"], check=False); import pypdf
    r = pypdf.PdfReader("/tmp/s.pdf"); T = [p.extract_text() or "" for p in r.pages[:40]]
    print("  pages", len(r.pages), "caractères", sum(map(len, T)))
    L = [l for t in T for l in t.splitlines()]; print("  lignes", len(L), "avec numéro", sum(bool(re.search(r"\b\d{12}\b|\d{1,7}-[A-Z]\b", l)) for l in L), "Sdn", sum("SDN" in l.upper() for l in L))
    print("  en-tête", [l[:150] for l in L[:12] if not re.search(r"(?i)sdn|bhd|\d{5}", l)])
    print("  formes", collections.Counter(re.sub(r"[A-Za-z&.()'/,-]+(?:\s+[A-Za-z&.()'/,-]+)*", "a", re.sub(r"\d", "9", l))[:60] for l in L).most_common(8))


def recolte(R):
    raise RuntimeError("my : pas encore de lecture")
