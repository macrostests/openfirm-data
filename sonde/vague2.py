"""Sonde : comptes ouverts d'Équateur (Superintendencia de Compañías). Colonnes seulement."""
import re, ssl, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
c = ssl.create_default_context(); c.set_ciphers("ALL:@SECLEVEL=0"); c.minimum_version = ssl.TLSVersion.TLSv1; c.options |= 0x4
def p(u, n=4000):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40, context=c); return r.status, r.headers.get("Content-Length"), r.headers.get("Last-Modified"), r.read(n).decode("utf8", "replace")
    except Exception as e: return "erreur " + type(e).__name__ + " " + str(e)[:110]
for u in ("https://appscvsmovil.supercias.gob.ec/ranking/recursos/bi_ranking.csv", "https://appscvs1.supercias.gob.ec/ranking/recursos/bi_ranking.csv", "https://appscvs.supercias.gob.ec/ranking/recursos/bi_ranking.csv", "https://mercadodevalores.supercias.gob.ec/ranking/recursos/bi_ranking.csv",
          "https://appscvsmovil.supercias.gob.ec/ranking/reporte.html", "https://appscvs1.supercias.gob.ec/ranking/recursos/bi_compania.csv", "https://appscvsmovil.supercias.gob.ec/robots.txt"):
    x = p(u); print("##", u, str(x)[:900].replace("\n", " "), flush=True)
x = p("https://appscvsmovil.supercias.gob.ec/ranking/reporte.html", 10**6)
if isinstance(x, tuple): print("## fichiers", sorted(set(re.findall(r"[\w/.:-]+\.(?:csv|zip|json|js)", x[3])))[:60])
x = p("https://www.datosabiertos.gob.ec/dataset/?q=ranking+companias", 10**6); print("## datos", re.findall(r'href="(/dataset/[^"?]+)"', x[3])[:15] if isinstance(x, tuple) else x)
