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
    b = _essai(R, P, "https://zakupki.gov.kg/robots.txt", voir=400)
    b = _essai(R, P, "https://zakupki.gov.kg/popp/", voir=0); x = b.decode("utf-8", "replace"); print("    portail nouveau :", [x[max(0, m.start() - 250):m.start() + 60] for m in re.finditer("новый веб", x)][:2], flush=True)
    b = _essai(R, P, "https://zakupki.gov.kg/popp/view/services/registry/suppliers.xhtml", voir=3000); x = b.decode("utf-8", "replace")
    print("    formulaires :", re.findall(r"<form[^>]*>", x)[:6], "\n    saisies :", re.findall(r"<(?:input|select)[^>]*>", x)[:25], "\n    th :", [re.sub("<[^>]+>", " ", t)[:60] for t in re.findall(r"(?is)<th.*?</th>", x)][:20],
          "\n    widgets :", re.findall(r'PrimeFaces\.cw\("[^"]+","[^"]+",\{.{0,300}', x)[:12], "\n    lignes :", re.findall(r"(?is)<tr[^>]*data-r[ki].*?</tr>", x)[:2], flush=True)
    b = _essai(R, P, "https://zakupki.gov.kg/popp/view/services/registry/procurementEntities.xhtml", voir=600)
    for u in ("https://elicense.gov.kg/", "https://record.minjust.gov.kg/", "https://trade.okmot.kg/", "https://zakupki.okmot.kg/", "https://fsa.gov.kg/deyatelnost/%D0%BB%D0%B8%D1%86%D0%B5%D0%BD%D0%B7%D0%B8%D0%BE%D0%BD%D0%BD%D0%BE-%D1%80%D0%B0%D0%B7%D1%80%D0%B5%D1%88%D0%B8%D1%82%D0%B5%D0%BB%D1%8C%D0%BD%D0%B0%D1%8F/",
              "https://cci.kg/reestry/reestr-ehksporterov.html", "https://mnr.gov.kg/ru/", "https://nas.gov.kg/", "https://minstroy.kg/", "https://tunduk.gov.kg/", "https://budget.okmot.kg/", "https://openbudget.gov.kg/", "https://mineconom.gov.kg/", "https://export.gov.kg/", "https://trade.kg/", "https://katalog.zakupki.gov.kg/", "https://bankrot.gov.kg/", "https://www.kse.kg/ru/Listing", "https://data.egov.kg/", "https://med.kg/", "https://pharm.kg/"):
        b = _essai(R, P, u, voir=500)
        if b:
            _liens(b, r"лиценз|licen|reest|реестр|regist|open|data|api|suppl|dolzh|\.xls|\.csv|index-|main")
    r = _dem(R, P, f"/aggregate?collection={COL}", [{"$match": {"unifiedCountryCode.value": "KG"}}, {"$sort": {"_id": -1}}, {"$limit": 2000}, {"$project": {"docStartDate": 1, "applicantDetails": 1}}]) or []
    print("[kg] exemple structure :", R.masque(json.dumps(r[0]["applicantDetails"], ensure_ascii=False))[:1500] if r else None, flush=True)
    import collections
    A = [(a[0] if isinstance(a, list) and a else a) or {} for a in (x.get("applicantDetails") for x in r)]; C = collections.Counter(k for a in A for k in a if a.get(k)); print("    champs :", dict(C), flush=True)
    print("    pays :", collections.Counter(str((a.get("unifiedCountryCode") or {}).get("value")) for a in A).most_common(6), "| id :", collections.Counter(re.sub(r"\d", "9", json.dumps(a.get("businessEntityId")))[:120] for a in A).most_common(6), "| dates", sorted(str(x.get("docStartDate"))[:30] for x in r)[:1], flush=True)
    print("    noms distincts :", len({a.get("businessEntityName") for a in A if isinstance(a.get("businessEntityName"), str)}), flush=True)
