"""Sonde : Pologne, données individuelles des contribuables CIT. Liens et en-têtes seulement."""
import io, re, urllib.request, openpyxl
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
def p(u, n=10**8): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read(n)
B = "https://www.gov.pl"; V, F, A = set(), ["/web/finanse/indywidualne-dane-podatnikow-cit"], []
while F and len(V) < 25:
    u = F.pop(0)
    if u in V: continue
    V.add(u); t = p(B + u).decode("utf8", "replace"); m = t[t.find("<main"):t.find("</main")] if "<main" in t else t
    L = re.findall(r'<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', m, re.S)
    F += [a for a, b in L if a.startswith("/web/finanse/") and re.search(r"cit|20\d\d", a, re.I) and not re.search("jst|uslugi", a)]
    A += [(a, re.sub(r"<[^>]+>|\s+", " ", b).strip()[:110], u[-45:]) for a, b in L if "/attachment/" in a]
print("## pages", V); print("## fichiers", len(A), A[:60])
for a, b, u in A[:3]:
    try:
        x = p(B + a if a.startswith("/") else a)
        if x[:2] == b"PK":
            for s in openpyxl.load_workbook(io.BytesIO(x), read_only=True): print("##", b, s.title, s.max_row, [[str(y)[:45] for y in r] for r in s.iter_rows(max_row=5, values_only=True) if any("NIP" in str(y) for y in r)])
        else: print("##", b, x[:8])
    except Exception as e: print("## erreur", type(e).__name__, str(e)[:90])
