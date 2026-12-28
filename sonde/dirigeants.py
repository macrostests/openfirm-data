"""Colonnes des fichiers ouverts qui nomment des dirigeants (Argentine, Taïwan). Noms de colonnes et totaux seulement, jamais une valeur."""
import csv, io, json, urllib.request, zipfile
UA = {"User-Agent": "OpenFirm/1.0 (+https://openfirm.ch; contact@openfirm.ch)"}


def ouvrir(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=200)


try:
    r = ouvrir("https://data.gcis.nat.gov.tw/od/file?oid=7E5201D9-CAD2-494E-8920-5319D66F66A1")
    print("tw |", r.headers.get("Content-Type"), r.headers.get("Content-Length"), r.headers.get("Content-Disposition"), flush=True)
    print("   ", r.readline().decode("utf-8-sig", "replace").strip()[:300], "| lignes :", sum(1 for _ in r), flush=True)
except Exception as e:
    print("tw", type(e).__name__, str(e)[:120], flush=True)
try:
    p = json.loads(ouvrir("https://datos.jus.gob.ar/api/3/action/package_show?id=entidades-constituidas-en-la-inspeccion-general-de-justicia-igj").read())["result"]
    z = next(x for x in p["resources"] if x["format"].upper() == "ZIP")
    print("ar |", z["name"], z["url"], flush=True)
    b = ouvrir(z["url"]).read()
    with zipfile.ZipFile(io.BytesIO(b)) as f:
        for i in f.infolist():
            print("   ", i.filename, i.file_size // 1_000_000, "Mo", flush=True)
            if i.filename.lower().endswith(".csv"):
                with f.open(i) as h:
                    print("      ", h.readline().decode("utf-8", "replace").strip()[:600])
except Exception as e:
    print("ar", type(e).__name__, str(e)[:120], flush=True)
