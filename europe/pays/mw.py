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
    robot(R, "https://mbrs.gov.mw", "https://cira.mw", "https://ppda.mw", "https://www.mra.mw", "https://mccci.org", "https://www.macra.mw", "https://www.rbm.mw", "https://www.tourism.gov.mw")
    b = voir(P, R, "https://mbrs.gov.mw/search", 60, texte=3000).decode("utf-8", "replace")
    for f in re.findall(r"(?is)<(?:form|input|select|button)\b[^>]*>", b)[:60]:
        print("  F", f[:260])
    print("  scripts", re.findall(r'src="([^"]+\.js[^"]*)"', b)[:30]); print("  phx", re.findall(r"phx-[a-z]+=\"[^\"]{0,80}", b)[:20], "captcha", bool(re.search("captcha|turnstile", b, re.I)))
    for u in ("registry", "registries/business-registry/dashboard", "resources", "faqs", "publications/mandatory-re-registration-of-companies-businesses-and-trustees-on-the-cripc-online-services-portal-cosp?events=true"):
        voir(P, R, "https://mbrs.gov.mw/" + u, 50, texte=1800, mot="regist|pdf|download|upload|resource|term|search")
    for u in ("supplier-registration", "award-notices", "intentions-to-award"):
        voir(P, R, "https://ppda.mw/" + u, 60, mot="pdf|storage|page=|xls", texte=500)
    js(P, R, "https://www.mra.mw/static/js/main.02b714af.js", ".")
    voir(P, R, "https://www.pmra.mw/?page_id=277", 40, mot="pdf|upload|xls|page", texte=1200)
