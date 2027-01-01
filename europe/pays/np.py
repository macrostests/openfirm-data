"""Népal : essais des sources officielles."""
import re, json, html, urllib.parse


def voir(R, P, u, n=600, motif=None, **k):
    try:
        c, e, b = P.lire(u, timeout=40, **k)
    except R.Refus as x:
        print("REFUS", u, x, flush=True); return None
    except Exception as x:
        print("ERR", u, type(x).__name__, str(x)[:150], flush=True); return None
    print("\n==", c, e.get("Content-Type"), len(b), u, flush=True)
    t = b.decode("utf-8", "replace")
    if "html" in (e.get("Content-Type") or ""):
        L = re.findall(r'(?s)<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', t)
        L = [(re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", html.unescape(q))).strip()[:70], l[:160]) for l, q in L]
        L = [q for q in dict.fromkeys(L) if re.search(motif or "(?i)compan|कम्पनी|list|सूची|विवरण|search|data|industr|उद्योग|licen|agenc|download|report|pan", q[0] + q[1])]
        print(re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", re.sub("(?s)<(script|style).*?</\\1>", " ", t)))[:n]); print("liens", L[:45]); print("scripts", re.findall(r'src=["\']([^"\']+?[.]js[^"\']*)', t)[-4:])
    else:
        print(t[:n])
    return b


def js(R, P, base, motif):
    """Adresses appelées par les scripts d'un site."""
    try:
        x = P.lire(base, timeout=40)[2].decode("utf-8", "replace")
    except Exception as e:
        print("ERR", base, e); return
    L = re.findall(r'(?:src|href)=["\']([^"\']+?[.]js[^"\']*)', x); print("\n#### js", base, L)
    for l in L[-5:]:
        u = urllib.parse.urljoin(base, l)
        if urllib.parse.urlsplit(u).netloc != urllib.parse.urlsplit(base).netloc:
            continue
        try:
            t = P.lire(u)[2].decode("utf-8", "replace")
        except Exception as e:
            print("ERR", u, e); continue
        q = sorted(set(re.findall(r'["\'`](https?://[^"\'`\s]{6,120}|/?[\w$/{}.-]*(?:' + motif + r')[\w$/{}.?=&-]*)["\'`]', t, re.I)))
        print(len(t), u, [z for z in q if not re.search("w3.org|reactjs|angular|github", z)][:220]); print("captcha", re.findall(r'.{60}captcha.{60}', t, re.I)[:5])


def sonde(R):
    P = R.Poli()
    js(R, P, "https://camis.ocr.gov.np/", "search|compan|public|verif|api")
    js(R, P, "https://company.ocr.gov.np/", "search|compan|public|verif|api")
    js(R, P, "https://www.bolpatra.gov.np/egp/", "search|public|bidder|supplier|contract|award|api|vendor")
    js(R, P, "https://imis.doind.gov.np/", "search|public|industr|api|verif")
    js(R, P, "https://blacklist.ppmo.gov.np/", "search|public|black|api")
    for u in """https://application.ocr.gov.np/faces/CompanyDetails.jsp
https://ird.gov.np/pan-search/
https://swc.org.np/pages/391
https://www.taan.org.np/member
https://nta.gov.np/page/licensee-list
https://doind.gov.np/category/industrial-statistics
https://tourismdepartment.gov.np/category/report/
https://tourismdepartment.gov.np/category/downloads/
https://hrms.tourismdepartment.gov.np/
https://dofe.gov.np/category/downloads/
https://feims.dofe.gov.np/
https://copomis.gov.np/
https://www.copomis.gov.np/
https://api.opendatanepal.com/api/3/action/package_search?q=company&rows=40
https://kathmandupost.com/money/2020/10/12/tax-authority-tells-nearly-30-000-taxpayers-to-submit-tax-details-or-face-de-registration
https://kathmandupost.com/money/2017/11/16/well-known-firms-on-tax-defaulters-list""".split():
        voir(R, P, u, 1200, r"(?i)compan|कम्पनी|list|सूची|industr|उद्योग|agenc|pan|ird\.gov|pdf|xls|csv|member|hotel")
    for u in ("https://ocr.gov.np/", "https://ird.gov.np/", "https://www.fncci.org/", "https://tourismdepartment.gov.np/", "https://www.deoc.gov.np/", "https://doind.gov.np/"):   # tous les menus
        try:
            t = P.lire(u)[2].decode("utf-8", "replace"); print("\n@@", u, sorted(set(q.strip() for q in re.findall(r'href=["\']([^"\']+)', t) if re.search(r"categ|http|member|list|director|page", q) and not re.search(r"\.css|facebook|google|cdn", q)))[:110])
        except Exception as x: print(u, x)
    try:
        for r in json.loads(P.lire("https://data.humdata.org/api/3/action/package_search?q=nepal+manufacturing+companies&rows=5")[2])["result"]["results"]: print(r["title"], r.get("license_title"), [(q["name"], q["format"], q["url"]) for q in r["resources"]])
    except Exception as x: print(x)
    import subprocess
    for u in """https://ird.gov.np/public/pdf/1896651301.pdf https://ird.gov.np/public/pdf/810703284.pdf https://ird.gov.np/public/pdf/2064323966.pdf https://ird.gov.np/public/pdf/1788382863.pdf https://ird.gov.np/public/pdf/1770905334.pdf https://ird.gov.np/public/pdf/843316251.pdf https://ird.gov.np/public/pdf/2134552748.pdf https://ird.gov.np/public/pdf/45438501.pdf https://ird.gov.np/public/pdf/519013919.pdf https://ird.gov.np/public/pdf/2059158893.pdf https://ird.gov.np/public/pdf/16265341.pdf https://ird.gov.np/public/pdf/227216368.pdf https://ird.gov.np/public/pdf/637288139.pdf https://ird.gov.np/public/pdf/861943123.pdf https://ird.gov.np/public/pdf/171834033.pdf https://ird.gov.np/public/pdf/1227564380.pdf""".split():
        try:
            c, e, b = P.lire(u)
            open("/tmp/x.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/x.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace") if b[:4] == b"%PDF" else ""
            print(c, len(b), b[:4], u, "pages", t.count("\f"), "9 chiffres", len(set(re.findall(r"\b\d{9}\b", t))), re.sub(r"\s+", " ", t)[:250])
        except Exception as x: print("ERR", u, type(x).__name__, x)
