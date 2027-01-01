"""Malawi : essais de sources officielles (fournisseurs, entrepreneurs de la construction, journal officiel, licences)."""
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
    t = js(P, R, "https://www.mra.mw/static/js/main.02b714af.js", "zzz")
    for m in list(re.finditer(r"approved|axios|baseURL|\.concat\(|fetch\(", t))[:400]:
        s = t[max(0, m.start() - 60):m.end() + 200]
        if re.search(r"http|api|vendor", s, re.I):
            print("  ..", s.replace("\n", " ")[:260])
    print(sorted(set(re.findall(r"https?://[\w./-]*mra[\w./-]*", t))))
    print("chunks", re.findall(r'\{(?:\d+:"[0-9a-f]{8}",?)+\}', t)[:2])
    for u in ("https://ppda.mw/storage/documents/resources/List%20of%20Registered%20Suppliers.pdf",):
        try:
            c, e, b = P.lire(u); print(u, c, len(b), e.get("Last-Modified"))
        except Exception as x:
            print(u, type(x).__name__, x)
    for u in ("https://ppda.mw/resources", "https://ppda.mw/", "https://ppda.mw/reports", "https://ppda.mw/debarments", "https://ppda.mw/circulars"):
        voir(P, R, u, 80, mot="pdf|xls|http(?!s://ppda)|resource|report")
    for u in ("https://www.pmra.mw/", "https://mitc.mw/digital-services/", "https://mitc.mw/trade-with-malawi/"):
        voir(P, R, u, 60, mot="register|director|export|list|pdf")
