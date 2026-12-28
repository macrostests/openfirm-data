"""Colonnes des fichiers ouverts qui nomment des dirigeants. Noms de colonnes et totaux seulement, jamais une valeur."""
import re, urllib.request
UA = {"User-Agent": "OpenFirm/1.0 (+https://openfirm.ch; contact@openfirm.ch)"}


def ouvrir(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60)


for cc, u in (("us-ak", "https://www.commerce.alaska.gov/cbp/DBDownloads/OfficialsDownload.CSV"),
              ("us-ak page", "https://www.commerce.alaska.gov/cbp/main/DbSearch/Downloads"),
              ("ec", "https://mercadodevalores.supercias.gob.ec/reportes/directorioCompanias.jsf"),
              ("ec-2", "https://appscvsmovil.supercias.gob.ec/ranking/reporte.html"),
              ("us-ak alt", "https://www.commerce.alaska.gov/web/cbpl/Corporations/CorporationsDownloads")):
    try:
        r = ouvrir(u); t = r.headers.get("Content-Type") or ""; b = r.read(400000)
        print(cc, "|", r.status, t, r.headers.get("Content-Length"), flush=True)
        if "html" in t:
            print("   liens :", sorted({x[-140:] for x in re.findall(r'href="([^"]+)"', b.decode("utf-8", "replace")) if re.search(r"download|csv|xls|zip", x, re.I)})[:20], flush=True)
        else:
            print("   ", b.split(b"\n", 1)[0].decode("utf-8-sig", "replace")[:500], flush=True)
    except Exception as e:
        print(cc, type(e).__name__, str(e)[:100], flush=True)
