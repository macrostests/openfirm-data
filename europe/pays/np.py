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


def ctx(t, motif, n=250, k=12):
    for m in list(re.finditer(motif, t))[:k]:
        print("  ..", t[max(0, m.start() - n):m.end() + n].replace("\n", " "))


def pdf(P, u):
    import subprocess
    try:
        c, e, b = P.lire(u, timeout=300)
    except Exception as x:
        print("ERR", u, type(x).__name__, str(x)[:120]); return ""
    open("/tmp/x.pdf", "wb").write(b); t = ""
    if b[:4] == b"%PDF":
        subprocess.run(["pdftotext", "-layout", "/tmp/x.pdf", "/tmp/x.txt"]); t = open("/tmp/x.txt", encoding="utf8", errors="replace").read()
    print(c, len(b), b[:4], u, "pages", t.count("\f"), "9 chiffres", len(set(re.findall(r"\b\d{9}\b", t))), re.sub(r"\s+", " ", t)[:200], flush=True)
    return t


def sonde(R):
    P = R.Poli()
    for u, m in (("https://camis.ocr.gov.np/assets/index-0238c0ae.js", r"check-company-registration|[\"']/search-company[\"']|enableCaptcha"), ("https://camis.ocr.gov.np/assets/SearchCompany-5bb4b233.js", r"api|url"),
                 ("https://www.bolpatra.gov.np/assets/index-BeY6-V6c.js", r"/api/v1/(?:tenders|presentation|pages)"), ("https://blacklist.ppmo.gov.np/assets/index-CzPRxb9j.js", r"/blacklisted")):
        try:
            c, e, b = P.lire(u); t = b.decode("utf-8", "replace"); print("\n##", c, len(t), u); ctx(t, m, 400 if "SearchC" not in u else 200, 7)
        except Exception as x: print("ERR", u, x)
    for u in """https://blacklist.ppmo.gov.np/api/blacklisted
https://www.bolpatra.gov.np/api/v1/tenders?page=1
https://www.bolpatra.gov.np/api/v1/tenders/summary
https://old.ird.gov.np/
https://hotel.dot.gov.np/
https://foreignjob.dofe.gov.np/Home/RecruitmentAgency
https://data.fncci.org/
https://fncci.org/member/amOrgAll.php
https://www.taan.org.np/member?letter=B
https://www.deoc.gov.np/category/statistics/
https://ocr.gov.np/category/notices
https://ocr.gov.np/category/other-downloads
https://ocr.gov.np/category/publication/
https://ird.gov.np/category/pan/
https://ird.gov.np/category/vat-2/
https://ird.gov.np/category/miscellaneous/""".split():
        voir(R, P, u, 1500, r"(?i)compan|कम्पनी|list|सूची|नामावली|खारेज|agenc|pdf|xls|csv|member|hotel|vat|मु.?अ")
    t = pdf(P, "https://old.ird.gov.np/public/pdf/1776768569.pdf"); print(t[:1500])
    for n in "1896651301 810703284 2064323966 1788382863 1770905334 843316251 2134552748 45438501 519013919 2059158893 16265341 227216368 637288139 861943123 171834033 1227564380".split():
        pdf(P, f"https://old.ird.gov.np/public/pdf/{n}.pdf")
    for u in ("https://www.swc.org.np/sites/default/files/19/NGOs-affiliated-with-SWC-%20upto%20F.Y.%202075_76.pdf", "https://doind.gov.np/uploads/notices/Notices-20210424174705980.pdf", "https://doind.gov.np/uploads/notices/Notices-20240107171617414.pdf", "https://doind.gov.np/uploads/notices/Notices-20210424190332609.pdf"):
        t = pdf(P, u); print(t[3000:4000])
