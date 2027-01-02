"""Caroline du Nord : listes ouvertes de l'État, des comtés et des villes (le registre du Secretary of State est vendu et refuse les lectures automatiques)."""
import json, re, urllib.parse

B = "https://services.nconemap.gov/secure/rest/services/NC1Map_Parcels/FeatureServer/0"
q = lambda u, **k: u + "?" + urllib.parse.urlencode(k)


def sonde(R):
    P = R.Poli()
    def j(u, n=900, montre=True):
        try:
            c, e, b = P.lire(u); t = b.decode("utf-8", "replace")
            if montre:
                print("##", u[:110], c, len(b), re.sub(r"<[^>]+>|\s+", " ", t)[:n])
            try:
                return json.loads(t)
            except ValueError:
                return None
        except Exception as x:
            print("##", u[:110], type(x).__name__, str(x)[:150])
    j("https://services.nconemap.gov/secure/rest/services/NC1Map_Parcels/MapServer/0/iteminfo?f=pjson", 2500)
    for w in ("1=1", "ownname LIKE '%LLC%'", "ownname LIKE '%LLC%' AND mstate='NC'", "ownname LIKE '% INC%' AND mstate='NC'"):
        print(w, j(q(B + "/query", where=w, returnCountOnly="true", f="json"), montre=False))
    d = j(q(B + "/query", where="1=1", outStatistics=json.dumps([{"statisticType": "count", "onStatisticField": "objectid", "outStatisticFieldName": "n"}]), groupByFieldsForStatistics="owntype", f="json"), montre=False)
    print("owntype", [list(x["attributes"].values()) for x in (d or {}).get("features", [])][:40])
    d = j(q(B + "/query", where="ownname LIKE '%LLC%'", outFields="ownname,mailadd,mcity,mstate,mzip,owntype,cntyname,saledate,revisedate", resultRecordCount=6, f="json"), montre=False)
    for x in (d or {}).get("features", []):
        print("  ", x["attributes"])
    vus = set()
    for m in ('"North Carolina" business license', 'Raleigh business', 'Durham business', 'Charlotte business', 'Wake County business', 'Greensboro business', 'Mecklenburg business', '"North Carolina" businesses', 'NC restaurants inspections', 'NC permits applicant', 'Buncombe business', 'Winston-Salem business', 'Cary business', 'Fayetteville NC business'):
        d = j(q("https://www.arcgis.com/sharing/rest/search", q=f'{m} AND (type:"Feature Service" OR type:"CSV" OR type:"Microsoft Excel") AND access:public', num=15, f="json"), montre=False)
        for x in (d or {}).get("results", []):
            if x["id"] not in vus:
                vus.add(x["id"]); print("  ag", m[:20], "|", x["title"][:70], "|", x["owner"][:25], "|", x["type"][:10], "|", x.get("url"))
    for dom in ("data.townofcary.org", "data.charlottenc.gov", "data.buncombecounty.org", "data.greensboro-nc.gov", "data.raleighnc.gov", "data.wake.gov", "linc.osbm.nc.gov", "ncosbm.opendatasoft.com"):
        for p in ("/api/explore/v2.1/catalog/datasets?limit=60&select=dataset_id,metas", "/api/feed/dcat-us/1.1.json"):
            d = j("https://" + dom + p, montre=False); L = (d or {}).get("results") or (d or {}).get("dataset") or []
            T = [x.get("title") or x.get("dataset_id") for x in L]; print("==", dom, p[:14], len(T), [t for t in T if re.search(r"(?i)business|licen|vendor|permit|compan|employer|contract|payment|restaurant", str(t))][:25])
    for u in ("https://www.sosnc.gov/robots.txt",):
        pass
    for u in ("https://www.ebs.nc.gov/VendorDirectory/default.html", "https://abc.nc.gov/search/permit", "https://evp.nc.gov/", "https://it.nc.gov/documents/gicc/gicc-nconemap-disclaimer-20220511pdf/open"):
        j(u, 700)
