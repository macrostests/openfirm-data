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
    P = R.Poli(); G = "https://www.sainthelena.gov.sh"
    for u in ("/st-helena-launches-publicly-accessible-register-of-beneficial-ownership-parbo/", "/st-helena/government/portfolios/economic-development-portfolio/financial-services-and-company-registry-development/", "/expressions-of-interest-register-of-contractors/", "/public-services/liquor-licence/", "/liquor-licence-inspections/", "/liquor-licence-inspections-2/"):
        s = _voir(R, P, G + u, r"(?i)parbo|compan|registry|cr\.gov|contractor", 30, 10).decode("utf-8", "replace"); m = re.search(r"(?s)<main.*?</main>|<article.*?</article>", s); t = _txt(m.group(0) if m else s); print("T", len(t), t[-3500:] if not m else t[:3500])
    s = P.lire(G + "/public-services/registry/")[2].decode("utf-8", "replace"); print("EN LIGNE", re.findall(r"(?s).{200}accessed online.{100}|href=[^>]*>[^<]*online[^<]*<", s)[:4], sorted({h for h in re.findall(r'href="(https?://[^"]+)"', s) if "sainthelena.gov.sh" not in h})[:30])
