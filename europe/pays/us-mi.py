# Michigan : recherche de listes ouvertes d'entreprises (le registre de l'État a un contrôle anti-robot : jamais lu)
import io, json, re, urllib.parse, zipfile


def sonde(R):
    P = R.Poli(); q = urllib.parse.quote

    def J(u, **k):
        c, e, b = P.lire(u, **k); return json.loads(b)

    def essai(nom, f):
        try:
            f()
        except Exception as x:
            print(f"!! {nom} : {type(x).__name__} {str(x)[:160]}", flush=True)

    def base():
        R.r2().download_file("openfirm-site", "_state/europe/us-mi/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet")
        print("BASE", len(a), a["source"].str[:45].value_counts().to_dict(), a["statut"].value_counts().to_dict())

    def pages():
        for u in ("https://www.michigan.gov/lara/bureau-list/cscl/corps", "https://www.michigan.gov/lara/bureau-list/cscl/corps/mibrp/new-system", "https://www.michigan.gov/lara/bureau-list/cscl/corps/frequently-asked-questions", "https://www.michigan.gov/lara/bureau-list/bpl/license-lists-and-reports", "https://www.michigan.gov/lara/bureau-list/lcc/licensing-list", "https://www.michigan.gov/cra/resources/cannabis-regulatory-agency-licensing-reports", "https://zephira.ai/michigans-mibusiness-registry-one-of-the-most-open-company-registers-in-the-us/"):
            try:
                c, e, b = P.lire(u); t = b.decode("utf-8", "replace"); x = re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", t); x = re.sub(r"\s+", " ", x)
                L = [l for l in dict.fromkeys(re.findall(r'href="([^"]+)"', t)) if re.search(r"(?i)\.xlsx|\.csv|\.zip|bulk|purchas|data-?set|license-?list|directory", l)]
                print("PAGE", u[-60:], c, len(b), L[:15], [x[max(0, m.start() - 120):m.end() + 200] for m in list(re.finditer(r"(?i)\bbulk\b|purchase (?:a|the) (?:list|data)|entire database|download(?:able)? (?:list|data)", x))[:4]], flush=True)
            except Exception as z:
                print("PAGE", u[-60:], type(z).__name__, str(z)[:100])

    def socrata():
        for s in ("business", "licenses", "vendors", "payments", "corporations", "companies"):
            j = J(f"https://data.michigan.gov/api/catalog/v1?search_context=data.michigan.gov&domains=data.michigan.gov&limit=20&q={s}")
            print("SOCRATA", s, [(r["resource"]["id"], r["resource"]["name"][:60], str(r["resource"].get("data_updated_at"))[:10]) for r in j["results"]])

    def detroit():
        for s in ("business licenses", "parcels owner", "vendors contracts"):
            j = J("https://detroitdata.org/api/3/action/package_search?rows=12&q=" + q(s))
            print("DETROIT", s, j["result"]["count"], [(r["name"], [(x["format"], x["url"][:150]) for x in r["resources"] if x["format"].lower() in ("csv", "arcgis geoservices rest api", "esri rest")][:2]) for r in j["result"]["results"]])

    def arcgis():
        for s in ("parcels owner Michigan county", "tax parcels Michigan", "parcels Detroit", "business license Michigan", "businesses Michigan", "Michigan licensed businesses", "parcels Oakland County Michigan", "parcels Wayne County Michigan", "parcels Macomb County Michigan", "parcels Genesee County Michigan", "parcels Washtenaw County"):
            j = J("https://www.arcgis.com/sharing/rest/search?f=json&num=25&sortField=numViews&sortOrder=desc&q=" + q(s + ' AND type:"Feature Service" AND access:public'))
            print("AGOL", s, j.get("total"), [(r["title"][:45], r["owner"][:22], (r.get("url") or "")[:130]) for r in j.get("results", [])][:25])

    def libres():
        for s in ("michigan business", "michigan companies", "michigan corporations", "us business entities", "secretary of state business"):
            print("HF", s, [(r["id"], r.get("downloads")) for r in J("https://huggingface.co/api/datasets?limit=15&search=" + q(s))])
        for s in ("michigan business entity data", "michigan LARA corporations", "michigan business registry"):
            print("GH", s, [(r["full_name"], r["size"], (r["description"] or "")[:60]) for r in J("https://api.github.com/search/repositories?per_page=10&q=" + q(s))["items"]])
        print("ZEN", [(r["id"], r["metadata"]["title"][:70]) for r in J("https://zenodo.org/api/records?size=10&q=" + q('michigan AND (corporations OR "business registry" OR companies) AND resource_type.type:dataset'))["hits"]["hits"]])

    def frs():
        c, e, b = P.lire("https://ordsext.epa.gov/FLA/www3/state_files/state_combined_mi.zip", timeout=400); z = zipfile.ZipFile(io.BytesIO(b)); print("FRS", len(b), [(i.filename, i.file_size) for i in z.infolist()])
        d = R.pd.read_csv(z.open(next(x for x in z.namelist() if "ORGANIZATION_FILE" in x.upper())), dtype=str, encoding_errors="replace", on_bad_lines="skip"); print(len(d), d["ORG_NAME"].nunique(), list(d.columns))

    def alcool():
        c, e, b = P.lire("https://www.michigan.gov/lara/-/media/Project/Websites/lara/lcc/License-Lists/Master-License-List.xlsx"); d = R.pd.read_excel(io.BytesIO(b), dtype=str, header=None); print("MLCC", len(b), d.shape, d.head(5).values.tolist())

    for n, f in list(locals().items()):
        if callable(f) and n in ("base", "pages", "socrata", "detroit", "arcgis", "libres", "frs", "alcool"):
            essai(n, f)
