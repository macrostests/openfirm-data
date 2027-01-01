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


def sonde(R):
    import time
    P = R.Poli()
    try:
        c, e, b = P.lire("https://camis.ocr.gov.np/robots.txt"); print("robots", c, e.get("Content-Type"), b[:300])
    except Exception as x: print("robots", x)
    vu = False
    for kw in ({"num": "100000"}, {"num": "1000"}, {"num": "100"}, {"num": "10"}, {"num": "1"}, {"nom": "everest"}, {"nom": "ab"}, {"nom": "a"}, {"num": "350000"}, {"num": "390000"}, {"num": "400000"}, {"num": "420000"}, {"num": "1000", "page": 1, "pageNumber": 1, "size": 5}):
        t0 = time.time()
        try:
            c, j, n = cherche(P, **kw)
        except R.Refus as x:
            print("REFUS", x); break
        except Exception as x:
            print(kw, type(x).__name__, x); continue
        if j is None: print(kw, c, n); continue
        d = j.get("data") if isinstance(j, dict) else j
        if not isinstance(d, list): print(kw, c, str(j)[:500]); continue
        N = [str(q.get("companyRegistrationNumberEn")) for q in d]
        print(kw, c, n, "octets", len(d), "lignes", round(time.time() - t0, 1), "s", {k: v for k, v in j.items() if k != "data"}, N[:6], N[-3:])
        if d and not vu:
            vu = True; print(list(d[0])); print(json.dumps(d[:2], ensure_ascii=False)[:2500])
