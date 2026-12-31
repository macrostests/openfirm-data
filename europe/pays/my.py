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
    for h in ("https://www.ssm.com.my", "https://ssm.com.my"):
        c, t, b = _lire(R, h + "/robots.txt", permis=False); print("robots", h, c, t, len(b), (b[:500] if isinstance(b, bytes) and "html" not in (t or "") else str(b)[:150]), flush=True)
    P = []
    for u in [SSM + "Status-308550.aspx", SSM + "Notification-549.aspx", "https://ssm.com.my/Pages/Services/Other-Services/Status-308550.aspx", "https://www.ssm.com.my/bm/Pages/Quick_Link/Status-308_550.aspx"]:
        c, t, b = _lire(R, u); print("page", u, c, t, len(b), b if isinstance(b, str) else "", flush=True)
        if c == 200:
            x, tx = _texte(b); L = [urllib.parse.urljoin(u, html.unescape(q)) for q in re.findall(r'href="([^"]+\.(?:pdf|xlsx?|zip|csv)[^"]*)"', x, re.I)]
            print("  liens", len(L), L[:25], L[-15:]); i = tx.lower().find("308"); print("  texte", tx[max(0, i - 200):i + 700]); P += L
    for u in ["https://ssm.com.my/Pages/Services/Other-Services/Status%20308550/26102026.pdf"]:
        c, t, b = _lire(R, u); print("pdf", c, t, len(b), flush=True)
        if c == 200 and b[:4] == b"%PDF":
            _pdf(b)
    A = """https://liststg.mydata-ssm.com.my/ https://data.gov.my/data-catalogue https://archive.data.gov.my/data/en_US/dataset?q=syarikat https://archive.data.gov.my/data/api/3/action/package_search?q=syarikat&rows=100
https://archive.data.gov.my/data/api/3/action/package_search?q=company&rows=100 https://archive.data.gov.my/data/api/3/action/package_search?q=lesen&rows=100 https://www.ssm-einfo.my/ https://mysst.customs.gov.my/ https://sst01.customs.gov.my/account/inquiry https://www.halal.gov.my/v4/
https://myehalal.halal.gov.my/portal-halal/v1/index.php?data=ZGlyZWN0b3J5L2luZGV4X2RpcmVjdG9yeTs7Ozs= https://www.eperolehan.gov.my/ https://www.labuanfsa.gov.my/areas-of-business/labuan-structures/labuan-companies/labuan-company-search https://www.motac.gov.my/en/check/tobtab https://www.mdi.gov.my/ https://e-insolvensi.mdi.gov.my/
https://lom.agc.gov.my/ https://www.skm.gov.my/ https://www.st.gov.my/ https://www.mcmc.gov.my/en/legal/registers https://www.matrade.gov.my/directory-hub https://www.moe.gov.my/ https://www.jtksm.gov.my/ https://quest3plus.bpfk.gov.my/pmo2/index.php https://www.mida.gov.my/ https://www.miti.gov.my/ https://www.doe.gov.my/""".split()
    for u in A:
        c, t, b = _lire(R, u, 3000000)
        if not isinstance(b, bytes):
            print("autre", u, c, b, flush=True); continue
        x, tx = _texte(b); print("autre", u, c, t, len(b), "captcha" in x.lower(), tx[:200], flush=True)
        if "package_search" in u and c == 200:
            import json
            try:
                j = json.loads(b)["result"]; print("   ", j["count"], [(d["name"][:60], [r.get("format") for r in d["resources"]][:3]) for d in j["results"]])
            except Exception as e:
                print("   ", type(e).__name__)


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
