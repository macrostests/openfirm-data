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


LAT = re.compile(r"[A-Za-z]{3}")
DEV = re.compile(r"[\u0900-\u097f]")
net = lambda v: re.sub(r"\s+", " ", str(v or "")).strip()


def grilles(b):
    """Lignes [n°, nom, lieu, capital...] des tableaux d'industries d'un PDF ; les pages tournées (texte à l'envers) sont redressées."""
    import io, pdfplumber
    with pdfplumber.open(io.BytesIO(b)) as d:
        for i, p in enumerate(d.pages):
            for T in p.extract_tables():
                if sum(net(c)[::-1].startswith(("No. of Emp", "Fixed Cap", "Working Cap")) for l in T for c in l) >= 2:
                    T = [[net(c)[::-1] for c in r] for r in zip(*T)]; T = [l[::-1] for l in T]
                for l in T:
                    o = []
                    for c in map(net, l):
                        if not c: continue
                        if o and (o[-1].startswith(c) or c.startswith(o[-1])) and not re.fullmatch(r"[\d,.]+", c): o[-1] = max(o[-1], c, key=len)
                        elif not (o and o[-1] == c): o.append(c)
                    yield i + 1, o
            p.flush_cache()


def industries(b):
    for i, o in grilles(b):
        if len(o) >= 5 and re.fullmatch(r"\d{1,4}\.?", o[0]) and LAT.search(o[1]) and re.fullmatch(r"[A-Za-z .,()-]{4,40}", o[2]) and re.search(r"^[\d,.]{4,}$", o[3].replace(" ", "")):
            yield i, o


def sonde(R):
    import subprocess, io, collections
    subprocess.run("which pdftotext || sudo apt-get install -y -qq poppler-utils >/dev/null 2>&1; pip install -q pdfplumber", shell=True)
    P = R.Poli()
    try:
        t = P.lire("https://www.doind.gov.np/industrial-statistics")[2].decode("utf-8", "replace"); print("stat", len(t), [(net(re.sub("<[^>]+>", " ", q))[:60], l) for l, q in re.findall(r'(?s)<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', t) if re.search(r"(?i)statist|uploads/notices|page=", l + q)])
        for v in ("25008252-098f-4f8a-b335-d49c12158862", "60dc6190-a139-49ec-a84d-9cce8ab55ddc"):
            t = P.lire("https://doind.gov.np/detail/" + v)[2].decode("utf-8", "replace"); print(v, re.findall(r'["\']([^"\']+\.(?:pdf|xlsx?|docx?))["\']', t)[:6])
    except Exception as x: print("stat", x)
    for u in ("/info/company-list", "/status-counts", "/info/corruption-list"):
        try:
            c, e, b = P.lire("https://blacklist.ppmo.gov.np/api" + u); j = json.loads(b); d = j.get("data", j); d = d.get("data") or d.get("items") or d if isinstance(d, dict) else d; print("ppmo", u, c, len(b), {k: str(v)[:80] for k, v in j.items() if k != "data"}, len(d), list(d[0]) if isinstance(d, list) and d else str(d)[:300], collections.Counter(str(q.get("status")) for q in d) if isinstance(d, list) else "")
        except Exception as x: print("ppmo", u, type(x).__name__, x)
    for u in ("https://www.nrb.org.np/contents/uploads/2026/11/List-of-FX-Licensed-Entities-Ashoj-2083.pdf", "https://www.nrb.org.np/fiu/goaml-member-list-mangshir-2081", "https://www.nrb.org.np/contents/uploads/2025/04/Additions-to-Standing-List-for-2081.82.pdf"):
        pdf(P, u, 14)
    voir(R, P, "https://www.nrb.org.np/gsd/standing-list-2083-84-nepal-rastra-bank/", 300, r"(?i)\.pdf|\.xls")
    for n in "2025020420250239 20260225122533930 20211126104354967 20210424190332609 20210424175309817 202104241751527 20210424175040797 2021042417484791 20210424174705980 2021042417452673 20210424174026606 20210424172552267".split():
        try:
            b = P.lire("https://doind.gov.np/uploads/notices/Notices-" + n + ".pdf", timeout=300)[2]; L = list(industries(b)); G = list(grilles(b)) if not L or n.startswith("2026") else []
            print(n, "industries", len(L), "p", L[0][0] if L else "", L[-1][0] if L else "", "forme société", sum(bool(re.search(r"(?i)\bltd|limited|pvt", q[1][1])) for q in L), [q[1][:5] for q in L[:3] + L[len(L) // 2:len(L) // 2 + 3]], flush=True)
            if G: print("   grille", [o[:7] for i, o in G if o and re.match(r"\d", o[0])][20:24])
        except R.Refus as x: print(x); break
        except Exception as x: print(n, type(x).__name__, x)
