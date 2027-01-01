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


URL = "https://camis.ocr.gov.np/gateway/external/api/company-registration/search-company-details"


def cherche(P, nom="", num="", nep="", **k):
    c, e, b = P.lire(URL, data=json.dumps({"companyNameEnglish": nom, "companyNameNepali": nep, "companyRegistrationNumber": num, **k}).encode(), entetes={"Content-Type": "application/json", "Accept": "application/json", "Accept-Language": "en"}, timeout=180)
    try:
        j = json.loads(b)
    except ValueError:
        return c, None, b[:300]
    return c, j, len(b)


def ctx(t, motif, n=250, k=12):
    for m in list(re.finditer(motif, t))[:k]:
        print("  ..", t[max(0, m.start() - n):m.end() + n].replace("\n", " "))


def pdf(P, u, montre=0):
    import subprocess
    try:
        c, e, b = P.lire(u, timeout=300)
    except Exception as x:
        print("ERR", u, type(x).__name__, str(x)[:120]); return ""
    open("/tmp/x.pdf", "wb").write(b); t = ""
    if b[:4] == b"%PDF":
        subprocess.run(["pdftotext", "-layout", "/tmp/x.pdf", "/tmp/x.txt"]); t = open("/tmp/x.txt", encoding="utf8", errors="replace").read()
    L = [q for q in t.split("\n") if re.match(r"\s*[\d०-९]+\.?\s+\S", q)]
    print("\n=", c, len(b), b[:4], u, "pages", t.count("\f"), "lignes numérotées", len(L), "9 chiffres", len(set(re.findall(r"\b\d{9}\b", t))), "|", re.sub(r"\s+", " ", t)[:160], flush=True)
    for q in L[len(L) // 2:len(L) // 2 + montre]: print("   >", re.sub(r" {3,}", "  |  ", q)[:230])
    return t


def sonde(R):
    import subprocess, io, urllib.request, collections
    subprocess.run("which pdftotext || sudo apt-get install -y -qq poppler-utils >/dev/null 2>&1; pip install -q pdfplumber", shell=True)
    import pdfplumber
    P = R.Poli()
    for h in ("www.nrb.org.np", "nrb.org.np"):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://{h}/robots.txt", headers=R.UA), timeout=40) as r: print("robots", h, r.status, r.headers.get("Content-Type"), r.read(400))
        except Exception as x: print("robots", h, type(x).__name__, str(x)[:200])
    try:
        for u in ("https://foreignjob.dofe.gov.np/Home/GetStatus?flag=1", "https://foreignjob.dofe.gov.np/Home/Get_RecruitmentAgency?PermissionNo=&Name=&StatusID="):
            c, e, b = P.lire(u); j = json.loads(b); print("dofe", c, len(b), len(j), list(j[0]), collections.Counter(str(q.get("statusName")) for q in j)); print({k: (v if k in ("permissionNo", "name", "address", "statusName", "id") else R.masque(v)) for k, v in j[0].items()})
    except Exception as x: print("dofe", type(x).__name__, x)
    try:
        t = P.lire("https://blacklist.ppmo.gov.np/assets/index-CzPRxb9j.js")[2].decode("utf-8", "replace"); print("ppmo", sorted(set(re.findall(r"\$\{\w+\}(/[\w/?=&${}.-]+)", t)))[:40])
    except Exception as x: print("ppmo", x)
    for q in ("ocr nepal company", "nepal company registrar", "nepal company names dataset", "nepal pan number dataset", "nepal registered companies scraper", "camis ocr nepal"):
        try:
            j = json.loads(P.lire("https://api.github.com/search/repositories?per_page=15&q=" + urllib.parse.quote(q))[2]); print("gh", q, j["total_count"], [(z["full_name"], z["size"], (z["license"] or {}).get("spdx_id"), (z["description"] or "")[:70]) for z in j["items"]])
        except Exception as x: print("gh", q, x)
    try:
        t = P.lire("https://doind.gov.np/")[2].decode("utf-8", "replace"); print("stat", [(re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", q)).strip()[:80], l) for l, q in re.findall(r'(?s)<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', t) if re.search("(?i)statistic|तथ्याङ्क|archiving", l + q)])
        t = P.lire("https://doind.gov.np/archiving?cat_id=16")[2].decode("utf-8", "replace"); print("arch", [(re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", q)).strip()[:80], l) for l, q in re.findall(r'(?s)<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', t) if re.search("(?i)statis|pdf|page", l + q)][:80])
    except Exception as x: print("stat", x)
    for n in ("2025020420250239", "20260225122533930", "20240107171617414", "20210424190332609", "20210424175309817", "20210424172552267"):
        try:
            c, e, b = P.lire("https://doind.gov.np/uploads/notices/Notices-" + n + ".pdf", timeout=300); d = pdfplumber.open(io.BytesIO(b)); H = {}
            for i, p in enumerate(d.pages):
                for T in p.extract_tables():
                    if len(T) > 4 and len(T[0]) > 4:
                        k = len(T[0]); H.setdefault(k, []).append((i + 1, len(T)))
                        if len(H[k]) in (1, 4): print(n, "p", i + 1, k, "col", len(T), "l", [[re.sub(r"\s+", " ", str(z or ""))[:28] for z in l] for l in T[:3]])
                p.flush_cache()
            print(n, {k: (len(v), sum(q[1] for q in v), v[0][0], v[-1][0]) for k, v in H.items()}, flush=True)
        except Exception as x: print(n, type(x).__name__, x)
