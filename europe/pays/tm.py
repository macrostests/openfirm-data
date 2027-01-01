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
    import json
    for u in ("members?limit=5&offset=0&region=-1&category=-1", "members?limit=5&offset=0"):
        try:
            c, e, b = P.lire("https://tstb.gov.tm/api/" + u, timeout=100); print("##", u, c, len(b), b.decode("utf-8", "replace")[:3000])
        except Exception as x:
            print("##", u, type(x).__name__, str(x)[:100])
    for u in ("https://cci.gov.tm/biz-info/local-brands?page=2", "https://cci.gov.tm/biz-info/partners", "https://cci.gov.tm/biz-info/brands/207", "https://cci.gov.tm/biz-info/tm-offers/40"):
        b = voir(P, R, u, 30, mot="brands/|offers/|partners/").decode("utf-8", "replace"); i = b.find("brands/2") if "local" in u else b.find("container", b.find("breadcrumb")); x = re.sub(r"(?s)<(script|style|nav|header|footer)[ >].*?</\1>", "", b); print(re.sub(r"\s+", " ", x[len(x) // 2:len(x) // 2 + 3500]))
    voir(P, R, "https://cbt.tm/tm/banklar.html", 30, mot="zz", texte=6000)
    voir(P, R, "https://turkmenportal.com/directory", 90, mot="directory|catalog")
    voir(P, R, "https://business.com.tm/information/3/terms", 1, texte=3500, mot="zz")
    for u in ("https://textile.gov.tm/", "https://turkmenhali.gov.tm/", "https://natco.tm/", "https://shahsyotag.exchange.gov.tm/"):
        voir(P, R, u, 50, texte=300)
