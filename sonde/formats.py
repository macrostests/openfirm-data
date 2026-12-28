"""Montre les colonnes des fichiers de comptes (noms de colonnes et un exemple chiffré, sans nom)."""
import csv, io, json, sys, urllib.request, zipfile
U = {"User-Agent": "Mozilla/5.0 (compatible; open-data-check/1.0)", "Accept-Encoding": "identity"}
def o(u): return urllib.request.urlopen(urllib.request.Request(u, headers=U), timeout=90)
csv.field_size_limit(10**8)
if sys.argv[1] == "lv":
    d = json.loads(o("https://data.gov.lv/dati/api/3/action/package_search?q=gada+parskat&rows=20").read())["result"]["results"]
    for p in d:
        for x in p["resources"]:
            if x["url"].endswith(".csv") and any(k in x["url"] for k in ("financial", "balance", "income", "cash")):
                f = io.TextIOWrapper(o(x["url"]), encoding="utf-8-sig", errors="replace")
                print("RES", x["url"], x.get("last_modified"), p.get("license_title")); print([next(f).strip()[:900] for _ in range(3)], flush=True)
elif sys.argv[1] == "ee":
    b = "https://avaandmed.ariregister.rik.ee/sites/default/files/"
    for n in ("1.aruannete_yldandmed_kuni_30112026_0.zip", "4.2024_aruannete_elemendid_kuni_30112026_0.zip"):
        z = zipfile.ZipFile(io.BytesIO(o(b + n).read()))
        for m in z.namelist():
            f = io.TextIOWrapper(z.open(m), encoding="utf-8-sig", errors="replace"); r = csv.reader(f, delimiter=";"); e = next(r)
            print("RES", n, m, z.getinfo(m).file_size, e); L = [next(r) for _ in range(40)]; print(L[:4])
            if "elemen" in m:
                c = {}
                for i, l in enumerate(r):
                    if len(l) > 2: k = " | ".join(l[1:-1])[:120]; c[k] = c.get(k, 0) + 1
                print(sorted(c.items(), key=lambda t: -t[1])[:60])
    t = o("https://avaandmed.ariregister.rik.ee/en/downloading-open-data").read().decode("utf-8", "replace")
    import re; t = re.sub(r"<[^>]+>", " ", t); i = t.lower().find("licen"); print("LICENCE", " ".join(t[max(0, i-400):i+500].split()))
else:
    b = "https://data.economie.gouv.fr/api/explore/v2.1/catalog/datasets/ratios_inpi_bce/"
    d = json.loads(o(b).read()); print({x["name"]: x.get("description") for x in d["fields"]})
    print(o(b + "records?limit=3").read().decode()[:2500])
    print(o(b + "records?select=count(*)%20as%20n&group_by=confidentiality,type_bilan&limit=30").read().decode())
    r = o(b + "exports/parquet"); print("parquet", r.status, r.headers.get("Content-Length"))
