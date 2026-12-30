"""Sonde : environnement, délais de paiement, marchés publics américains. Colonnes et totaux seulement."""
import concurrent.futures as F, json, re, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)", "Accept": "*/*"}
S = {
 "gb-paiements": "https://check-payment-practices.service.gov.uk/export/csv/",
 "gb-esclavage": "https://modern-slavery-statement-registry.service.gov.uk/search/download",
 "gb-esclavage2": "https://modern-slavery-statement-registry.service.gov.uk/download",
 "fr-ges": "https://data.ademe.fr/data-fair/api/v1/datasets?q=bilan-ges&size=6&select=id,title,count",
 "fr-rge": "https://data.ademe.fr/data-fair/api/v1/datasets/liste-des-entreprises-rge-2/lines?size=1",
 "fr-icpe": "https://georisques.gouv.fr/api/v1/installations_classees?code_insee=13055&page_size=1",
 "fr-bio": "https://www.data.gouv.fr/api/1/datasets/?q=installations+classees&page_size=5",
 "us-usa": ("https://api.usaspending.gov/api/v2/recipient/", {"order": "desc", "sort": "amount", "page": 1, "limit": 1000, "award_type": "all"}),
 "us-usa-fin": ("https://api.usaspending.gov/api/v2/recipient/", {"order": "desc", "sort": "amount", "page": 150, "limit": 1000, "award_type": "contracts"}),
 "us-ghg": "https://www.epa.gov/ghgreporting/data-sets",
 "us-echo": "https://echo.epa.gov/files/echodownloads/echo_exporter.zip",
 "eu-ets": "https://climate.ec.europa.eu/eu-action/eu-emissions-trading-system-eu-ets/union-registry_en",
 "eu-ied": "https://www.eea.europa.eu/api/SITE/datahub?q=industrial",
 "ca-contrats": "https://open.canada.ca/data/api/3/action/package_search?q=proactive+disclosure+contracts&rows=3",
 "ca-corp": "https://ised-isde.canada.ca/cc/lgcy/fdrlCrpSrch.html",
 "au-austender": "https://api.tenders.gov.au/ocds/findByDates/contractPublished/2026-11-01T00:00:00Z/2026-11-02T00:00:00Z",
 "ec": "https://mercadodevalores.supercias.gob.ec/reportes/directorioCompanias.jsf",
 "br-divida": "https://dadosabertos.pgfn.gov.br/", "br-embargos": "https://portaldatransparencia.gov.br/download-de-dados/ceis",
 "br-ibama": "https://dadosabertos.ibama.gov.br/api/3/action/package_search?q=auto&rows=5",
 "ua-prozorro": "https://public-api.prozorro.gov.ua/api/2.5/contracts?limit=1",
 "co-secop": "https://www.datos.gov.co/resource/jbjy-vk9h.json?$limit=1",
 "cz-smlouvy": "https://data.smlouvy.gov.cz/", "sk-crz": "https://www.crz.gov.sk/export/2026-12-01.zip",
 "gb-contrats": "https://www.contractsfinder.service.gov.uk/Published/Notices/OCDS/Search?limit=1",
}
def lire(k):
    try:
        u, d = S[k] if isinstance(S[k], tuple) else (S[k], None)
        with urllib.request.urlopen(urllib.request.Request(u, headers={**UA, **({"Content-Type": "application/json"} if d else {})}, data=json.dumps(d).encode() if d else None), timeout=40) as r:
            b = r.read(600000); t = b.decode("utf8", "replace"); n = r.headers.get("Content-Length")
        try: j = json.loads(t)
        except ValueError:
            return (n, r.headers.get("Content-Type"), t.split("\n")[0][:900] if "html" not in t[:300].lower() else re.findall(r'href="([^"]+(?:zip|csv|xlsx?|download|export)[^"]*)"', t)[:25])
        if k.startswith("us-usa"): return j.get("page_metadata"), sorted(j["results"][0]) if j.get("results") else j
        if "results" in j and isinstance(j["results"], list) and j["results"] and "id" in j["results"][0]: return [(x["id"], x.get("title"), x.get("count")) for x in j["results"]]
        def forme(x, p=0): return {a: forme(b, p + 1) for a, b in list(x.items())[:60]} if isinstance(x, dict) and p < 3 else [forme(x[0], p + 1)] if isinstance(x, list) and x and p < 3 else type(x).__name__
        return forme(j)
    except Exception as e: return f"erreur {type(e).__name__} {str(e)[:80]}"
with F.ThreadPoolExecutor(12) as x:
    for k, v in zip(S, x.map(lire, S)): print("##", k, str(v)[:1600], flush=True)
