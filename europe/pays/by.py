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


def _js(R, P, base, b, motif=r"claim|api|core|search|liquid|unp"):
    J = sorted(set(re.findall(r"/_next/static/chunks/[^\"'\\ ]+?\.js", b.decode("utf-8", "replace")))); print("    programmes :", len(J), flush=True); vu = set()
    for j in J[:40]:
        try:
            _, _, t = P.lire(urllib.parse.urljoin(base, j), timeout=60)
        except R.Refus as x:
            print("[by] REFUS", str(x)[:100], flush=True); return
        except Exception as x:
            print("    raté", type(x).__name__, flush=True); continue
        t = t.decode("utf-8", "replace")
        vu |= {x for x in re.findall(r"[\"'`]((?:https?:/)?/[^\"'`\s]{3,140})[\"'`]", t) if re.search(motif, x, re.I)}
        for m in re.finditer(r"(?i)fetch\(|axios\.|captcha", t):
            c = t[max(0, m.start() - 60):m.end() + 160]
            if re.search("(?i)claim|core|unp|captcha|search", c) and len(vu) < 400:
                vu.add("~ " + c.replace("\n", " "))
    for x in sorted(vu)[:90]:
        print("    >", x[:260], flush=True)


def sonde(R):
    # 31.12 : grp.nalog.gov.by (un numéro à la fois) répond 429 après cinq demandes : ne plus l'interroger.
    P = R.Poli()
    _essai(R, P, "https://justbel.info/robots.txt", voir=600); _essai(R, P, "https://core.justbel.info/robots.txt", voir=300)
    T = b""
    for u in ("https://justbel.info/claim", "https://justbel.info/claim/search", "https://justbel.info/claim/liquidation", "https://justbel.info/claim/acts", "https://justbel.info/journal"):
        b = _essai(R, P, u); T += b
        if b:
            _liens(b, r"claim|page|pdf|journal"); print("    champs :", re.findall(r"<(?:input|select)[^>]*?(?:name|placeholder|id)=\"([^\"]{1,60})", b.decode("utf-8", "replace"))[:30], flush=True)
    _js(R, P, "https://justbel.info/", T)
    b = _essai(R, P, "https://lkfl.portal.nalog.gov.by/debtor/", voir=2500)
    if b:
        _liens(b, r"debt|xls|zip|csv|captcha")
    b = _essai(R, P, "https://lkfl.portal.nalog.gov.by/en/smp-registry"); x = b.decode("utf-8", "replace"); print("    captcha :", len(re.findall("(?i)captcha", x)), "| champs :", re.findall(r"<(?:input|select)[^>]*?name=\"([^\"]{1,80})", x)[:20], flush=True)
    for u in ("https://portal.eaeunion.org/robots.txt", "https://tech.eaeunion.org/robots.txt", "https://nsi.eaeunion.org/robots.txt", "https://opendata.eaeunion.org/robots.txt",
              "https://portal.eaeunion.org/", "https://tech.eaeunion.org/", "https://nsi.eaeunion.org/", "https://opendata.eaeunion.org/", "https://tech.eaeunion.org/tech/registers/35-1/ru/registryList/conformityDocs"):
        b = _essai(R, P, u, voir=500)
        if b and not u.endswith("txt"):
            _liens(b, r"regist|reestr|data|sites"); print("    programmes :", re.findall(r'src="([^"]+\.js[^"]*)"', b.decode("utf-8", "replace"))[:12], flush=True)
