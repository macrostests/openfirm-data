"""Colonnes des fichiers ouverts qui nomment des dirigeants (Argentine, Taïwan). Noms de colonnes et totaux seulement, jamais une valeur."""
import csv, io, json, urllib.request, zipfile
UA = {"User-Agent": "OpenFirm/1.0 (+https://openfirm.ch; contact@openfirm.ch)"}


def ouvrir(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=200)


p = json.loads(ouvrir("https://datos.jus.gob.ar/api/3/action/package_show?id=entidades-constituidas-en-la-inspeccion-general-de-justicia-igj").read())["result"]
for z in p["resources"]:
    print("ar |", z["name"], z["format"], z.get("size"), z.get("last_modified"), flush=True)
    if "Muestreo" in z["name"]:
        try:
            print("    ", ouvrir(z["url"]).readline().decode("utf-8", "replace").strip()[:600], flush=True)
        except Exception as e:
            print("    ", type(e).__name__, flush=True)
    elif z["format"].upper() == "ZIP" and "2026 semestre 2" in z["name"]:
        r = ouvrir(z["url"]); print("     Mo :", int(r.headers.get("Content-Length") or 0) // 1_000_000, flush=True)
