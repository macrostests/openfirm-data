"""Sonde : Pologne, impôt des grandes sociétés (ministère des Finances). Colonnes seulement."""
import io, json, re, urllib.request, zipfile
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
def p(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=50).read()
d = json.loads(p("https://api.dane.gov.pl/1.4/datasets/162/resources?per_page=50&sort=-data_date")); L = [(x["attributes"]["title"], x["attributes"]["format"], x["attributes"].get("file_url") or x["attributes"].get("link")) for x in d["data"]]
for x in L: print("##", x)
import openpyxl
for t, f, u in L[:4]:
    try:
        b = p(u)
        if f == "xlsx" or b[:2] == b"PK":
            w = openpyxl.load_workbook(io.BytesIO(b), read_only=True)
            for s in w: print("## feuille", s.title, s.max_row, [[str(y)[:60] for y in r] for r in s.iter_rows(max_row=3, values_only=True)][:2])
        else: print("## tete", b[:600].decode("utf8", "replace").split("\n")[0])
    except Exception as e: print("## erreur", type(e).__name__, str(e)[:100])
