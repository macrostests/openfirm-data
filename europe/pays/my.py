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
    x = page("https://teduh.kpkt.gov.my/")
    for q in re.findall(r'src="([^"]+\.js)"', x)[:3]:
        c, t, j = _lire(R, urllib.parse.urljoin("https://teduh.kpkt.gov.my/", q)); j = j.decode("utf-8", "replace") if c == 200 else ""
        print("  js", q, len(j), sorted({m for m in re.findall(r"""["'`][^"'`\s]*(?:api|pemaju|https://)[^"'`\s]*["'`]""", j) if len(m) < 140})[:70], flush=True)
        for m in list(re.finditer(r"/api/|captcha|Authorization", j))[:14]:
            print("    ..", j[max(0, m.start() - 90):m.end() + 130].replace("\n", " "))
    # SST
    j = _lire(R, "https://sst01.customs.gov.my/main-es2015.a8347755640f55c3bf70.js")[2]; j = j.decode("utf-8", "replace") if isinstance(j, bytes) else ""
    for m in list(re.finditer(r"(?i)[a-z]*inquiry[a-z]*\(", j))[:12]:
        print("  sst", j[max(0, m.start() - 60):m.end() + 260].replace("\n", " "), flush=True)
    # résultats des marchés
    for u in ("https://myprocurement.treasury.gov.my/results/tender", "https://myprocurement.treasury.gov.my/archive/results-tender", "https://myprocurement.treasury.gov.my/archive/results-quotation"):
        x = page(u); print("  ", liens(x, r"page=|results/|archive/")[:15]); print("  th", re.findall(r"(?is)<th[^>]*>(.*?)</th>", x)[:12], "sdn", len(re.findall("(?i)sdn", x)), "wire", re.findall(r"wire:[a-z.]+=\"[^\"]{0,60}", x)[:8])
        print("  jsn", re.findall(r"(?i)no\.? ?(?:pendaftaran|syarikat|ssm)[^<]{0,40}", x)[:4], [p[:120] for p in re.findall(r"(?i)(?:jumlah|daripada|showing|results)[^<]{0,60}", re.sub(r"<script.*?</script>", "", x, flags=re.S))][:8])
        i = x.lower().find("sdn"); print("  gab", squelette(x, i, 900, 600))
    # halal
    x = page("https://myehalal.halal.gov.my/portal-halal/v1/index.php?data=ZGlyZWN0b3J5L2luZGV4X2RpcmVjdG9yeTs7Ozs=")
    i = x.find("function do_menu1"); print("  menu", re.sub(r"\s+", " ", x[i:i + 600])); M = sorted(set(re.findall(r"do_menu1\('([^']+)','(\w+)'", x))); print("  ", [(p, y) for p, y in M][:3], [y for _, y in M])
    for p, y in M[:12]:
        for sep in ("&ty=",):
            z = _lire(R, "https://myehalal.halal.gov.my/portal-halal/v1/" + html.unescape(p) + sep + y); 
            if z[0] == 200:
                v, tv = _texte(z[2]); print("   ", y, len(v), "sdn", len(re.findall("(?i)sdn", tv)), re.findall(r"(?i)fatal|total[^<]{0,30}|page[^<]{0,20}", tv)[:4], flush=True)
    # divers
    x = page("https://www.motac.gov.my/semakan"); print("  ", liens(x, r"semakan|senarai")[:40])
    x = page("https://hq.moh.gov.my/fsq/"); print("  ", liens(x, r"(?i)senarai|mesti|haccp|gmp")[:40])
    x = page("https://www.myhijau.my/directory/category"); print("  ", liens(x, r"directory")[:20])
    x = page("https://mdec.my/malaysiadigital/companies"); print("  ", liens(x, r"(?i)compan|list")[:20])
    x = page("https://ecos.st.gov.my/ms/senarai-pendaftaran"); print("  ", len(re.findall("(?i)captcha", x)), liens(x, r"(?i)senarai|kontraktor")[:12])
    for n in ("manufacturers", "wholesalers", "importers"):
        c, t, b = _lire(R, f"https://storage.data.gov.my/healthcare/pharmaceutical_{n}.csv")
        if c == 200:
            import io
            d = R.pd.read_csv(io.BytesIO(b), dtype=str); print("== pharma", n, d.shape, list(d.columns), [d[k].nunique() for k in d.columns])
        else:
            print("== pharma", n, c, b)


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
