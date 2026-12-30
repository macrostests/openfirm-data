"""Sonde : sources ouvertes de comptes, d'effectifs et d'associations dans d'autres pays. Colonnes et totaux seulement."""
import concurrent.futures as F, json, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)", "Accept": "*/*"}
S = {
 "nz-assoc": "http://www.odata.charities.govt.nz/Organisations?$top=1&$format=json",
 "nz-assoc-comptes": "http://www.odata.charities.govt.nz/GrpOrgAllReturns?$top=1&$format=json",
 "cz-res": "https://opendata.csu.gov.cz/soubory/od/od_org03/res_data.csv",
 "cz-res2": "https://opendata.czso.cz/data/od_org03/res_data.csv",
 "au-acnc": "https://data.gov.au/data/api/3/action/package_search?q=acnc+annual+information+statement&rows=8",
 "au-ato": "https://data.gov.au/data/api/3/action/package_search?q=corporate+tax+transparency&rows=5",
 "sk-uz": "https://www.registeruz.sk/cruz-public/api/uctovne-zavierky?zmenene-od=2026-12-01&max-zaznamov=5",
 "il": "https://data.gov.il/api/3/action/package_search?q=companies&rows=10",
 "hr": "https://data.gov.hr/ckan/api/3/action/package_search?q=financijski&rows=8",
 "rs": "https://data.gov.rs/api/1/datasets/?q=finansijski&page_size=8",
 "si": "https://podatki.gov.si/api/3/action/package_search?q=letna+poročila&rows=8".replace("č", "%C4%8D"),
 "gr": "https://data.gov.gr/api/v1/query/", "ec": "https://appscvsmovil.supercias.gob.ec/ranking/recursos/bi_ranking.csv",
 "cl": "https://www.sii.cl/estadisticas/nominapersonasjuridicas.htm", "cl2": "https://datos.gob.cl/api/3/action/package_search?q=empresas&rows=10",
 "pe": "https://www.datosabiertos.gob.pe/api/3/action/package_list", "md": "https://dataset.gov.md/api/3/action/package_search?q=situatii+financiare&rows=8",
 "bg": "https://data.egov.bg/api/listDatasets", "at": "https://www.data.gv.at/katalog/api/3/action/package_search?q=unternehmen&rows=5",
 "in": "https://www.data.gov.in/catalog/company-master-data", "sg": "https://api-production.data.gov.sg/v2/public/api/datasets?query=acra",
 "uy": "https://catalogodatos.gub.uy/api/3/action/package_search?q=empresas&rows=8", "ie-assoc": "https://publicregister.charitiesregulator.ie/api/public-register/export",
}
def lire(k):
    try:
        with urllib.request.urlopen(urllib.request.Request(S[k], headers=UA), timeout=35) as r:
            b = r.read(400000); t = b.decode("utf8", "replace"); n = r.headers.get("Content-Length")
        try:
            j = json.loads(t); x = j.get("result", j) if isinstance(j, dict) else j
            if isinstance(x, dict) and "results" in x: return [(p["title"] if isinstance(p["title"], str) else p["name"], [(q.get("format"), q.get("url")) for q in p.get("resources", [])][-2:]) for p in x["results"]]
            if "data" in j and k == "rs": return [(p["title"], [q["url"] for q in p["resources"]][:2]) for p in j["data"]]
            y = j.get("d", j) if isinstance(j, dict) else j; y = y.get("results", y) if isinstance(y, dict) else y; y = y.get("value", y) if isinstance(y, dict) else y
            return sorted(y[0]) if isinstance(y, list) and y and isinstance(y[0], dict) else t[:300]
        except ValueError: return (n, t.split("\n")[0][:500])
    except Exception as e: return f"erreur {type(e).__name__} {str(e)[:80]}"
with F.ThreadPoolExecutor(12) as x:
    for k, v in zip(S, x.map(lire, S)): print("##", k, str(v)[:1500], flush=True)
