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


def _prog(R, P, u, motifs):
    b = _essai(R, P, u, timeout=120); t = b.decode("utf-8", "replace")
    A = sorted({x for x in re.findall(r"[\"'`]([^\"'`\s]{4,200})[\"'`]", t) if re.search(r"^https?://|^/?(?:spd|api|tech|odata|opendata|assets|portal)/|find\?|aggregate|collection", x)}); print("    adresses :", [a for a in A if "w3.org" not in a][:90], flush=True); vu = 0
    for m in re.finditer(motifs, t):
        vu += 1
        if vu <= 14:
            print("    ~", re.sub(r"\s+", " ", t[max(0, m.start() - 220):m.end() + 320]), flush=True)
    return t


def _forme(R, o, k="", n=0, d=None):
    d = {} if d is None else d
    if isinstance(o, dict):
        for a, v in o.items():
            _forme(R, v, k + "." + a, n + 1, d)
    elif isinstance(o, list):
        d[k + "[]"] = len(o)
        for v in o[:1]:
            _forme(R, v, k + "[]", n + 1, d)
    else:
        d[k] = R.masque(o)
    return d


SPD, COL = "https://tech.eaeunion.org/spd2", "kbdallread.service-prop-35_1-conformityDocDetailsType"


def sonde(R):
    # 31.12 : grp.nalog.gov.by (un numéro à la fois) répond 429 après cinq demandes : ne plus l'interroger. Registre des PME (lkfl) : captcha.
    import time, urllib.request, urllib.error
    P = R.Poli()
    try:
        c, e, b = P.lire("https://api.justbel.info/api/LiquidationAPI/FindMyRequest?" + urllib.parse.urlencode({"registrationNumber": "", "name": "", "publishDateFrom": "2026-12-01", "publishDateTo": "2026-12-07", "startLiquidationDateFrom": "", "startLiquidationDateTo": "", "entityState": "all"}))
        print("[by] justbel", c, b.decode("utf-8", "replace")[:300] if c != 200 else len(b), flush=True)
    except Exception as x:
        print("[by] justbel", type(x).__name__, str(x)[:100], flush=True)
    T = {"Content-Type": "text/plain", "Accept": "application/json"}
    def dem(ch, q, t=120):
        d = time.time()
        try:
            c, e, b = P.lire(SPD + ch, data=json.dumps(q).encode(), entetes=T, timeout=t)
        except Exception as x:
            print("[by] EAEU", ch[:90], type(x).__name__, str(x)[:120], f"{time.time() - d:.0f} s", flush=True); return None
        print("[by] EAEU", c, len(b), ch[:60], f"{time.time() - d:.1f} s", b.decode("utf-8", "replace")[:200] if c != 200 else "", flush=True)
        try:
            return json.loads(b) if c == 200 else None
        except Exception:
            print("    pas du json", flush=True)
    j = dem(f"/find?collection={COL}&limit=1", {"unifiedCountryCode.value": "BY"}); print("    ", _forme(R, j), flush=True)
    a = {"applicantDetails": 1, "docStartDate": 1, "unifiedCountryCode": 1}
    j = dem(f"/find?collection={COL}&limit=200&fields=" + urllib.parse.quote(json.dumps(a)), {"unifiedCountryCode.value": "BY"})
    if isinstance(j, list) and j:
        print("     champs", collections_compte(j), flush=True)
    j = dem(f"/aggregate?collection={COL}", [{"$match": {"unifiedCountryCode.value": "BY"}}, {"$count": "n"}]); print("    total BY", j if j and len(str(j)) < 200 else R.masque(j), flush=True)
    j = dem("/aggregate?collection=kbdallread.service-prop-35_1-conformityDocDetailsType-cache2", [{"$limit": 1}]); print("    ", _forme(R, j), flush=True)


def collections_compte(L):
    d = {}
    for x in L:
        for k, v in (x.get("applicantDetails") or {}).items():
            d.setdefault(k, 0); d[k] += v not in (None, "", [], {})
    return d
