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


def _dem(R, P, ch, q, t=170):
    import time
    d = time.time()
    try:
        c, e, b = P.lire(SPD + ch, data=json.dumps(q).encode(), entetes={"Content-Type": "text/plain", "Accept": "application/json"}, timeout=t)
    except Exception as x:
        print("[by] EAEU", type(x).__name__, str(x)[:120], f"{time.time() - d:.0f} s", flush=True); return None
    print("[by] EAEU", c, len(b), f"{time.time() - d:.1f} s", b.decode("utf-8", "replace")[:200] if c != 200 else "", flush=True)
    return json.loads(b).get("result") if c == 200 else None


def _taux(L):
    d = {}
    def f(o, k):
        if isinstance(o, dict):
            for a, v in o.items():
                f(v, k + "." + a)
        elif isinstance(o, list):
            for v in o[:1]:
                f(v, k + "[]")
        elif o not in (None, ""):
            d.setdefault(k, [0, set()]); d[k][0] += 1; d[k][1].add(str(o))
    for x in L:
        f(x, "")
    return d


def sonde(R):
    # 31.12 : grp.nalog.gov.by (un numéro à la fois) répond 429 après cinq demandes : ne plus l'interroger. Registre des PME (lkfl) : captcha.
    P = R.Poli()
    try:
        R.telecharger("https://core.justbel.info/robots.txt", "/tmp/r.txt"); print("[by] robots de core.justbel.info lu", len(open("/tmp/r.txt", "rb").read()), flush=True)
    except Exception as x:
        print("[by] robots de core.justbel.info :", type(x).__name__, str(x)[:120], flush=True)
    for nom, m in (("BY", {"unifiedCountryCode.value": "BY"}), ("demandeur BY, document d'un autre pays", {"unifiedCountryCode.value": {"$ne": "BY"}, "applicantDetails.unifiedCountryCode.value": "BY"}),
                   ("fabricant BY, autre pays", {"unifiedCountryCode.value": {"$ne": "BY"}, "technicalRegulationObjectDetails.manufacturerDetails.unifiedCountryCode.value": "BY"})):
        r = _dem(R, P, f"/aggregate?collection={COL}", [{"$match": m}, {"$count": "n"}]); print("    ", nom, r, flush=True)
        for pas in (0, 60000):
            r = _dem(R, P, f"/aggregate?collection={COL}", [{"$match": m}, {"$skip": pas}, {"$limit": 400}, {"$project": {"applicantDetails": 1, "f": "$technicalRegulationObjectDetails.manufacturerDetails"}}])
            if r:
                for k, (n, v) in _taux(r).items():
                    if "_id" not in k:
                        f = {}
                        for x in v:
                            q = "9" * len(x) if x.isdigit() else "texte"; f[q] = f.get(q, 0) + 1
                        ex = sorted(v)[:4] if re.search("Code|codeList|KindName|SchemeAg", k) and len(v) < 12 else ""
                        print("       ", len(r), k, n, "remplis,", len(v), "valeurs", dict(sorted(f.items(), key=lambda z: -z[1])[:3]), ex, flush=True)
    r = _dem(R, P, f"/aggregate?collection={COL}", [{"$match": {"unifiedCountryCode.value": "BY"}}, {"$group": {"_id": "$applicantDetails.businessEntityId"}}, {"$count": "n"}]); print("     identifiants distincts :", R.masque(r), r if r and "n" in r[0] else "", flush=True)
    r = _dem(R, P, f"/aggregate?collection={COL}", [{"$match": {"unifiedCountryCode.value": "BY"}}, {"$group": {"_id": "$applicantDetails.businessEntityName"}}, {"$count": "n"}]); print("     noms distincts :", r if r and "n" in r[0] else "", flush=True)
    b = _essai(R, P, "https://tech.eaeunion.org/tech/registers/35-1/assets/i18n/data/ru.json").decode("utf-8", "replace"); print("    conditions :", [x[:300] for x in re.findall(r'"([^"]*(?:лиценз|условия|использован)[^"]*)"', b)][:8], flush=True)
