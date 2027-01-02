"""Arkansas : sources ouvertes de l'État et des villes (le fichier du registre est payant)."""
import importlib.util, json, os, re
_s = importlib.util.spec_from_file_location("pays_us_ok", os.path.join(os.path.dirname(os.path.abspath(__file__)), "us-ok.py")); K = importlib.util.module_from_spec(_s); _s.loader.exec_module(K)


def sonde(R):
    P = R.Poli()
    for u, m in (("https://static.ark.org/portal/forms/subServicesBulk.html", "."), ("https://labor.arkansas.gov/resources/rosters/", r"roster|xls|csv|pdf|list"), ("https://transparency.arkansas.gov/", "."),
                 ("https://www.arkansas.gov/clb/search.html?advanced=n", "."), ("https://adeq.state.ar.us/home/databases.aspx", r"data|search|csv|xls"), ("https://www.dfa.arkansas.gov/online-services/businesses/", r"search|list|permit|lookup"),
                 ("https://www.littlerock.gov/business/little-rock-business-portal/", r"data|list|map")):
        b = K._voir(P, R, u, u); K._liens(b, u, m)
        if "Bulk" in u and b:
            print(re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<[^>]+>", " ", b.decode("utf-8", "replace")))[:3500])
    for u in ("https://gis.arkansas.gov/arcgis/rest/services/FEATURESERVICES/Environment/FeatureServer", "https://gis.arkansas.gov/arcgis/rest/services/FEATURESERVICES/Structure/FeatureServer", "https://maps.fayetteville-ar.gov/server/rest/services"):
        b = K._voir(P, R, u, u + "?f=json")
        try:
            j = json.loads(b); print([(x["id"], x["name"]) for x in j.get("layers", [])], [x["name"] for x in j.get("services", [])], j.get("folders"))
            for x in j.get("layers", []):
                if re.search(r"(?i)facil|permit|business|licen", x["name"]):
                    c = json.loads(P.lire(f"{u}/{x['id']}/query?where=1%3D1&returnCountOnly=true&f=json")[2]); f = json.loads(P.lire(f"{u}/{x['id']}?f=json")[2]); print("  ", x["name"], c, [y["name"] for y in f.get("fields") or []])
        except Exception as x:
            print("  illisible", type(x).__name__, str(x)[:100])
    for u in ("https://ordsext.epa.gov/FLA/www3/state_files/state_combined_ar.zip", "https://ordsext.epa.gov/FLA/www3/state_files/state_combined_ok.zip", "https://data.sba.gov/api/3/action/package_show?id=7-a-504-foia"):
        b = K._voir(P, R, u, u, maxi=200000)
        if "sba" in u and b:
            try:
                print([(x["name"], x["url"]) for x in json.loads(b)["result"]["resources"]], json.loads(b)["result"].get("license_title"))
            except Exception as x:
                print(type(x).__name__)
    for u in ("https://api.github.com/search/repositories?q=oklahoma+corporations+secretary+of+state", "https://api.github.com/search/repositories?q=arkansas+secretary+of+state+business", "https://huggingface.co/api/datasets?search=oklahoma&limit=50", "https://huggingface.co/api/datasets?search=arkansas&limit=50",
              "https://zenodo.org/api/records?size=10&q=%2Boklahoma+%2Bbusinesses+%2Bregistry"):
        b = K._voir(P, R, u, u)
        try:
            j = json.loads(b); j = j.get("items") or j.get("hits", {}).get("hits") if isinstance(j, dict) else j
            print([(x.get("full_name") or x.get("title") or x.get("id")) for x in j or []])
        except Exception as x:
            print("  illisible", type(x).__name__)
