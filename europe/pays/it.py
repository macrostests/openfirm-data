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
    import collections, csv, io
    def tete(u, n=3000000):
        """Colonnes d'un CSV et taux de remplissage sur le début du fichier ; jamais une valeur."""
        if not R.permis(u):
            print(f"[it] {u[:120]} : robots.txt", flush=True); return
        time.sleep(1.5)
        try:
            with ouvrir(R, u, 120, {"Range": f"bytes=0-{n}"}) as r:
                x = r.read(n).decode("utf-8", "replace"); st = r.status; cl = r.headers.get("Content-Range") or r.headers.get("Content-Length")
            l = x.split("\n")[0]; sep = max(";,|\t", key=l.count); L = list(csv.reader(io.StringIO(x[:x.rfind("\n")]), delimiter=sep)); T = L[0]; L = [q for q in L[1:] if len(q) == len(T)]
            print(f"[it] {u[-70:]} {st} {cl} sep={sep!r} {len(L)} lignes ; " + " | ".join(f"{t[:40]} {100 * sum(bool(q[i].strip()) for q in L) // max(1, len(L))}%/{len({q[i] for q in L})}" for i, t in enumerate(T))[:3500], flush=True)
            for i, t in enumerate(T):
                v = collections.Counter(q[i] for q in L)
                if len(v) < 25 and re.search(r"(?i)tipo|ruolo|flag|forma|natura", t):
                    print(f"[it]    {t} {v.most_common(24)}"[:800], flush=True)
                if re.search(r"(?i)fisc|iva|piva", t):
                    print(f"[it]    {t} longueurs {collections.Counter((len(q[i]), q[i].isdigit()) for q in L).most_common(6)}", flush=True)
        except Exception as e:
            print(f"[it] {u[-90:]} {type(e).__name__} {str(e)[:150]}", flush=True)
    print("[it] robots zenodo " + re.sub(r"\\s*\\n\\s*", " | ", ouvrir(R, "https://zenodo.org/robots.txt").read(4000).decode())[:850], flush=True)
    Z = "https://zenodo.org/records/{}/files/{}?download=1"
    for i, f in ((11452793, "aggiudicatari_csv.csv"), (11452793, "attestazioni-soa_csv.csv"), (11452793, "subappalti_csv.csv"), (12179651, "ECONOMIC_OPERATOR.csv")):
        tete(Z.format(i, f))
    j = json.loads(ouvrir(R, "https://indicepa.gov.it/ipa-dati/api/3/action/package_show?id=enti").read())["result"]; print(f"[it] ipa {j.get('license_title')} {[(x['format'], x['url'], x.get('last_modified')) for x in j['resources']]}", flush=True)
    for x in j["resources"]:
        if x["format"] in ("CSV", "TXT", "TSV"):
            tete(x["url"])
    for u, m in (("https://www.agenziaentrate.gov.it/portale/web/guest/elenco-permanente-degli-iscritti", "documents/"), ("https://www.agenziaentrate.gov.it/portale/web/guest/elenco-complessivo-dei-beneficiari", "documents/|beneficiari|elenc"), ("https://www.dati.lombardia.it/", "."), ("https://opendata.inps.it/", "."), ("https://www.dati.gov.it/opendata/api/3/action/package_search?rows=60&q=%2A:%2A&fq=organization:anac", "."),
                 ("https://www.dati.gov.it/opendata/api/3/action/package_search?rows=60&q=title:(imprese%20AND%20elenco)", "."), ("https://www.dati.gov.it/opendata/api/3/action/package_search?rows=60&q=title:(albo%20AND%20imprese)", "."), ("https://www.dati.gov.it/opendata/api/3/action/package_search?rows=60&q=title:(attivita%20AND%20commerciali)", "."), ("https://www.dati.gov.it/opendata/api/3/action/package_search?rows=60&q=title:aggiudicatari", ".")):
        l = voir(R, u, m)
        for k in range(0, min(len(l), 7000), 850):
            print("[it] " + l[k:k + 850], flush=True)
    for p in (117, 28):
        u = f"https://data.open-contracting.org/en/publication/{p}/download?name=full.jsonl.gz"; print(f"[it] ocds {p} permis {R.permis(u)}", flush=True)
        import zlib
        with ouvrir(R, u, 120) as r:
            x = zlib.decompressobj(31).decompress(r.read(3000000)).decode("utf-8", "replace").split("\n")[:-1]; print(f"[it] taille {r.headers.get('Content-Length')} ; {len(x)} avis", flush=True)
        P = [q for l in x for q in (json.loads(l).get("parties") or [])]; K = collections.Counter()
        for q in P:
            i = q.get("identifier") or {}; v = str(i.get("id") or ""); K[(",".join(sorted(q.get("roles") or [])), i.get("scheme"), len(v), v.isdigit(), ",".join(sorted(q.keys())), ",".join(sorted((q.get("address") or {}).keys())))] += 1
        print(f"[it] {K.most_common(12)}"[:2500], flush=True)


def recolte(R):
    raise RuntimeError("it : pas encore")
