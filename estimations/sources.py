"""Télécharge des tableaux publics de l'OFS (emplois, forme juridique, valeur ajoutée) et de l'AFC (TVA). Aucune donnée de personne."""
import concurrent.futures as cf, os, re, requests
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 OpenFirm/1.0 (donnees publiques)"
os.makedirs("out", exist_ok=True)
IDS = """36734306 36056471 33046077 32380101 32380102 36251724 32158573 28545057 28545058 27405309 27405317 27405348 36073118
23145768 26665326 18424520 32846471 36248771 32170075 23766986 23424818 13787375 13787371 80860 5827602""".split()
def a(i):
    try:
        r = S.get("https://dam-api.bfs.admin.ch/hub/api/dam/assets/%s/master" % i, timeout=60)
        ct = r.headers.get("content-type", ""); cd = r.headers.get("content-disposition", "")
        ext = "pdf" if "pdf" in ct else "xlsx" if r.content[:2] == b"PK" else "xls" if r.content[:4] == b"\xd0\xcf\x11\xe0" else "bin"
        open("out/%s.%s" % (i, ext), "wb").write(r.content)
        return i, r.status_code, ct, cd, len(r.content)
    except Exception as e: return i, repr(e)[:100]
def px(t):
    try:
        r = S.get("https://www.pxweb.bfs.admin.ch/api/v1/fr/%s/%s.px" % (t, t), timeout=40)
        if r.status_code == 200:
            m = r.json(); return t, m.get("title", "")[:150], " ; ".join("%s(%d)" % (v["text"], len(v["values"])) for v in m["variables"])
    except Exception as e: return None
import subprocess
T = ["px-x-06%s000_%d" % (x, i) for x in ("02010", "02030", "02050", "03010", "03020", "03040", "01010", "01030", "04010") for i in range(100, 114)]
with cf.ThreadPoolExecutor(5) as ex:
    for r in ex.map(a, IDS): print(r)
    for r in ex.map(px, [t for t in T]):
        if r: print(r)
def cat(n):
    out = []
    for u in ("https://dam-api.bfs.admin.ch/hub/api/dam/assets?orderNr=%s&limit=10" % n, "https://dam-api.bfs.admin.ch/hub/api/dam/assets?searchTerm=%s&limit=10" % n):
        try:
            r = S.get(u, timeout=40); d = r.json()
            for x in d.get("data", []):
                out.append((x.get("ids", {}).get("damId"), x.get("shop", {}).get("orderNr"), str(x.get("description", {}).get("titles", {}).get("main"))[:90], str(x.get("bfs", {}).get("embargo"))[:10]))
            if not out: out.append((r.status_code, str(d)[:150]))
        except Exception as e: out.append(repr(e)[:120])
    return n, out
for n in ("je-f-06.04.01", "je-f-06.04.04", "su-f-06.04.01.03", "je-f-06.02.01.03", "je-f-06.02.01.02", "je-f-06.02.01.04", "je-f-06.04.02", "je-f-06.04.03", "je-f-06.02.01.01"):
    n, o = cat(n); print("CAT", n)
    for x in o: print("   CAT", x)
for u in ["https://www.estv.admin.ch/dam/fr/sd-web/jMLn6NQyU6-8/statistik-mwst-2023-fr.pdf"]:
    r = S.get(u, timeout=60); print(u, r.status_code, len(r.content)); open("out/tva2023.pdf", "wb").write(r.content)

import glob
for f in glob.glob("out/*.pdf"):
    subprocess.run(["pdftotext", "-layout", f, f[:-4] + ".txt"]); os.remove(f)
