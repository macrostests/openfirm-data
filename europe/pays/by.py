import json, re, urllib.parse


def _essai(R, P, u, voir=0, **k):
    try:
        c, e, b = P.lire(u, timeout=k.pop("timeout", 40), **k)
    except R.Refus as x:
        print("[by] REFUS", u[:150], str(x)[:120], flush=True); return b""
    except Exception as x:
        print("[by] raté", u[:150], type(x).__name__, str(x)[:120], flush=True); return b""
    t = re.search(rb"(?is)<title[^>]*>(.*?)</title>", b)
    print("[by]", c, len(b), (e.get("content-type") or "")[:40], u[:150], "| titre :", t.group(1).decode("utf-8", "replace").strip()[:100] if t else "", flush=True)
    if voir and c == 200:
        x = b.decode("utf-8", "replace"); x = re.sub(r"(?is)<(script|style).*?</\1>|<[^>]+>", " ", x); print("    texte :", re.sub(r"\s+", " ", x)[:voir], flush=True)
    return b if c == 200 else b""


def _liens(b, motif, base=""):
    L = sorted(set(re.findall(r'(?i)href="([^"]+)"', b.decode("utf-8", "replace")))); L = [x for x in L if re.search(motif, x, re.I)]
    print("    liens :", len(L), L[:40], flush=True); return L


def sonde(R):
    # 31.12 : grp.nalog.gov.by (un numéro à la fois) répond 429 après cinq demandes : ne plus l'interroger.
    P = R.Poli()
    for u, m, v in (("https://lkfl.portal.nalog.gov.by/en/smp-registry", r".", 1500), ("https://justbel.info/", r"liquid|likvid|claim|pdf|xls|bankr", 900), ("https://justbel.info/claim/registration", r".", 900),
                 ("https://park.by/", r"resid|xls|member", 0), ("https://park.by/residents/", r"resid|xls|page", 700), ("https://digitalpassport.by/research", r"data|csv|api|licen", 1200)):
        b = _essai(R, P, u, voir=v)
        if b:
            _liens(b, m)
    b = _essai(R, P, "https://nalog.gov.by/"); vus = set()
    L = [(re.sub(r"\s+", " ", re.sub("<[^>]+>", "", t)).strip()[:80], urllib.parse.urljoin("https://nalog.gov.by/", h.strip())) for h, t in re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', b.decode("utf-8", "replace"))]
    L = [(t, h) for t, h in L if re.search("(?i)реестр|перечен|список|сведения|плательщик|открыт|риск|задолж|банкрот|юридическ|справочн", t)]
    print("    menus :", len(L), L[:60], flush=True)
    for t, h in L:
        if re.search("(?i)реестр|перечен|список|открыт|риск|задолж", t) and h.startswith("https://nalog.gov.by/") and h not in vus and len(vus) < 14:
            vus.add(h); x = _essai(R, P, h)
            if x:
                _liens(x, r"\.xlsx?|\.csv|\.zip|\.docx?|\.xml|reestr|risk|debt|spis|perech")
