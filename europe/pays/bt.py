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
    import json
    def page(u):
        c, e, b = P.lire(u, timeout=90); m = re.search(r'data-page="([^"]+)"', b.decode("utf-8", "replace")); j = json.loads(H.unescape(m.group(1))) if m else {}
        p = {k: v for k, v in (j.get("props") or {}).items() if k not in ("ziggy", "errors", "auth")}; return c, len(b), j.get("component"), p
    c, n, k, p = page("https://services.bhutan.travel/search/dashboard"); print(k, json.dumps(p)[:1500])
    for s in ("tour-operator", "hotel", "homestay", "restaurant", "handicraft", "other"):
        try:
            c, n, k, p = page("https://services.bhutan.travel/search/" + s); print("##", s, c, n, k, {a: (type(v).__name__, len(v) if hasattr(v, "__len__") else v) for a, v in p.items()})
            for a, v in p.items():
                if isinstance(v, dict) and "data" in v:
                    q = v["data"]; print("  ", a, {x: y for x, y in v.items() if x not in ("data", "links")}); print("  cles", list(q[0]) if q else None); print("  ", {x: (R.masque(y) if re.search("name|phone|mobile|mail|cid|owner|contact", x) else str(y)[:60]) for x, y in (q[0] if q else {}).items()})
        except Exception as x:
            print("##", s, type(x).__name__, str(x)[:200])
    for pg in (1, 2):
        d = urllib.parse.urlencode({"keyword": "", "pageNo": pg, "size": 50}).encode(); c, e, b = P.lire("https://www.egp.gov.bt/SearchNoaServlet", d, {"Referer": "https://www.egp.gov.bt/resources/common/ContractListing.jsp"}); t = b.decode("utf-8", "replace")
        l = re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", t); print("## NOA", pg, c, len(b), len(l), re.findall(r"(?i)<input[^>]*>", t)[-3:]); print([[txt(x)[:160] for x in re.findall(r"(?is)<td[^>]*>(.*?)</td>", q)] for q in l[:3]])
    b = voir(P, R, "https://www.egp.gov.bt/resources/common/ContractListing.jsp", 0).decode("utf-8", "replace"); i = b.find("resultTable"); print(txt(b[b.rfind("<table", 0, b.rfind('id="resultTable"')):][:3000])[:600])
    c, e, b = P.lire("https://www.egp.gov.bt/Terms.jsp"); t = txt(b.decode("utf-8", "replace")); i = t.find("Terms and Conditions for e-GP System User Agreement"); print("CONDITIONS", [t[max(0, m.start() - 200):m.end() + 300] for m in re.finditer(r"(?i)copyright|reproduc|scrap|robot|copied|download", t[i:])][:8])
