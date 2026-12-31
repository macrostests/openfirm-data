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
    T = "https://teduh.kpkt.gov.my"
    for f, m in (("SenaraiProjekBerlesen-BJOnCLjZ.js", "URLSearchParams"), ("SemakanLesenPermit-NRDmmFzG.js", "search_type"), ("SemakanStatusKemajuan-TBpPynHU.js", "/api/projek-swasta")):
        k = _lire(R, T + "/build/assets/" + f)[2].decode("utf-8", "replace")
        for q in list(re.finditer(re.escape(m), k))[:3]:
            print("  ", f[:12], k[max(0, q.start() - 300):q.end() + 500].replace("\n", " "))
    for u in ("/api/developer-swasta?page=1&per_page=100", "/api/semakan-lesen-permit?page=1&per_page=100&q=&search_type=pemaju", "/api/projek-swasta?page=1&per_page=100", "/api/pemaju-digulung?page=1&per_page=100", "/api/pemaju-dibubarkan?page=1&per_page=100", "/api/portal/projects?page=1&per_page=100"):
        print("==", u, forme(js(T + u)), flush=True)
    # marchés
    x = page("https://myprocurement.treasury.gov.my/archive/results-tender"); z = re.sub(r"\s+", " ", x); i = z.find("Pilih semua"); i = i if i > 0 else z.find("dari hasil carian")
    ii = z.find("Paparan:"); print("  avant", re.sub(r">[^<{]{40,}<", ">T<", z[max(0, ii - 7000):ii + 3500]), flush=True)
    # MOTAC
    x = page("https://www.motac.gov.my/kategori-semakan-new/agensi-pelancongan-tobtab/"); z = re.sub(r"\s+", " ", x)
    for q in list(re.finditer(r"action['\"]?\s*[:=,]\s*['\"][a-z_]+|load.?more|paged|semakan[-_]\w+", z))[:25]:
        print("   ..", re.sub(r">[^<]*<", "><", z[max(0, q.start() - 60):q.end() + 120]))
    i = z.lower().find("sdn"); print("  carte", squelette(z, i, 700, 1200))
    # ECOS
    x = page("https://ecos.st.gov.my/ms/esenarai"); z = re.sub(r"\s+", " ", x); print("  ", [(p[:260], q) for p, q in re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>\s*(?:<span>)?\s*(Senarai[^<]+)<', x)], re.findall(r"(?i)<(?:input|select)[^>]*>", z)[:20], re.findall(r'(?i)<iframe[^>]*>', z))
    # FSQ
    x = page("https://hq.moh.gov.my/fsq/mesti"); print("  ", [q for q in liens(x, r"(?i)senarai|sijil|mesti|premis|\.pdf|\.xls") if "makmal" not in q[0]])
    x = page("https://hq.moh.gov.my/fsq/senarai-pemegang-sijil-trust-mycatering"); print("  ", x.count("<tr"), liens(x, r"(?i)\.pdf|\.xls|drive|docs\.g")[:10])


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
