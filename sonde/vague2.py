"""Sonde : libellés de la taxonomie finlandaise (fichier public de l'État)."""
import io, json, re, urllib.request, zipfile
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
def o(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()
R = []
for b in ("https://avoindata.suomi.fi/data", "https://www.avoindata.fi/data"):
    try:
        R = json.loads(o(b + "/api/3/action/package_show?id=sbr-taksonomia-osakeyhtioiden-ja-saatioiden-paivitykset"))["result"]["resources"]; break
    except Exception as e:
        print("##", b, type(e).__name__, getattr(e, "code", ""))
for r in R:
    print("## res", r.get("name"), r.get("format"), r["url"], r.get("size"))
Z = [r["url"] for r in R if r["url"].endswith(".zip")]
for u in Z[:2]:
    z = zipfile.ZipFile(io.BytesIO(o(u))); N = z.namelist()
    print("## zip", u[-60:], len(N), [n for n in N if re.search(r"/mc?/|dict.*mem.*lab|/MC", n, re.I)][:12])
    for n in N:
        if re.search(r"(?i)/(dom/)?mc/.*lab-(en|fi)\.xml$", n):
            t = z.read(n).decode("utf-8", "replace")
            L = re.findall(r'label[^>]*id="[^"]*?(x\d+)[^"]*"[^>]*>([^<]+)<', t) or re.findall(r'xlink:label="[^"]*?(x\d+)[^"]*"[^>]*>([^<]+)<', t)
            G = [(a, b) for a, b in L if re.search(r"(?i)turnover|revenue|net sales|profit|loss|total|equity|cash|personnel|employee|assets|liikevaihto|voitto|taseen|oma p|rahat|henkil", b)]
            print("## lab", n[-60:], len(L), G[:140])
