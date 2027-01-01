"""Turkménistan : essais de sources officielles."""
import re, html as H, urllib.parse

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()


def voir(P, R, u, n=60, mot=None, texte=0):
    try:
        c, e, b = P.lire(u, timeout=50)
    except R.Refus as x:
        print("##", u, "REFUS", x); return b""
    except Exception as x:
        print("##", u, type(x).__name__, str(x)[:100]); return b""
    t = b.decode("utf-8", "replace") if b[:4] != b"%PDF" else ""; m = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
    L = list(dict.fromkeys((urllib.parse.urljoin(u, H.unescape(a).strip()), txt(s)[:80]) for a, s in re.findall(r"""(?is)<a\b[^>]*?href=["']([^"']+)["'][^>]*>(.*?)</a>""", t)))
    L = [l for l in L if not mot or re.search(mot, l[0] + " " + l[1])]
    print("##", u, c, len(b), e.get("Content-Type"), "|", (m.group(1).strip()[:90] if m else ""), "|", len(L), "liens")
    if texte or len(L) < 4:
        print("  texte", txt(t)[:texte or 400], "scripts", re.findall(r'src="([^"]+\.js[^"]*)"', t)[:6])
    for l in L[:n]:
        print("  ", l[0][:170], "|", l[1])
    return b


def js(P, R, u, mot=r"api|list|search|regis|tax|contract|compan|member"):   # chemins cités dans un script de site
    try:
        c, e, b = P.lire(u, timeout=90)
    except Exception as x:
        print("##", u, type(x).__name__, str(x)[:120]); return ""
    t = b.decode("utf-8", "replace"); print("## JS", u, c, len(b))
    S = list(dict.fromkeys(re.findall(r"""["'`]((?:https?://|/)[^"'`\s<>]{2,140})["'`]""", t))); print("  chemins", len(S), [s for s in S if re.search(mot, s, re.I)][:120])
    print("  base", re.findall(r"(?i)base_?url[\"']?\s*[:=]\s*[^,;}]{3,90}", t)[:8])
    return t


def robot(R, *sites):
    for s in sites:
        r = R.robots(s + "/"); print("robots", s, {k: str(v)[:700] for k, v in vars(r).items()})


def sonde(R):
    P = R.Poli()
    robot(R, "https://exchange.gov.tm", "https://tstb.gov.tm", "https://tpatent.gov.tm", "https://e.gov.tm", "https://trade.gov.tm", "https://yellowpages.com.tm", "https://tourism.gov.tm", "https://cbt.tm", "https://e.fineconomic.gov.tm", "https://business.com.tm", "https://turkmenportal.com")
    js(P, R, "https://exchange.gov.tm/assets/index.943ac487.js", ".")
    js(P, R, "https://tstb.gov.tm/assets/index-DFJBIxM1.js", ".")
    b = voir(P, R, "https://e.fineconomic.gov.tm/", 20, texte=500).decode("utf-8", "replace")
    for s in re.findall(r'src="?([^" >]+\.js[^" >]*)"?', b)[:5]:
        js(P, R, urllib.parse.urljoin("https://e.fineconomic.gov.tm/", s), ".")
    for u in ("https://cbt.tm/", "https://stat.gov.tm/", "https://tax.gov.tm/", "https://business.com.tm/", "https://cci.gov.tm/"):
        voir(P, R, u, 130, mot="^(?!.*(/post/|/info/\\d|/news/)).*$")
    voir(P, R, "https://turkmenportal.com/", 60, mot="catalog|compan|spravoch|предпр|компан|advert")
