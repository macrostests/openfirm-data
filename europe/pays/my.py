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
    def net(z):
        return re.sub(r">[^<{]{45,}<", ">T<", re.sub(r"JSON\.parse\('.*?'\)", "JSON", re.sub(r'(?:class|style|d)="[^"]*"', "", re.sub(r"\s+", " ", z))))
    P = "https://myprocurement.treasury.gov.my/"
    x = page(P + "archive/results-tender"); z = net(x); i = z.find("procurement_number"); ii = z.find("Paparan:")
    print("  A", z[max(0, i - 1800):i + 300]); print("  B", z[max(0, ii - 3500):ii + 2500], flush=True)
    c, t, k = _lire(R, P + "build/assets/app-BpZ3Pvt8.js"); k = k.decode("utf-8", "replace") if c == 200 else ""; print("  js", len(k), sorted(set(re.findall(r"""["'`]/[a-z][^"'`\s]{3,80}["'`]""", k)))[:40])
    for u in ("archive/results-tender?page=1", "archive/results-tender?procurement_number=&per_page=100&page=2", "archive/results-tender?perPage=100"):
        x = page(P + u); print("   ", u, len(re.findall("(?i)sdn", x)), re.findall(r"dari\s+(?:<[^>]+>\s*)*[\d,]+[^<]{0,30}|[\d,]+\s*hasil", x)[:4])
    # MOTAC
    x = page("https://www.motac.gov.my/kategori-semakan-new/agensi-pelancongan-tobtab/"); z = re.sub(r"\s+", " ", x)
    for m in re.findall(r"(?is)<script[^>]*>(.*?)</script>", z):
        if "motac" in m and re.search(r"ajax|fetch", m) and "semakan" in m:
            print("  js", len(m), [m[max(0, q.start() - 250):q.end() + 450] for q in re.finditer(r"ajax\(|fetch\(|FormData\(", m)][:4])
    print("  fichiers", [q for q in re.findall(r'src=[\'"]([^\'"]+\.js[^\'"]*)', z) if "semakan" in q]); i = z.find("motac-semakan-container\""); print("  bloc", net(z[i - 100:i + 4500])); i = z.find("motac-card-list"); 
    print("  pagination", [z[q.start() - 80:q.end() + 300] for q in re.finditer(r"class=\"[^\"]*pagin[^\"]*\"", z)][:4], "data-", sorted(set(re.findall(r"data-(?:total|page|max|term|category|per)[a-z-]*=\"[^\"]*\"", z)))[:20], flush=True)
    # ECOS
    x = page("https://ecos.st.gov.my/ms/senarai-kontraktor-elektrik-berdaftar"); z = re.sub(r"\s+", " ", x)
    print("  champs", re.findall(r"(?i)<(?:input|select|option|button)[^>]*>", z)[:60]); print("  js", [m[:3500] for m in re.findall(r"(?is)<script[^>]*>(.*?)</script>", z) if "pathajax" in m][:3], "captcha" in x.lower(), flush=True)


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
