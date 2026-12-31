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
    API = r"""["'`][^"'`\s]*(?:api/|/inquir|captcha|https://)[^"'`\s]*["'`]"""
    scripts("https://dkoop.skm.gov.my/MakKopDaftar/", API)
    scripts("https://sst01.customs.gov.my/", API)
    c, t, b = _lire(R, "https://sst01.customs.gov.my/account/inquiry"); print(_texte(b or b"")[0][:1800] if isinstance(b, bytes) else b)
    H = "https://myehalal.halal.gov.my/portal-halal/v1/index.php?data=ZGlyZWN0b3J5L2luZGV4X2RpcmVjdG9yeTs7Ozs="
    for q in ({"negeri": "01", "category": "PE", "cari": ""}, {"negeri": "", "category": "", "cari": "sdn"}):
        time.sleep(1.5)
        try:
            with urllib.request.urlopen(urllib.request.Request(H, data=urllib.parse.urlencode(q).encode(), headers=R.UA), timeout=120) as r:
                x, tx = _texte(r.read())
            print("== halal", q, len(x), "sdn", len(re.findall(r"(?i)sdn", tx)), [tx[m.start() - 60:m.end() + 40] for m in re.finditer(r"(?i)syarikat \(|produk \(|page|total|jumlah|records", tx)][:8], {re.sub(r"[A-Za-z0-9+/=]{30,}", "~", m)[:160] for m in re.findall(r"(?:href|onclick)=\"([^\"]*(?:page|data=)[^\"]*)\"", x, re.I)}, flush=True)
            i = x.lower().find("sdn"); print("  gabarit", re.sub(r">[^<]*[A-Za-z]{3}[^<]*<", ">T<", x[max(0, i - 1500):i + 1200]))
        except Exception as e:
            print("== halal", type(e).__name__, str(e)[:100], flush=True)
    for n in ("manufacturers", "wholesalers", "importers"):
        c, t, b = _lire(R, f"https://api.data.gov.my/data-catalogue?id=pharmaceutical_{n}&limit=5"); print("== pharma", n, c, (list(json.loads(b)[0]) if c == 200 else b), flush=True)
        c, t, b = _lire(R, f"https://data.gov.my/data-catalogue/pharmaceutical_{n}"); print(set(re.findall(r"https://storage[^\"\\]+", b.decode("utf-8", "replace"))) if c == 200 else c)
    for u in """https://teduh.kpkt.gov.my/ https://teduh.kpkt.gov.my/pemaju-swasta https://teduh.kpkt.gov.my/project-swasta https://ecos.st.gov.my/ https://ipsk.span.gov.my/ https://www.span.gov.my/ https://mdec.my/malaysiadigital/companies https://mdec.my/ https://myprocurement.treasury.gov.my/ https://myprocurement.treasury.gov.my/results/tender https://www.myhijau.my/ https://dir.myhijau.my/ https://pukonsa.sabah.gov.my/ https://upkj.sarawak.gov.my/ https://mmdr.mda.gov.my/ https://medcast.mda.gov.my/ https://portal.mda.gov.my/ https://www.hrdcorp.gov.my/ https://fosim.moh.gov.my/ https://hq.moh.gov.my/fsq/ https://www.motac.gov.my/ https://www.kpdn.gov.my/ https://www.bnm.gov.my/ https://www.sc.com.my/ https://www.bursamalaysia.com/ https://www.mpob.gov.my/ https://www.dosh.gov.my/ https://www.apad.gov.my/ https://www.sarawak.gov.my/ https://catalog.sarawak.gov.my/ https://www.smecorp.gov.my/ https://www.mia.org.my/ https://search.myipo.gov.my/ https://www.fmm.org.my/ https://www.selangor.gov.my/ https://tenderselangor.gov.my/ https://perolehan.penang.gov.my/""".split():
        c, t, b = _lire(R, u, 2000000)
        if not isinstance(b, bytes) or c != 200:
            print("autre", u, c, str(b)[:120], flush=True); continue
        x, tx = _texte(b); L = {(html.unescape(p)[:120], re.sub(r"<[^>]+>|\s+", " ", q).strip()[:40]) for p, q in re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', x)}
        print("autre", u, c, len(b), "captcha" in x.lower(), tx[:100], [q for q in L if re.search(r"(?i)senarai|director|direktori|search|semak|list|pemaju|keputusan|result", q[0] + q[1])][:14], flush=True)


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
