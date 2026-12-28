"""Ce que les pays publient en plus du registre : noms de colonnes et totaux seulement, jamais une valeur (personnes)."""
import concurrent.futures as cf, csv, io, json, re, sys, urllib.request
U = {"User-Agent": "OpenFirm/1.0 (+https://openfirm.ch; contact@openfirm.ch)", "Accept-Encoding": "identity"}
def o(u, data=None, h=None): return urllib.request.urlopen(urllib.request.Request(u, data=data, headers={**U, **(h or {})}), timeout=40)
def cles(x, p="", n=0):
    if isinstance(x, dict) and n < 4: return [k for a, b in x.items() for k in cles(b, p + a + ".", n + 1)]
    if isinstance(x, list) and x: return cles(x[0], p + "[].", n)
    return [p.rstrip(".")]
def lv():
    for q in ("maksātnespējas", "Uzņēmumu reģistrs"):
        for p in json.loads(o("https://data.gov.lv/dati/api/3/action/package_search?rows=40&q=" + urllib.request.quote(q)).read())["result"]["results"]:
            for x in p["resources"]:
                if x["url"].endswith(".csv") and re.search("insolv|benefic|member|officer|stockholder|liquidat|procurat|maksat", x["url"]):
                    print("LV", p.get("license_title"), x["url"], o(x["url"]).readline().decode("utf-8-sig").strip()[:400], flush=True)
def json_(nom, u, data=None, h=None):
    r = o(u, data, h); d = json.loads(r.read(4_000_000)); print(nom, r.status, sorted(set(cles(d)))[:60], flush=True)
T = {
 "lv": lv,
 "no-roles": lambda: json_("NO rôles", "https://data.brreg.no/enhetsregisteret/api/enheter/923609016/roller"),
 "no-comptes": lambda: json_("NO comptes", "https://data.brreg.no/regnskapsregisteret/regnskap/923609016"),
 "no-roles-tout": lambda: print("NO rôles, tout", dict(o("https://data.brreg.no/enhetsregisteret/api/roller/totalbestand").headers)),
 "no-signature": lambda: json_("NO signature", "https://data.brreg.no/fullmakt/enheter/923609016/signatur"),
 "dk-comptes": lambda: json_("DK comptes", "http://distribution.virk.dk/offentliggoerelser/_search", json.dumps({"size": 1, "track_total_hits": True}).encode(), {"Content-Type": "application/json"}),
 "fr-bodacc": lambda: print("FR faillites", o("https://bodacc-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/annonces-commerciales/records?select=count(*)%20as%20n,min(dateparution)%20as%20d,max(dateparution)%20as%20f&where=familleavis%3D%22collective%22&limit=1").read()[:300]),
 "fr-bodacc-licence": lambda: print("FR licence", json.loads(o("https://bodacc-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/annonces-commerciales").read())["metas"]["default"].get("license")),
 "fr-recherche": lambda: json_("FR recherche entreprises", "https://recherche-entreprises.api.gouv.fr/search?q=441639465"),
 "be-nbb": lambda: print("BE", o("https://developer.cbso.nbb.be/").status),
 "sk-comptes": lambda: json_("SK", "https://www.registeruz.sk/cruz-public/api/uctovna-jednotka?id=1"),
 "sk-rpo": lambda: json_("SK RPO", "https://api.statistics.sk/rpo/v1/search?identifier=35757442"),
 "cz-ares": lambda: json_("CZ registre public", "https://ares.gov.cz/ekonomicke-subjekty-v-be/rest/ekonomicke-subjekty-vr/45274649"),
 "cz-justice": lambda: print("CZ dataor", json.loads(o("https://dataor.justice.cz/api/3/action/package_list").read())["result"][:8]),
 "pl-krs": lambda: json_("PL KRS", "https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000006865?rejestr=P&format=json"),
 "fi": lambda: json_("FI", "https://avoindata.prh.fi/opendata-ytj-api/v3/companies?businessId=0112038-9"),
 "br-qsa": lambda: print("BR", o("https://arquivos.receitafederal.gov.br/").status),
 "se-comptes": lambda: print("SE", o("https://bolagsverket.se/apierochoppnadata/hamtaforetagsinformation/vardefulladatamangder.5528.html").status),
 "nl": lambda: print("NL", o("https://www.kvk.nl/en/ordering-products/kvk-financial-statements-open-data-set/").status),
 "jp-edinet": lambda: print("JP", o("https://api.edinet-fsa.go.jp/api/v2/documents.json?date=2026-06-30&type=1").read(200)),
 "gb-gazette": lambda: json_("GB faillites", "https://www.thegazette.co.uk/insolvency/notice/data.json?results-page-size=1"),
}
def go(k):
    try: T[k]()
    except Exception as e: print(k, "ECHEC", type(e).__name__, str(e)[:150], getattr(e, "read", lambda n=0: b"")(150), flush=True)
with cf.ThreadPoolExecutor(12) as p: list(p.map(go, T))
