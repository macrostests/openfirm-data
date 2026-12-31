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
    P = R.Poli()
    D = "djhjyjd46/belarus-business-registry-2026"
    _essai(R, P, f"https://huggingface.co/datasets/{D}/raw/main/README.md", voir=5000)
    b = _essai(R, P, f"https://huggingface.co/api/datasets/{D}/tree/main?recursive=true")
    if b:
        print("    fichiers :", [(x.get("size"), x["path"]) for x in json.loads(b)][:30], flush=True)
    for q in ("belarus", "egr.gov.by", "belarusian", "УНП"):
        b = _essai(R, P, "https://huggingface.co/api/datasets?limit=60&search=" + urllib.parse.quote(q))
        if b:
            print("    jeux :", [d["id"] for d in json.loads(b)], flush=True)
    for q in ("egr.gov.by", "belarus companies", "belarus registry", "ЕГР Беларусь", "grp.nalog.gov.by", "УНП"):
        b = _essai(R, P, "https://api.github.com/search/repositories?per_page=30&q=" + urllib.parse.quote(q))
        if b:
            print("    dépôts :", [(d["full_name"], d["size"], (d.get("license") or {}).get("spdx_id"), (d["description"] or "")[:60]) for d in json.loads(b)["items"]], flush=True)
    for u in ("https://egr.gov.by/api/v2/egr/getShortInfoByRegNum/100000000", "https://grp.nalog.gov.by/api/grp-public/data?unp=100582333&charset=UTF-8&type=json",
              "https://www.portal.nalog.gov.by/grp/", "https://nalog.gov.by/", "https://data.gov.by/", "https://mart.gov.by/", "https://e-pasluga.by/", "https://portal.gov.by/",
              "https://bankrot.gov.by/", "https://justbel.info/", "https://www.cci.by/", "https://www.belstat.gov.by/", "https://www.nbrb.by/", "https://api.nbrb.by/", "https://license.gov.by/",
              "https://export.by/", "https://park.by/", "https://goszakupki.by/", "https://icetrade.by/", "https://minsk.gov.by/", "https://orsha.vitebsk-region.gov.by/torgovyj-reestr/en", "https://minjust.gov.by/", "https://www.ssf.gov.by/", "https://tsouz.belgiss.by/", "https://bcse.by/"):
        b = _essai(R, P, u, timeout=25)
        if b:
            _liens(b, r"reestr|реестр|regist|perech|opendata|open-data|\.xlsx?|\.csv|\.zip|participant|company|firms|enterprise|catalog|rezident")
