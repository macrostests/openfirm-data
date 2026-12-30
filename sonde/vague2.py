"""Sonde : sources ouvertes sans compte, états des adresses et noms de colonnes seulement."""
import concurrent.futures as cf, io, json, re, urllib.request, zipfile
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
def ouvrir(u, n=None, t=60, tete=None):
    with urllib.request.urlopen(urllib.request.Request(u, headers={**UA, **(tete or {})}), timeout=t) as r:
        return r.status, r.headers.get("Content-Length"), r.headers.get("Last-Modified"), r.read(n) if n else r.read()
D = {
 "osha25": "https://www.osha.gov/sites/default/largefiles/ITA_300A_Summary_Data_2025_through_08-31-2026.csv",
 "irs1": "https://www.irs.gov/pub/irs-soi/eo1.csv", "irs4": "https://www.irs.gov/pub/irs-soi/eo4.csv",
 "sbti": "https://files.sciencebasedtargets.org/production/files/companies-excel.xlsx",
 "fdic": "https://banks.data.fdic.gov/api/institutions?filters=ACTIVE%3A1&fields=NAME,CERT,ASSET,DEP,NETINC,ROA,WEBADDR,FED_RSSD,REPDTE&limit=2&format=json",
 "fdic2": "https://api.fdic.gov/banks/institutions?filters=ACTIVE%3A1&fields=NAME,CERT,ASSET,DEP,NETINC,ROA,WEBADDR,FED_RSSD,REPDTE&limit=2&format=json",
 "fmcsa": "https://data.transportation.gov/resource/az4n-8mr2.json?$limit=1",
 "gbchar": "https://ccewuksprdoneregsadata1.blob.core.windows.net/data/json/publicextract.charity.zip",
 "gbchar_b": "https://ccewuksprdoneregsadata1.blob.core.windows.net/data/json/publicextract.charity_annual_return_partb.zip",
 "gbchar_h": "https://ccewuksprdoneregsadata1.blob.core.windows.net/data/json/publicextract.charity_annual_return_history.zip",
 "gbchar_a": "https://ccewuksprdoneregsadata1.blob.core.windows.net/data/json/publicextract.charity_annual_return_parta.zip",
 "acnc": "https://data.gov.au/data/api/3/action/package_search?q=acnc&rows=20",
 "ato": "https://data.gov.au/data/api/3/action/package_search?q=corporate+transparency&rows=5",
 "cachar": "https://open.canada.ca/data/api/3/action/package_search?q=list+of+charities+T3010&rows=10",
 "bodacc": "https://bodacc-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/annonces-commerciales/records?limit=1&where=familleavis%3D%22vente%22",
 "bodacc_f": "https://bodacc-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/annonces-commerciales/records?limit=0&group_by=familleavis_lib%2Ctypeavis_lib&select=count(*)",
 "tw": "https://data.gcis.nat.gov.tw/od/file?oid=7E5201D9-CAD2-494E-8920-5319D66F66A1",
 "f5500": "https://www.dol.gov/agencies/ebsa/about-ebsa/our-activities/public-disclosure/foia/form-5500-datasets",
 "f5500z": "https://askebsa.dol.gov/FOIA%20Files/2024/Latest/F_5500_2024_Latest.zip",
 "f5500sf": "https://askebsa.dol.gov/FOIA%20Files/2024/Latest/F_5500_SF_2024_Latest.zip",
 "ppp": "https://data.sba.gov/api/3/action/package_show?id=ppp-foia",
 "eprtr": "https://sdi.eea.europa.eu/catalogue/srv/api/search/records/_search",
 "euets": "https://union-registry-data.ec.europa.eu/report/welcome",
 "nzchar": "https://www.odata.charities.govt.nz/Organisations?$top=1",
 "ppp7a": "https://data.sba.gov/api/3/action/package_show?id=7-a-504-foia",
}
def un(k):
    u = D[k].replace("$", "%24")
    try:
        s, l, m, b = ouvrir(u, 60000)
        cles = lambda x: sorted(x)[:60] if isinstance(x, dict) else type(x).__name__
        out = f"{s} taille {l} modifié {m} debut {b[:4]!r}"
        try:
            j = json.loads(b if len(b) < 60000 else ouvrir(u)[3])
            if k in ("acnc", "ato", "cachar"):
                out += " " + json.dumps([[p["title"], [r["url"] for r in p["resources"] if re.search("(?i)csv|xls|zip", r.get("format") or "")][-3:]] for p in j["result"]["results"]], ensure_ascii=False)[:3500]
            elif k.startswith("ppp"):
                out += " " + json.dumps([[r["name"], r["url"], r.get("size")] for r in j["result"]["resources"]])[:3000]
            elif k == "bodacc_f":
                out += " " + json.dumps(j, ensure_ascii=False)[:1800]
            else:
                x = j; x = x.get("results") or x.get("data") or x.get("value") or x if isinstance(x, dict) else x
                x = x[0] if isinstance(x, list) else x
                out += f" clés {cles(x)} {cles(x.get('data')) if isinstance(x.get('data'), dict) else ''}"
        except ValueError:
            if b[:2] != b"PK" and b[:1] != b"<":
                out += " colonnes " + b.split(b"\n")[0].decode("utf-8", "replace")[:1500]
            elif b[:1] == b"<":
                out += " liens " + str(sorted(set(re.findall(rb'href="([^"]+(?:zip|csv|xlsx))"', ouvrir(u)[3])))[:25])
        return k, out
    except Exception as e:
        return k, f"ERREUR {type(e).__name__} {getattr(e, 'code', '')} {str(e)[:100] if not getattr(e, 'code', 0) else ''}"
with cf.ThreadPoolExecutor(8) as p:
    for k, o in p.map(un, D):
        print("##", k, o, flush=True)
