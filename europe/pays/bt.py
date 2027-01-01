"""Bhoutan : essais de sources officielles."""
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
    robot(R, "https://www.egp.gov.bt", "http://ezotin.bcta.gov.bt", "https://services.bhutan.travel", "https://www.cra.gov.bt", "https://cra.gov.bt", "https://www.moice.gov.bt", "https://members.bcci.org.bt", "https://www.dot.gov.bt", "https://www.rma.org.bt", "https://rsebl.org.bt", "https://opendata.gov.bt")
    b = voir(P, R, "https://services.bhutan.travel/", 80, texte=1500).decode("utf-8", "replace"); print("  scripts", re.findall(r'src="([^"]+\.js[^"]*)"', b)[:20])
    for s in re.findall(r'src="([^"]+\.js[^"]*)"', b)[:6]:
        s = urllib.parse.urljoin("https://services.bhutan.travel/", s)
        if "bhutan.travel" in s:
            js(P, R, s)
    b = voir(P, R, "http://ezotin.bcta.gov.bt/", 80, texte=1500).decode("utf-8", "replace")
    voir(P, R, "https://members.bcci.org.bt/", 60, texte=1200)
    voir(P, R, "https://www.cra.gov.bt/", 80, texte=800)
    voir(P, R, "https://www.egp.gov.bt/", 90)
    voir(P, R, "https://bcta.gov.bt/construction-statistics/", 50, mot="pdf|upload|xls|sheet", texte=800)
    voir(P, R, "https://bcta.gov.bt/documents-resources/", 90, mot="pdf|upload|xls|sheet|drive")
    voir(P, R, "https://mongar.gov.bt/trade-and-industries/", 50, mot="pdf|upload|xls|sheet|drive")
