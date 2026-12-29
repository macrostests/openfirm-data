"""Télécharge des tableaux publics de l'OFS (emplois, forme juridique, valeur ajoutée) et de l'AFC (TVA). Aucune donnée de personne."""
import concurrent.futures as cf, os, re, requests
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 OpenFirm/1.0 (donnees publiques)"
os.makedirs("out", exist_ok=True)
IDS = "36734574 36734580 36734585 36734600 36676041 36676054 36676053 36676051 36676057".split()
def a(i):
    try:
        r = S.get("https://dam-api.bfs.admin.ch/hub/api/dam/assets/%s/master" % i, timeout=60)
        ct = r.headers.get("content-type", ""); cd = r.headers.get("content-disposition", "")
        ext = "pdf" if "pdf" in ct else "xlsx" if r.content[:2] == b"PK" else "xls" if r.content[:4] == b"\xd0\xcf\x11\xe0" else "bin"
        open("out/%s.%s" % (i, ext), "wb").write(r.content)
        return i, r.status_code, ct, cd, len(r.content)
    except Exception as e: return i, repr(e)[:100]
with cf.ThreadPoolExecutor(5) as ex:
    for r in ex.map(a, IDS): print(r)
    for r in ex.map(px, [t for t in T]):
        if r: print(r)
with cf.ThreadPoolExecutor(5) as ex:
    for r in ex.map(a, IDS): print(r)
