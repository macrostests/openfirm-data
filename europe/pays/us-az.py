"""Arizona : listes officielles hors du registre de l'Arizona Corporation Commission."""
import io, json, re, urllib.parse


def _essai(P, nom, url, f, **k):
    try:
        c, e, b = P.lire(url, **k); print("##", nom, c, len(b), e.get("Content-Type"), e.get("Last-Modified")); f(b)
    except Exception as x:
        print("##", nom, type(x).__name__, str(x)[:200])


def _liens(motif):
    def f(b):
        t = b.decode("utf-8", "replace")
        for u, x in list(dict.fromkeys((u, re.sub(r"<[^>]+>|\s+", " ", x).strip()[:80]) for u, x in re.findall(r'(?is)<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', t) if re.search(motif, u + " " + x, re.I)))[:25]:
            print("  ", u[:200], "|", x)
    return f


def sonde(R):
    P = R.Poli()
    for h in ("https://arizonabusinesscenter.azcc.gov/", "https://azcc.gov/", "https://roc.az.gov/posting-list", "https://azroc.gov/posting-list", "https://data.mesaaz.gov/", "https://openbooks.az.gov/"):
        try:
            print("robots", h, R.permis(h))
        except Exception as x:
            print("robots", h, type(x).__name__, str(x)[:100])
    fichiers = r"\.csv|\.xlsx?|\.zip|\.pdf.*list|download|export|view"
    _essai(P, "roc", "https://roc.az.gov/posting-list", _liens(fichiers))
    _essai(P, "tempe", "https://www.tempe.gov/government/financial-services/sales-tax-licensing/general-business-license/general-business-license-list", _liens(r"click here|showpublished|\.xlsx?|\.csv"))

    def tucson(b):
        d = R.pd.read_csv(io.BytesIO(b), dtype=str, encoding_errors="replace", on_bad_lines="skip"); print(len(d), list(d.columns))
        for c in d.columns:
            print("  ", c, int(d[c].notna().sum()), d[c].nunique(), d[c].value_counts().head(12).to_dict() if re.search("own|type|state", c, re.I) else "")
    _essai(P, "tucson", "https://www.tucsonaz.gov/files/sharedassets/public/v/1/bsd/documents/business-license-downloads/bld_quarterly_2027_1q.csv", tucson)

    def cat(b):
        for r in json.loads(b)["results"]:
            print("  ", r["metadata"]["domain"], r["resource"]["id"], r["resource"]["name"][:80], r["resource"].get("columns_field_name", [])[:12])
    for q in ("domains=data.mesaaz.gov&q=license", "domains=data.mesaaz.gov&q=business", "domains=data.mesaaz.gov&q=vendor", "q=arizona%20business"):
        _essai(P, "socrata " + q, "https://api.us.socrata.com/api/catalog/v1?only=datasets&limit=12&" + q, cat)

    def arc(b):
        for r in json.loads(b).get("results", []):
            print("  ", r["title"][:70], "|", r["owner"], "|", r.get("url"), "|", re.sub(r"<[^>]+>", " ", r.get("licenseInfo") or "")[:120])
    for q in ('"business license" arizona', '"business licenses" (phoenix OR scottsdale OR tempe OR mesa OR glendale OR peoria OR gilbert OR chandler)', 'arizona businesses points', 'arizona contractors licensed', 'pima county parcels', 'arizona licensed facilities'):
        _essai(P, "arcgis " + q, "https://www.arcgis.com/sharing/rest/search?f=json&num=20&q=" + urllib.parse.quote(f'{q} type:"Feature Service"'), arc)
    _essai(P, "tucson sig", "https://publicgis.tucsonaz.gov/open/rest/services/OpenData/OpenData_EconomicDevelopment/MapServer/1?f=json", lambda b: print(b[:2500]))
    _essai(P, "hf", "https://huggingface.co/api/datasets?search=arizona&limit=50", lambda b: print([x["id"] for x in json.loads(b)]))
    _essai(P, "github", "https://api.github.com/search/repositories?q=arizona+corporation+commission&per_page=20", lambda b: print([(x["full_name"], (x["description"] or "")[:60]) for x in json.loads(b)["items"]]))
    _essai(P, "zenodo", "https://zenodo.org/api/records?q=arizona+business+entities&size=10", lambda b: print([x["metadata"]["title"][:80] for x in json.loads(b)["hits"]["hits"]]))
