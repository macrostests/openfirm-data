"""Teste l'accès aux sources ouvertes : code HTTP, taille, date. Aucun contenu nominatif n'est affiché."""
import concurrent.futures as cf, json, urllib.request, urllib.parse
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-check/1.0)", "Accept": "*/*"}
S = [l.split(None, 1) for l in open("sonde/sources.txt", encoding="utf-8") if l.strip() and l[0] != "#"]

def lire(url, n=3000, data=None, h=None):
    r = urllib.request.urlopen(urllib.request.Request(url, data=data, headers={**UA, **(h or {})}), timeout=25)
    return r, r.read(n)

def un(x):
    nom, url = x[0], x[1].strip()
    try:
        r, b = lire(url)
        t = " ".join(b.decode("utf-8", "replace").split())[:500] if nom.startswith("+") else ""
        return f"{nom} {r.status} {r.headers.get('Content-Type')} taille={r.headers.get('Content-Length')} date={r.headers.get('Last-Modified')} {r.url[:110]} {t}"
    except Exception as e:
        return f"{nom} ECHEC {type(e).__name__} {str(e)[:120]} {url[:110]}"

def wikidata(x):
    nom, motif = x
    q = "SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE { %s }" % motif
    try:
        _, b = lire("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(q), 10**6)
        return f"wikidata {nom} " + json.loads(b)["results"]["bindings"][0]["n"]["value"]
    except Exception as e:
        return f"wikidata {nom} ECHEC {str(e)[:150]}"

def ted(_):
    try:
        corps = json.dumps({"query": "publication-date>=20260101 AND notice-type IN (can-standard)", "fields": ["publication-number"], "limit": 1}).encode()
        _, b = lire("https://api.ted.europa.eu/v3/notices/search", 3000, corps, {"Content-Type": "application/json"})
        return "TED attributions 2026 " + str(b[-250:])
    except Exception as e:
        return f"TED ECHEC {e} {getattr(e, 'read', lambda: b'')()[:300]}"

W = [("LEI", "?s wdt:P1278 ?o"), ("ISIN", "?s wdt:P946 ?o"), ("CIK", "?s wdt:P5531 ?o"), ("LEI+logo", "?s wdt:P1278 ?l; wdt:P154 ?g")]
with cf.ThreadPoolExecutor(20) as p:
    f = [p.submit(un, s) for s in S] + [p.submit(ted, 0)]
    g = p.submit(lambda: [wikidata(w) for w in W])
    for x in f: print(x.result(), flush=True)
    print("\n".join(g.result()))
