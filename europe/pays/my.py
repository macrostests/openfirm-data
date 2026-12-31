import collections, html, re, time, urllib.error, urllib.parse, urllib.request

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
    def scripts(u, mots, forme=True, prof=6):
        c, t, b = _lire(R, u); print("==", u, c, t, len(b), b if isinstance(b, str) else "", flush=True)
        if c != 200:
            return ""
        x, tx = _texte(b); print("  texte", tx[:900])
        if forme:
            for f in re.findall(r"(?is)<form.*?</form>", x)[:4]:
                print("  form", re.sub(r"\s+", " ", " ".join(re.findall(r"(?is)<(?:form|input|select|button)[^>]*>", f)))[:900])
                print("  options", [o[:40] for o in re.findall(r"(?is)<option[^>]*>", f)][:25])
        S = [urllib.parse.urljoin(u, html.unescape(q)) for q in re.findall(r'<script[^>]+src="([^"]+)"', x)]; h = urllib.parse.urlsplit(u).netloc
        S = [q for q in S if urllib.parse.urlsplit(q).netloc.endswith(h.split(".", 1)[1]) and not re.search(r"jquery|bootstrap|swiper|slick", q)]; print("  scripts", S[:12])
        for q in S[:prof]:
            c, t, j = _lire(R, q)
            if c == 200:
                j = j.decode("utf-8", "replace"); print("   js", q[-60:], len(j), sorted({m[:140] for m in re.findall(mots, j)})[:40], flush=True)
        for m in re.findall(r"(?is)<script(?![^>]*src)[^>]*>(.*?)</script>", x)[:12]:
            if re.search(r"ajax|fetch\(|axios|captcha", m):
                print("   js page", re.sub(r"\s+", " ", m)[:900])
        return x
    API = r"""["'`][^"'`\s]*(?:api/|/inquir|search|captcha|\.json|https://)[^"'`\s]*["'`]"""
    scripts("https://liststg.mydata-ssm.com.my/", API)
    scripts("https://sst01.customs.gov.my/account/inquiry", API)
    scripts("https://myehalal.halal.gov.my/portal-halal/v1/index.php?data=ZGlyZWN0b3J5L2luZGV4X2RpcmVjdG9yeTs7Ozs=", API, prof=2)
    scripts("https://www.labuanfsa.gov.my/areas-of-business/labuan-structures/labuan-companies/labuan-company-search", API, prof=2)
    scripts("https://e-insolvensi.mdi.gov.my/", API, prof=2)
    x = _texte(_lire(R, "https://data.gov.my/data-catalogue")[2] or b"")[0]
    I = sorted(set(re.findall(r"/data-catalogue/([a-z0-9_]+)", x))); print("== catalogue", len(I), [i for i in I if re.search(r"compan|licen|regist|lookup|premise|business|entit|syarikat|operator|firm|supplier|procure|tender|pharma|factory|coop", i)], flush=True)
    for u, m in [("https://www.skm.gov.my/", r"(?i)senarai|direktori|statistik|daftar"), ("https://www.st.gov.my/", r"(?i)list|regist|direct|contractor"), ("https://www.mida.gov.my/", r"(?i)list|director"), ("https://mysst.customs.gov.my/", r"(?i)list|regist|status")]:
        x = _texte(_lire(R, u)[2] or b"")[0]; L = {(html.unescape(a)[:130], re.sub(r"<[^>]+>|\s+", " ", t).strip()[:50]) for a, t in re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', x)}
        print("== liens", u, [q for q in L if re.search(m, q[0] + q[1])][:35], flush=True)
    c, t, b = _lire(R, "https://archive.data.gov.my/robots.txt", permis=False); print("archive robots", c, t, b[:300], flush=True)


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
