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
    def js(u):
        time.sleep(1.2); return json.loads(ouvrir(R, u).read())
    for i in (11452793, 12179651, 24917628, 24902006):
        try:
            j = js(f"https://zenodo.org/api/records/{i}"); m = j["metadata"]; print(f"[it] zenodo {i} {m['title']} ; {m.get('license')} ; {m.get('publication_date')} ; {[(f['key'], f['size']) for f in j['files']][:60]} ; {re.sub('<[^>]+>', ' ', m.get('description') or '')[:2500]}", flush=True)
        except Exception as e:
            print(f"[it] zenodo {i} {type(e).__name__} {str(e)[:100]}", flush=True)
    for r in ("dataciviclab/rna-aiuti-stato", "ondata/registro_nazionale_aiuti_stato", "SalvatoreFinizio/aiuti-stato-rna", "nicolasambin/aiuti-di-stato-cinema", "Arnold222a/atlante-imprese-italia", "ondata/liberiamoli-tutti", "PeriodThinkTank/analisi-dati-pnrr"):
        try:
            j = js(f"https://api.github.com/repos/{r}"); b = j["default_branch"]; t = js(f"https://api.github.com/repos/{r}/git/trees/{b}?recursive=1")["tree"]; f = sorted([(x.get("size", 0), x["path"]) for x in t if x["type"] == "blob"], reverse=True)[:25]
            print(f"[it] gh {r} {(j['license'] or {}).get('spdx_id')} {j['pushed_at']} ; {f}", flush=True)
            for n in ("README.md", "readme.md"):
                try:
                    x = ouvrir(R, f"https://raw.githubusercontent.com/{r}/{b}/{n}").read().decode("utf-8", "replace"); x = re.sub(r"\s+", " ", x)
                    for k in range(0, min(len(x), 6000), 850):
                        print("[it]   " + x[k:k + 850], flush=True)
                    print(f"[it]   adresses {sorted(set(re.findall(r'https?://[^ )>`]+', x)))[:60]}"[:890], flush=True); break
                except urllib.error.HTTPError:
                    pass
            for l in js(f"https://api.github.com/repos/{r}/releases?per_page=5"):
                print(f"[it]   release {l['tag_name']} {[(a['name'], a['size']) for a in l['assets']][:20]}", flush=True)
        except Exception as e:
            print(f"[it] gh {r} {type(e).__name__} {str(e)[:100]}", flush=True)
    for q in ("*",):
        for off in (0, 100, 200, 300):
            j = js(f"https://api.eu.socrata.com/api/catalog/v1?domains=www.dati.lombardia.it&limit=100&offset={off}&only=dataset&q=elenco")
            L = [x["resource"] for x in j["results"]]; L = [(x["id"], x["name"][:70], len(x["columns_field_name"])) for x in L if re.search(r"(?i)codice_?fisc|partita_?iva|p_iva|cf_|_cf|ragione_soc|denominazione", " ".join(x["columns_field_name"]))]
            for k in range(0, len(L), 9):
                print(f"[it] lombardia {j['resultSetSize']} {L[k:k + 9]}", flush=True)


def recolte(R):
    raise RuntimeError("it : pas encore")
