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
    for essai in range(2):
        try:
            for pg, n in ((1, 50), (2, 50), (1, 1000)):
                d = urllib.parse.urlencode({"keyword": "", "pageNo": pg, "size": n}).encode(); c, e, b = P.lire("https://www.egp.gov.bt/SearchNoaServlet", d, {"Referer": "https://www.egp.gov.bt/resources/common/ContractListing.jsp"}, timeout=250); t = b.decode("utf-8", "replace")
                l = re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", t); print("## NOA", pg, n, c, len(b), len(l), re.findall(r"(?i)<input[^>]*>", t)[-3:]); print([[txt(x)[:160] for x in re.findall(r"(?is)<td[^>]*>(.*?)</td>", q)] for q in l[:3]])
            break
        except R.Refus as x:
            print(x); break
        except Exception as x:
            print(type(x).__name__, str(x)[:100])
    try:
        c, e, b = P.lire("https://www.egp.gov.bt/Terms.jsp"); t = txt(b.decode("utf-8", "replace")); i = t.find("Terms and Conditions for e-GP System User Agreement"); print("CONDITIONS", [t[max(i, m.start() - 200):m.end() + 300] for m in re.finditer(r"(?i)copyright|reproduc|scrap|robot|copied|download", t) if m.start() > i][:8])
        d = urllib.parse.urlencode({"procurementCategory": "", "type": "", "workCategory": "", "registrationYear": "", "bidderType": "", "dzongkhag": "", "generate": "Generate"}).encode()
        c, e, b = P.lire("https://www.egp.gov.bt/BidderListPublic.jsp", d, {"Referer": "https://www.egp.gov.bt/BidderListPublic.jsp"}, timeout=280); t = b.decode("utf-8", "replace"); l = re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", t); print("INSCRITS", c, len(b), len(l)); print([R.masque(txt(x)) for q in l[-2:] for x in re.findall(r"(?is)<td[^>]*>(.*?)</td>", q)]); print([txt(x) for q in l for x in re.findall(r"(?is)<th[^>]*>(.*?)</th>", q)][:20])
        print([f[:200] for f in re.findall(r"(?is)<(?:select|option)\b[^>]*>[^<]*", t)][:90])
    except Exception as x:
        print(type(x).__name__, str(x)[:200])
    for u in ("https://services.bhutan.travel/search/tour-operator/bhutan-thim-dorji-tours", "https://services.bhutan.travel/search/hotel/hotel-druk"):
        import json
        c, e, b = P.lire(u); m = re.search(r'data-page="([^"]+)"', b.decode("utf-8", "replace")); p = json.loads(H.unescape(m.group(1)))["props"]; p.pop("ziggy", 0); print("##", u, {k: (list(v) if isinstance(v, dict) else v) for k, v in p.items()})
    voir(P, R, "https://bhutan.travel/terms", 1, texte=200, mot="zz"); c, e, b = P.lire("https://bhutan.travel/terms"); print(txt(b.decode("utf-8", "replace"))[:5000])
