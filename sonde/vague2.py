"""Sonde : colonnes des fichiers environnement, paiements, dette fiscale. Colonnes et totaux seulement."""
import json, re, urllib.parse, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)", "Accept": "*/*"}
def p(u, n=60000, t=45):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t) as r: return r.read(n) + f" [taille {r.headers.get('Content-Length')}]".encode()
    except Exception as e: return f"erreur {type(e).__name__} {str(e)[:100]}".encode()
j = lambda u: json.loads(p(u, 9**9).rsplit(b" [taille", 1)[0])
print("## paiements", p("https://check-payment-practices.service.gov.uk/export/csv/").decode("utf8", "replace").split("\n")[0][850:])
print("## esclavage", p("https://downloads.modern-slavery-statement-registry.service.gov.uk/publicdownloads/StatementSummaries2025.csv").decode("utf8", "replace").split("\n")[0][:3000])
d = j("https://data.ademe.fr/data-fair/api/v1/datasets/9nd9avrbto3l14md-wkode4o")
print("## ges", [x["key"] for x in d["schema"]], d.get("license"), d.get("dataUpdatedAt"))
for f in ("Nao_Previdenciario",):
    print("## pgfn", [(x, y) for x, y in re.findall(r'href="([^"]+)"[^>]*>([^<]*)', p("https://dadosabertos.pgfn.gov.br/").decode("latin1"))][-8:])
q = urllib.parse.urlencode({"$select": "tipodocproveedor,count(*) n,count(distinct documento_proveedor) f", "$group": "tipodocproveedor", "$order": "n desc"})
print("## secop", p("https://www.datos.gov.co/resource/jbjy-vk9h.json?" + q)[:1500])
r = j("https://www.data.gouv.fr/api/1/datasets/?q=installations+classees+protection+environnement&page_size=5")
print("## icpe", [(x["title"], [(y["title"][:50], y["url"][:160]) for y in x["resources"]][:4]) for x in r["data"]])
print("## ghg", re.findall(r'href="([^"]+(?:xlsx|zip|xlsb)[^"]*)"', p("https://www.epa.gov/ghgreporting/data-sets", 9**7).decode("utf8", "replace")))
