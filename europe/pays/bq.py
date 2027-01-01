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
    import json, collections, os
    P = R.Poli(); pd = R.pd
    u = "https://www.rijksfinancien.nl/sites/default/files/bestanden/open_data/Financiele_instrumenten_2017-2024.csv"
    c, e, b = P.lire(u, maxi=3000); print(c, e.get("Content-Length"), b[:1500]); R.telecharger(u, "/tmp/fi.csv")
    sep = ";" if b[:600].count(b";") > b[:600].count(b",") else ","
    d = pd.read_csv("/tmp/fi.csv", sep=sep, dtype=str, encoding="utf-8-sig", encoding_errors="replace", on_bad_lines="skip"); print(len(d), list(d.columns))
    k = next(x for x in d.columns if "ontvanger" in x.lower()); print("col", k)
    for cc, m in (("bq", r"(?i)bonair|\bsaba\b|statia|eustatius|kralendijk|\bbes\b|caribisch"), ("sx", r"(?i)(?:sint|st\.?) ?-?maarten|philipsburg|\bsxm\b"), ("sh", r"(?i)st\.? helena|ascension island|tristan da")):
        for x in d.columns:
            n = d[x].fillna("").str.contains(m, regex=True).sum()
            if n: print(cc, x, int(n), d.loc[d[x].fillna("").str.contains(m, regex=True), k].nunique())
        v = d.loc[d[k].fillna("").str.contains(m, regex=True), k].value_counts(); print(cc, len(v), list(v.index[:130]))
    s = _voir(R, P, "https://www.tenderned.nl/cms/nl/aanbesteden-in-cijfers/datasets-aanbestedingen", r"\.json", 40, 10).decode("utf-8", "replace"); t = _txt(s); print([t[max(0, q.start() - 200):q.start() + 300] for q in re.finditer(r"(?i)licentie|CC0|CC-0|voorwaarden", t)][:3])
    J = [H.unescape(x) for x in dict.fromkeys(re.findall(r'href="([^"]+\.json)"', s))]; print("json", len(J), J[-3:])
    V = collections.Counter(); F = {}
    for j in J:
        try:
            j = urllib.parse.urljoin("https://www.tenderned.nl", j); R.telecharger(j, "/tmp/t.json"); o = json.load(open("/tmp/t.json", encoding="utf-8")); rel = o.get("releases") or o.get("records") or [] if isinstance(o, dict) else o
            for r in rel:
                r = r.get("compiledRelease", r)
                for p in r.get("parties") or []:
                    a = p.get("address") or {}; cn = str(a.get("countryName") or a.get("country") or ""); V[cn] += 1
                    if re.search(r"(?i)^(bq|sx|sh|bes|sxm|shn|an|ant)$|bonair|maarten|helena|eustat|caribi|antil", cn) or re.search(r"(?i)kralendijk|philipsburg|oranjestad|bonaire|eustatius|\bsaba\b", str(a.get("locality"))):
                        F[(p.get("name"), cn, a.get("locality"), str(p.get("roles")))] = 1
            print(j[-50:], len(rel), len(F), os.path.getsize("/tmp/t.json"))
        except Exception as x:
            print(j[-50:], type(x).__name__, str(x)[:120])
    print(V.most_common(25)); [print("P", f) for f in list(F)[:150]]
