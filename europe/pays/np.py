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
    print(P.lire("https://camis.ocr.gov.np/assets/SearchCompany-5bb4b233.js")[2].decode()); t = P.lire("https://camis.ocr.gov.np/assets/index-0238c0ae.js")[2].decode("utf-8", "replace")
    ctx(t, r"baseURL", 700, 5); ctx(t, r"Authorization", 300, 8); ctx(t, r"searchCompany:\{|searchCompany:\"", 500, 6); ctx(t, r"external/api/(?:office/minimal|fiscal-year)", 200, 2); ctx(t, r"companyId|companyRegistrationNumber", 150, 6)
    try:
        t = P.lire("https://foreignjob.dofe.gov.np/Home/RecruitmentAgency")[2].decode("utf-8", "replace"); ctx(t, r"(?i)ajax|\$\.(?:get|post)|url:", 500, 5)
    except Exception as x: print(x)
    t = P.lire("https://fncci.org/member/amOrgAll.php")[2].decode("utf-8", "replace"); print(len(re.findall("<tr", t)), len(re.findall("(?i)class=[\"'][^\"']*(?:member|card|panel|item)", t))); i = t.find("tundigroup"); print(t[max(0, i - 4000):i + 1500]); print(re.sub(r"\s+", " ", t[len(t) // 2:len(t) // 2 + 2500]))
