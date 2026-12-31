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
    # TEDUH
    T = "https://teduh.kpkt.gov.my/build/assets/"; j = _lire(R, T + "main-BTEUNtlp.js")[2].decode("utf-8", "replace")
    F = sorted(set(re.findall(r"[A-Za-z0-9_-]+-[A-Za-z0-9_-]{8}\.js", j))); print("== teduh morceaux", len(F), F[:120], flush=True)
    A = sorted(set(re.findall(r'path:"([^"]+)"', j))); print("  chemins", A[:90])
    for f in [f for f in F if re.search(r"(?i)pemaju|swasta|projek|muat|semak|senarai", f)][:14]:
        c, t, k = _lire(R, T + f); k = k.decode("utf-8", "replace") if c == 200 else ""
        print("  ", f, len(k), sorted({m[:150] for m in re.findall(r"""["'`](?:https?:/)?/[^"'`]*["'`]""", k)})[:14], "captcha" in k.lower(), [k[max(0, m.start() - 60):m.end() + 160] for m in re.finditer(r"/api/", k)][:3], flush=True)
    # résultats des marchés
    x = page("https://myprocurement.treasury.gov.my/results/tender"); z = re.sub(r"\s+", " ", x)
    for m in list(re.finditer(r"fetch\(|axios|x-data=|Livewire|/api/|\.json|\.get\(", z))[:14]:
        print("   ..", z[max(0, m.start() - 80):m.end() + 260])
    i = z.find("<main"); print("  corps", squelette(z, i, 0, 5000)); print("  scripts", re.findall(r'src="([^"]+)"', x)[:12])
    print("  texte", _texte(x.encode())[1][-900:])
    for u in ("agensi-pelancongan-tobtab", "hotel-berdaftar", "agensi-pelancongan-umrah"):
        x = page("https://www.motac.gov.my/kategori-semakan-new/" + u + "/"); tx = _texte(x.encode())[1]; i = tx.lower().find("sdn")
        print("  sdn", len(re.findall("(?i)sdn", tx)), "tr", x.count("<tr"), "th", [re.sub("<[^>]+>", "", q)[:30] for q in re.findall(r"(?is)<th[^>]*>(.*?)</th>", x)][:14], liens(x, r"page|\?")[:12], re.findall(r"(?i)(?:jumlah|total|showing|paparan)[^<]{0,50}", tx)[:5], "ajax", re.findall(r"[^\"' ]*admin-ajax[^\"' ]*|wpDataTable\w*|tablepress\w*|[^\"' ]*wp-json[^\"' ]*", x)[:8], flush=True)
        for g in re.findall(r"(?is)<form.*?</form>", x)[:5]:
            print("  form", re.sub(r"\s+", " ", " ".join(re.findall(r"(?is)<(?:form|input|select|button)[^>]*>", g)))[:500])
    for u in ("mesti", "gmp", "haccp"):
        x = page("https://hq.moh.gov.my/fsq/" + u); print("  ", liens(x, r"(?i)\.pdf|\.xls|senarai|drive|docs\.google")[:16])
    x = page("https://ecos.st.gov.my/ms/senarai-pendaftaran"); tx = _texte(x.encode())[1]; print("  ", tx[:900], x.count("<tr"), re.findall(r"(?i)<(?:input|select|iframe|form)[^>]*>", x)[:14])
    x = page("https://ecos.st.gov.my/ms/esenarai"); tx = _texte(x.encode())[1]; print("  ", tx[:900], x.count("<tr"), re.findall(r"(?i)<(?:input|select|iframe|form)[^>]*>", x)[:14], liens(x, "(?i)senarai|list|kontraktor")[:20])
    x = page("https://mia.org.my/members-firm-search/"); print("  ", re.findall(r"(?i)<(?:iframe|form)[^>]*>", x)[:6], liens(x, "(?i)firm|search")[:10])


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
