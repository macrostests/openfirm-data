"""Minnesota : licences du ministère du Travail (DLI), sites suivis par l'agence de l'environnement (MPCA), portails ouverts."""
import io, json, re, urllib.parse, zipfile


def sonde(R):
    P = R.Poli(); pd = R.pd

    def j(u, **k):
        try:
            c, e, b = P.lire(u, **k); return json.loads(b) if c == 200 else print("  code", c, u[:120])
        except Exception as x:
            print("  échec", u[:120], type(x).__name__, str(x)[:120])
    # 1. DLI
    try:
        c, e, b = P.lire("https://secure.doli.state.mn.us/ccld/data/MNDLILicRegCertExport.zip", timeout=300); print("DLI", c, len(b), e.get("Last-Modified"))
        z = zipfile.ZipFile(io.BytesIO(b))
        for n in z.namelist():
            d = pd.read_csv(z.open(n), dtype=str, encoding_errors="replace", on_bad_lines="skip", low_memory=False); print(n, len(d), list(d.columns))
            for k in d.columns:
                if d[k].nunique() < 40:
                    print("   ", k, d[k].value_counts().head(25).to_dict())
    except Exception as x:
        print("DLI échec", type(x).__name__, str(x)[:200])
    # 2. ArcGIS : recherche
    for q in ('"Minnesota Pollution Control Agency" AND (neighborhood OR "agency interests" OR permitted)', "minneapolis license", "saint paul business license", "minnesota licensed", "minnesota businesses", "hennepin business", "minnesota liquor", "minnesota food licenses"):
        d = j("https://www.arcgis.com/sharing/rest/search?" + urllib.parse.urlencode({"f": "json", "num": 40, "q": q + ' AND (type:"Feature Service" OR type:"CSV")'})); print("==", q, (d or {}).get("total"))
        for x in (d or {}).get("results", []):
            print("  ", x["title"][:60], "|", x["owner"][:25], "|", x["type"], "|", (x.get("url") or "")[:110], x["id"])
    # 3. catalogues
    for h in ("https://information.stpaul.gov", "https://opendata.minneapolismn.gov", "https://gis-hennepin.hub.arcgis.com", "https://gis.data.mn.gov"):
        d = j(h + "/api/feed/dcat-us/1.1.json"); D = (d or {}).get("dataset", []); print("==", h, len(D))
        for x in D:
            if re.search(r"licen|business|vendor|permit|contractor|payment|neighborhood|agency interest|feedlot|liquor|food|facilit|certificate", x["title"], re.I):
                print("  ", x["title"][:80], "|", x.get("identifier", "")[-60:], "|", re.sub("<.*?>", "", str(x.get("license")))[:60])
    # 4. copies libres
    for u in ("https://huggingface.co/api/datasets?search=minnesota&limit=60", "https://api.github.com/search/repositories?q=minnesota+business+entities", "https://zenodo.org/api/records?q=minnesota+business+registrations&size=15"):
        d = j(u); d = d if isinstance(d, list) else (d or {}).get("items") or ((d or {}).get("hits") or {}).get("hits") or []
        print("==", u[:60], [(x.get("full_name") or x.get("id"), (x.get("description") or x.get("title") or "")[:50] if not str(u).startswith("https://hug") else "") for x in d][:60])
