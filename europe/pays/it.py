"""Italie : grandes listes officielles ouvertes (marchés publics, aides, fonds européens, albi). Une société = un codice fiscale de 11 chiffres."""
import json, re, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

REFUS = {}


def ouvrir(R, u, t=60, h=None):
    return urllib.request.urlopen(urllib.request.Request(u, headers={**R.UA, **(h or {})}), timeout=t)


def voir(R, u, mot=None):
    """Une demande : robots.txt, code, type, taille ; liens d'une page, jeux d'un portail, colonnes d'un CSV. Jamais une ligne de données."""
    b = urllib.parse.urlsplit(u).netloc
    if b in REFUS:
        return f"{u[:150]} : site écarté ({REFUS[b]})"
    if not R.permis(u):
        return f"{u[:150]} : robots.txt interdit ou illisible"
    time.sleep(1.1)
    try:
        with ouvrir(R, u) as r:
            x = r.read(6000000 if "json" in (r.headers.get("Content-Type") or "") or "html" in (r.headers.get("Content-Type") or "") else 65536); ct = r.headers.get("Content-Type") or ""; cl = r.headers.get("Content-Length"); lm = r.headers.get("Last-Modified"); fin = r.geturl()
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            REFUS[b] = f"HTTP {e.code}"
        return f"{u[:150]} : HTTP {e.code}"
    except Exception as e:
        if "timed out" in str(e) or "imeout" in type(e).__name__:
            REFUS[b] = "délai dépassé"
        return f"{u[:150]} : {type(e).__name__} {str(e)[:120]}"
    t = f"{u[:150]} : 200 {ct} {cl} {lm}"
    if x[:1] in b"{[" and x[:1]:
        try:
            j = json.loads(x)
        except Exception as e:
            return t + " json coupé"
        q = j.get("result") if isinstance(j, dict) else j
        if isinstance(q, dict) and "results" in q:
            return t + f" {q['count']} jeux : " + " || ".join(f"{p.get('title')} [{p.get('license_title')}] " + " ".join(f"{z.get('format')} {z.get('url')}" for z in p.get("resources", [])[:4]) for p in q["results"][:25])
        if isinstance(q, list) and q and isinstance(q[0], str):
            return t + f" {len(q)} : " + " ".join(q[:300])
        return t + " " + str([(k, len(v) if hasattr(v, "__len__") else v if isinstance(v, (int, bool)) else "") for k, v in j.items()] if isinstance(j, dict) else len(j))[:600]
    if "html" in ct:
        s = x.decode("utf-8", "replace"); m = "captcha" in s.lower(); txt = re.sub(r"\s+", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>|<[^>]+>", " ", s))
        L = list(dict.fromkeys(urllib.parse.urljoin(fin, l) for l in re.findall(r'(?:href|src|action|data-url)=["\']([^"\']+)', s)))
        f = [l for l in L if re.search(mot or r"(?i)[.](csv|zip|xlsx?|xml|json|parquet|7z)\b|download|open-?data|dataset|banca-dati|export", l)]
        return t + f" ; {fin[:100]} ; captcha={m} ; {len(s)} o ; liens {[l[:170] for l in f[:60]]} ; texte {txt[:350]!r}"
    if x[:2] == b"PK":
        return t + " zip " + repr(x[30:90])
    l = x.split(b"\n")[0].decode("utf-8", "replace")
    return t + f" ; 1re ligne : {l[:700]!r}" if re.search(r"[;,|\t]", l) and not re.search(r"\d{5}", l) else t + f" ; {len(l)} signes en 1re ligne"


def tout(R, S):
    P = {}
    for u in S:
        P.setdefault(urllib.parse.urlsplit(u).netloc, []).append(u)
    with ThreadPoolExecutor(24) as ex:
        for o in ex.map(lambda us: [voir(R, u) for u in us], P.values()):
            for l in o:
                print("[it] " + l[:5000], flush=True)


ck = lambda b, q, n=25: f"{b}/api/3/action/package_search?rows={n}&q={urllib.parse.quote(q)}"


def sonde(R):
    D = "https://www.dati.gov.it/opendata"
    tout(R, ["https://dati.anticorruzione.it/opendata/api/3/action/package_list", "https://dati.anticorruzione.it/opendata/download/dataset/aggiudicatari/filesystem/aggiudicatari_csv.zip",
             "https://www.incentivitalia.gov.it/open-data/aiuti", "https://www.rna.gov.it/open-data/aiuti", "https://rna.gov.it/",
             *[ck(D, q) for q in ("aiuti di stato registro nazionale", "elenco imprese partita iva", "imprese ragione sociale codice fiscale", "albo imprese artigiane", "elenco esercizi commerciali", "beneficiari aiuti", "registro imprese elenco", "cooperative elenco")],
             "https://data.europa.eu/api/hub/search/search?q=registro%20nazionale%20aiuti&filter=dataset&limit=10",
             "https://opencoesione.gov.it/it/opendata/", "https://opencoesione.gov.it/en/opendata/",
             "https://portaledati.mimit.gov.it/", "https://portaledati.mimit.gov.it/banca-dati/albo_coop", "https://dati.mimit.gov.it/",
             "https://indicepa.gov.it/ipa-dati/api/3/action/package_list",
             "https://www.italiadomani.gov.it/content/sogei-ng/it/it/catalogo-open-data/gare-dei-progetti-del-pnrr.html", "https://www.italiadomani.gov.it/content/sogei-ng/it/it/catalogo-open-data.html",
             "https://servizi.lavoro.gov.it/runts/it-it/Lista-enti",
             ck("https://www.dati.lombardia.it", "imprese"), "https://api.eu.socrata.com/api/catalog/v1?domains=www.dati.lombardia.it&q=imprese&limit=60",
             ck("https://dati.consip.it", "*:*"), ck("https://dati.toscana.it", "imprese elenco"), ck("https://dati.emilia-romagna.it", "imprese"), ck("https://dati.puglia.it/ckan", "imprese"), ck("https://dati.regione.sicilia.it", "imprese"), ck("https://dati.regione.campania.it", "imprese"), ck("https://dati.lazio.it", "imprese"), ck("https://dati.veneto.it", "imprese"), ck("https://dati.trentino.it", "imprese"), ck("https://www.dati.friuliveneziagiulia.it", "imprese"),
             "https://www.dati.salute.gov.it/", "https://dati.mit.gov.it/catalog/api/3/action/package_list", "https://ruipubblico.ivass.it/rui-pubblica/ng/#/home", "https://bdap-opendata.rgs.mef.gov.it/", "https://www.opencup.gov.it/", "https://dati.inail.it/",
             "https://www.agenziaentrate.gov.it/portale/web/guest/elenco-complessivo-dei-beneficiari",
             "https://huggingface.co/api/datasets?search=italian+compan&limit=50", "https://huggingface.co/api/datasets?search=imprese&limit=50", "https://huggingface.co/api/datasets?search=registro+imprese&limit=50"])
    for q in ("registro nazionale aiuti", "rna aiuti di stato", "imprese italiane csv", "partite iva dataset", "ondata anac", "anac opendata", "opencoesione"):
        try:
            time.sleep(7); j = json.loads(ouvrir(R, "https://api.github.com/search/repositories?per_page=15&q=" + urllib.parse.quote(q)).read()); print(f"[it] github {q} : {j['total_count']} " + " | ".join(f"{i['full_name']} {i['size']}ko {str(i['description'])[:90]} {(i['license'] or {}).get('spdx_id')}" for i in j["items"]), flush=True)
        except Exception as e:
            print(f"[it] github {q} {type(e).__name__} {str(e)[:100]}", flush=True)
    for q in ("huggingface",):
        for m in ("italian companies", "italy company", "imprese", "aziende", "partita iva", "aiuti di stato", "anac appalti", "italy business"):
            try:
                time.sleep(1); j = json.loads(ouvrir(R, "https://huggingface.co/api/datasets?limit=40&search=" + urllib.parse.quote(m)).read()); print(f"[it] hf {m} : {[i['id'] for i in j]}", flush=True)
                j = json.loads(ouvrir(R, "https://zenodo.org/api/records?size=15&type=dataset&q=" + urllib.parse.quote(m)).read()); print(f"[it] zenodo {m} : {[(i['id'], i['metadata']['title'][:80]) for i in j['hits']['hits']]}", flush=True)
            except Exception as e:
                print(f"[it] {m} {type(e).__name__} {str(e)[:100]}", flush=True)


def recolte(R):
    raise RuntimeError("it : pas encore")
