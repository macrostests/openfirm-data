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
    P = R.Poli()
    for k in ("WFMBESKI", "WFMBESGTK", "WFMBESPNF", "WFMBESTK", "WFMBESVZ", "WFMBESVERZ"):
        try:
            c, e, b = P.lire("https://www.dnb.nl/nl-NL/registerdownload/csv/" + k); s = b.decode("utf-8-sig", "replace"); print("DNB", k, c, e.get("Content-Type"), len(s), s.count("\n")); print(s[:1800] if "<html" not in s[:500] else "html")
        except Exception as x:
            print(k, type(x).__name__, str(x)[:100])
    _voir(R, P, "https://www.dnb.nl/openbare-registers-caribisch-nederland/openbaar-register-verzekeraars-caribisch-nederland/", r"registerdownload", 9, 10)
    for u in ("https://www.rijksfinancien.nl/open-data/Financi%C3%ABle%20Instrumenten", "https://www.rijksfinancien.nl/open-data/overzicht-datasets", "https://www.rijksfinancien.nl/open-data/api-documentatie"):
        _voir(R, P, u, r"(?i)csv|xls|json|instrument|ontvanger", 40, 1500)
    s = _voir(R, P, "https://www.tenderned.nl/cms/nl/aanbesteden-in-cijfers/datasets-aanbestedingen", r"(?i)xlsx|json|csv", 40, 10).decode("utf-8", "replace")
    import subprocess, sys; subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=True); import pdfplumber
    c, e, b = P.lire("https://www.afm.nl/~/profmedia/files/doelgroepen/caribisch-nederland/register-caribisch-nederland.pdf")
    with pdfplumber.open(io.BytesIO(b)) as p:
        n = 0
        for g in p.pages:
            for T in g.extract_tables():
                for l in T:
                    n += 1; print("L", [re.sub(r"\s+", " ", str(z or ""))[:70] for i, z in enumerate(l) if i != 5])
        print("lignes", n, len(p.pages))
