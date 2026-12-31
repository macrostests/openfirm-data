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
    for ty, ca in (("archive", "results-tender"), ("archive", "results-quotation"), ("results", "tender"), ("results", "quotation"), ("archive", "direct-negotiations")):
        u = f"{P}procurements/fetch?type={ty}&category={ca}&itemsPerPage=100"; print("==", ty, ca, R.permis(u))
        j = js(u)
        if not j:
            continue
        h = j.pop("html", ""); print("  ", {k: v for k, v in j.items() if isinstance(v, int)}, len(h), "sdn", len(re.findall("(?i)sdn", h)), "numéros", len(re.findall(r"\b\d{12}\b|\b\d{3,7}-[A-Z]\b", h)))
        t = [q.strip() for q in re.findall(r">([^<]+)<", h) if q.strip()]; c = collections.Counter(t); print("  étiquettes", [(k[:40], n) for k, n in c.most_common(40) if n >= 40 and not re.search("(?i)sdn|bhd", k)])
        i = h.lower().find("sdn"); z = re.sub(r"\s+", " ", re.sub(r'(?:class|style|d)="[^"]*"', "", h)); i = z.lower().find("sdn"); print("  gabarit", re.sub(r">[^<]*(?i:sdn|enterprise|trading|bhd)[^<]*<", ">NOM<", z[max(0, i - 1300):i + 500]), flush=True)
    A = "https://ecos.st.gov.my/ReportAdmin-portlet/html/reportcustom/ajax/getSenaraiKontraktorBerdaftar.jsp"; print("== ecos", R.permis(A))
    if R.permis(A):
        for q in ({}, {"P_NEGERI": "Perlis"}, {"P_KONTRAKTOR": "Kontraktor Perkhidmatan Elektrik"}):
            q = {**{k: "" for k in ("P_PEJABATST", "P_KONTRAKTOR", "P_SYARIKAT", "P_SSM", "P_NEGERI", "P_NAMA", "P_SIJIL")}, **q}
            c, t, b = _lire(R, A + "?" + urllib.parse.urlencode(q)); x = b.decode("utf-8", "replace") if isinstance(b, bytes) else b
            print("  ", c, len(x), "tr", x.count("<tr"), "th", [re.sub(r"<[^>]+>|\s+", " ", v).strip()[:40] for v in re.findall(r"(?is)<th[^>]*>(.*?)</th>", x)][:16], re.sub(r">[^<]*[A-Za-z0-9]{4}[^<]*<", ">T<", re.sub(r"\s+", " ", x[-700:])), flush=True)
    for w in ("senarai-pemegang-sijil-mesti", "senarai-pemegang-sijil-gmp", "senarai-pemegang-sijil-penyenaraian-homebased-food", "senarai-terkini"):
        x = page("https://hq.moh.gov.my/fsq/" + w); i = x.find("itemprop"); print("  ", re.findall(r"(?i)<iframe[^>]*>", x)[:3], _texte(x.encode())[1][-1500:-900], [q for q in liens(x, r"(?i)dl\.php|drive|docs\.g|fosim|\.pdf|\.xls")][:14], re.search("(?i)404|tidak dijumpai", x) is not None)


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
