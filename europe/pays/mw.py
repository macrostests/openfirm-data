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
    i = t.find('path:"/approved-vendors"'); m = re.search(r"G=\(?0?,?\(?[^;]{0,20}lazy\)?\(\(\(\)=>([^;]{0,300})", t); print("lazy", m and m.group(0)[:400]); print([t[x.start():x.end() + 140] for x in re.finditer(r"[,;]G=", t)][:5])
    ids = re.findall(r"n\.e\((\d+)\)", (m.group(1) if m else "").split("),")[0] + ")") if m else []
    tab = dict(re.findall(r'(\d+):"([0-9a-f]{8})"', max(re.findall(r'\{(?:\d+:"[0-9a-f]{8}",?)+\}', t), key=len)))
    print(ids)
    for k in ids:
        if k in tab:
            s = js(P, R, f"https://www.mra.mw/static/js/{k}.{tab[k]}.chunk.js", ".")
            if len(s) < 60000:
                print(s[:6000])
    for u in ("https://www.maneps.mw/", "https://www.ncic.mw/", "https://ppda.mw/general-resources"):
        voir(P, R, u, 60, texte=900)
