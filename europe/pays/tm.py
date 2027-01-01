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


def sonde(R):
    P = R.Poli()
    for u in ("https://stat.gov.tm/", "https://cci.gov.tm/", "https://www.exchange.gov.tm/", "https://exchange.gov.tm/", "https://fineconomic.gov.tm/", "https://tpatent.gov.tm/", "https://patent.gov.tm/", "https://tax.gov.tm/", "https://minjust.gov.tm/", "https://www.customs.gov.tm/", "https://tct.gov.tm/", "https://syyahat.gov.tm/", "https://tourism.gov.tm/", "https://tst.gov.tm/", "https://tdh.gov.tm/", "https://business.com.tm/", "https://tstb.gov.tm/", "https://e.gov.tm/", "https://trade.gov.tm/", "https://cbt.tm/", "https://yellowpages.com.tm/", "https://turkmenportal.com/"):
        voir(P, R, u, 70)
