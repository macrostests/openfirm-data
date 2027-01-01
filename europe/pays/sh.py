import re, html as H, io, urllib.parse


def _txt(x):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x)))).strip()


def _base(R, cc):
    try:
        R.r2().download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet")
        print("BASE", cc, len(a), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict(), a["id"].head(3).tolist())
    except Exception as e:
        print("BASE", cc, type(e).__name__, str(e)[:100])


def _voir(R, P, u, motif=r".", n=40, t=500):
    try:
        c, e, b = P.lire(u, timeout=60)
    except Exception as x:
        print("##", u, type(x).__name__, str(x)[:150]); return b""
    s = b.decode("utf-8", "replace"); print("##", u, c, e.get("Content-Type"), len(b), "|", _txt(s)[:t] if b[:4] != b"%PDF" else "pdf")
    L = []
    for l, z in re.findall(r"(?s)<a[^>]*href=[\"']([^\"']+)[^>]*>(.*?)</a>", s):
        if re.search(motif, l + " " + _txt(z)) and (l, _txt(z)[:60]) not in L:
            L.append((l[:160], _txt(z)[:60]))
    print("   liens", len(L), L[:n]); return b


def _pdf(b, n=3000):
    import subprocess; open("/tmp/x.pdf", "wb").write(b)
    subprocess.run("which pdftotext || (sudo apt-get update -qq; sudo apt-get install -y -qq poppler-utils)", shell=True, capture_output=True)
    t = subprocess.run(["pdftotext", "-layout", "/tmp/x.pdf", "-"], capture_output=True).stdout.decode(); print("   texte", len(t)); [print("   >", l[:400]) for l in t[:n].split("\n") if l.strip()]; return t


def _qlever(R, P, q):
    import json
    Q = f"""PREFIX wdt: <http://www.wikidata.org/prop/direct/> PREFIX wd: <http://www.wikidata.org/entity/> PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT DISTINCT ?i ?n ?cl WHERE {{ ?i wdt:P17 wd:{q} . ?i wdt:P31 ?c . ?c wdt:P279* ?top . VALUES ?top {{ wd:Q4830453 wd:Q43229 }} ?i rdfs:label ?n . FILTER(LANG(?n)="en") ?c rdfs:label ?cl . FILTER(LANG(?cl)="en") }}"""
    try:
        c, e, b = P.lire("https://qlever.dev/api/wikidata?query=" + urllib.parse.quote(Q), entetes={"Accept": "application/sparql-results+json"}, timeout=200); j = json.loads(b)["results"]["bindings"]
        D = {}; [D.setdefault(z["i"]["value"], []).append(z["cl"]["value"]) for z in j]; import collections
        print("WIKIDATA", q, c, len(D), collections.Counter(k for v in D.values() for k in set(v)).most_common(60))
    except Exception as x:
        print("WIKIDATA", type(x).__name__, str(x)[:200])


def sonde(R):
    P = R.Poli(); G = "https://www.sainthelena.gov.sh"; import json
    s = _voir(R, P, G + "/public-services/registry/", r"xxx").decode(); t = _txt(s); [print("REG", t[max(0, m.start() - 300):m.start() + 900]) for m in list(re.finditer(r"(?i)companies ordinance|online|search the", t))[:3]]
    b = _voir(R, P, G + "/app/uploads/2026/10/SHG-Contract-Register-30-September-2026.pdf")
    if b[:4] == b"%PDF":
        t = _pdf(b, 100); [print("  >", re.sub(r" {3,}", " | ", l)[:260]) for l in t.split("\n") if l.strip()]
    V = {}
    for q in ("liquor", "supplier", "licensed", "premises", "GST", "tax", "contractors", "companies", "business", "merchants", "struck", "approved", "directory", "holders"):
        for g in ("media", "search"):
            try:
                c, e, b = P.lire(G + f"/wp-json/wp/v2/{g}?per_page=100&search={q}", timeout=60); j = json.loads(b); V.update({(z.get("source_url") or z.get("url")): q for z in j}); print("WP", q, g, e.get("X-WP-Total"))
            except Exception as x:
                print("WP", q, type(x).__name__, str(x)[:100])
    for m in range(0, 1000, 8):
        L = [u.replace(G, "") for u in V if re.search(r"(?i)liquor|supplier|list|director|licen|compan|business|merchant|contractor|struck|premis|regist", u)][m:m + 8]
        if L: print("U", L)
    _qlever(R, P, "Q192184")
    for u in ("https://travelsthelena.com/", "https://www.ascension.gov.ac/business", "https://www.ascension.gov.ac/government/registry"):
        _voir(R, P, u, r"(?i)business|director|regist|licen|accommod|compan|pdf", 50, 300)
