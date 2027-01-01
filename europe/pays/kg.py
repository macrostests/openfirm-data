import json, re, urllib.parse


def _essai(R, P, u, voir=0, **k):
    try:
        c, e, b = P.lire(u, timeout=k.pop("timeout", 30), **k)
    except R.Refus as x:
        print("[kg] REFUS", u[:150], str(x)[:120], flush=True); return b""
    except Exception as x:
        print("[kg] raté", u[:150], type(x).__name__, str(x)[:120], flush=True); return b""
    t = re.search(rb"(?is)<title[^>]*>(.*?)</title>", b)
    print("[kg]", c, len(b), (e.get("content-type") or "")[:40], u[:150], "| titre :", t.group(1).decode("utf-8", "replace").strip()[:100] if t else "", flush=True)
    if voir and c == 200:
        x = b.decode("utf-8", "replace"); x = re.sub(r"(?is)<(script|style).*?</\1>|<[^>]+>", " ", x); print("    texte :", re.sub(r"\s+", " ", x)[:voir], flush=True)
    return b if c == 200 else b""


def _liens(b, motif="."):
    L = sorted(set(re.findall(r'(?i)(?:href|src)="([^"]+)"', b.decode("utf-8", "replace")))); L = [x for x in L if re.search(motif, x, re.I)]
    print("    liens :", len(L), L[:60], flush=True); return L


SPD, COL = "https://tech.eaeunion.org/spd2", "kbdallread.service-prop-35_1-conformityDocDetailsType"


def _dem(R, P, ch, q, t=170):
    import time
    d = time.time()
    try:
        c, e, b = P.lire(SPD + ch, data=json.dumps(q).encode(), entetes={"Content-Type": "text/plain", "Accept": "application/json"}, timeout=t)
    except Exception as x:
        print("[kg] EAEU", type(x).__name__, str(x)[:120], f"{time.time() - d:.0f} s", flush=True); return None
    print("[kg] EAEU", c, len(b), f"{time.time() - d:.1f} s", b.decode("utf-8", "replace")[:200] if c != 200 else "", flush=True)
    return json.loads(b).get("result") if c == 200 else None


def sonde(R):
    P = R.Poli()
    print("[kg] documents délivrés :", _dem(R, P, f"/aggregate?collection={COL}", [{"$match": {"unifiedCountryCode.value": "KG"}}, {"$count": "n"}]), flush=True)
    for u in ("https://data.gov.kg/robots.txt", "https://data.gov.kg/", "https://zakupki.gov.kg/popp/", "https://zakupki.gov.kg/popp/home.xhtml", "https://ocds.zakupki.gov.kg/", "http://ocds.zakupki.gov.kg/api/tendering", "https://open.zakupki.gov.kg/", "https://www.stat.gov.kg/ru/", "https://stat.gov.kg/ru/opendata/",
              "https://www.nbkr.kg/", "https://www.kse.kg/", "https://www.tunduk.kg/", "https://portal.tunduk.kg/", "https://minstroy.gov.kg/", "https://gosstroy.gov.kg/", "https://www.geology.kg/", "https://mnr.gov.kg/", "https://htp.kg/", "https://cci.kg/", "https://license.gov.kg/", "https://e-license.gov.kg/",
              "https://tourism.gov.kg/", "https://fsa.gov.kg/", "https://finnadzor.gov.kg/", "https://finance.kg/", "https://customs.gov.kg/", "https://salyk.kg/", "https://cabinet.salyk.kg/", "https://www.osoo.kg/", "https://budget.okmot.kg/", "https://economist.kg/"):
        b = _essai(R, P, u, voir=300)
        if b:
            _liens(b, r"лиценз|licen|reest|реестр|regist|open|data|api|suppl|post|dolzh|\.xls|\.csv")
