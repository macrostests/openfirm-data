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
    import subprocess, io
    subprocess.run("which pdftotext || sudo apt-get install -y -qq poppler-utils >/dev/null 2>&1", shell=True)
    P = R.Poli()
    try:
        R.r2().download_file("openfirm-site", "_state/europe/np/entreprises.parquet", "/tmp/anc.parquet"); a = R.pd.read_parquet("/tmp/anc.parquet"); print("base", len(a), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict(), a["numero"].head(8).tolist())
    except Exception as x: print("pas de base", str(x)[:100])
    N = "https://doind.gov.np/uploads/notices/Notices-"
    for n in "2025020420250239 20260225122533930 20210424174705980 2021042417452673 20210424175309817 20210424172552267 20210424175040797 20210424174026606 2021042417484791 20240107171617414 20210424173833620 202104241733286 2021042417313575 20211126104354967 202104241751527 20210424190332609 20210424174247519 2021042417444059 20210424172905754 20210703080541431".split():
        pdf(P, N + n + ".pdf", 2)
    for u in ("https://www.nrb.org.np/contents/uploads/2026/11/List-of-FX-Licensed-Entities-Ashoj-2083.pdf", "https://www.nrb.org.np/contents/uploads/2025/04/Additions-to-Standing-List-for-2081.82.pdf", "https://dda.gov.np/download/Pharmacy%20%20-%20Industry.pdf", "https://www.opmcm.gov.np/wp-content/uploads/2016/11/Listed_Companies2073-74.pdf"):
        pdf(P, u, 6)
    for u in ("https://www.nrb.org.np/fxm/licensed-entities-by-nrb-for-fx-transactions-as-on-asar-end-2083-july-16-2026/", "https://www.nrb.org.np/gsd/standing-list-2083-84-nepal-rastra-bank/", "https://nrb.org.np/fiu/goaml-member-list-mangshir-2081", "https://nrb.org.np/fiu/goaml-production-environment-member-list", "https://www.lawcommission.gov.np/content/13528/standing-list-2082-83/"):
        voir(R, P, u, 300, r"(?i)\.pdf|\.xls|uploads|pdf_upload")
    try:
        t = P.lire("https://foreignjob.dofe.gov.np/Home/RecruitmentAgency")[2].decode("utf-8", "replace"); print("dofe", [re.sub(r"\s+", " ", q)[:2500] for q in re.findall(r"(?s)<script(?![^>]*src)[^>]*>(.*?)</script>", t)]); print(len(re.findall("<tr", t)))
    except Exception as x: print(x)
    try:
        t = P.lire("https://nta.gov.np/page/licensee-list")[2].decode("utf-8", "replace"); T = re.findall(r"(?s)<table.*?</table>", t); print("nta", [(len(re.findall("<tr", q)), re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", q))[:200]) for q in T][:40])
    except Exception as x: print(x)
    import urllib.request
    try:
        with urllib.request.urlopen(urllib.request.Request("https://old.ird.gov.np/robots.txt", headers=R.UA), timeout=40) as r: print("old.ird robots", r.status, r.read(300))
    except Exception as x: print("old.ird robots", type(x).__name__, str(x)[:200])
