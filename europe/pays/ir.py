"""Iran : recherche de listes publiques de sociétés (le registre ilenc.ssaa.ir et le Journal officiel rrk.ir ne répondent pas depuis GitHub)."""
import re, json, html as H, urllib.parse
from concurrent.futures import ThreadPoolExecutor

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
SITES = """https://daneshbonyan.isti.ir/ https://pub.daneshbonyan.ir/ https://www.daneshbonyan.ir/ https://data.gov.ir/ https://iranopendata.org/ https://opendata.ir/ https://www.codal.ir/ https://search.codal.ir/api/search/v1/companies
https://www.tsetmc.com/ https://cdn.tsetmc.com/api/Instrument/GetInstrumentSearch/a https://setadiran.ir/ https://eproc.setadiran.ir/eproc/tenders.do https://sajar.mporg.ir/ https://sajat.mporg.ir/ https://www.behinyab.ir/ https://behinyab.ir/
https://www.intamedia.ir/ https://www.tax.gov.ir/ https://my.tax.gov.ir/ https://evat.ir/ https://www.seo.ir/ https://www.ifb.ir/ https://iccima.ir/ https://www.tccim.ir/ https://www.tpo.ir/ https://www.fda.gov.ir/ https://irc.fda.gov.ir/ https://enamad.ir/ https://enamad.ir/DomainListForMIMT
https://www.rmto.ir/ https://www.centinsur.ir/ https://www.cbi.ir/ https://www.mimt.gov.ir/ https://www.amar.org.ir/ https://www.ime.co.ir/ https://nsr.ir/ https://sso.ssaa.ir/ https://irsherkat.ssaa.ir/ https://www.ssaa.ir/ https://qr.ssaa.ir/ https://ipm.ssaa.ir/ https://dadiran.ir/ https://www.rooznamehrasmi.ir/ https://www.gazette.ir/ https://rc.majlis.ir/
https://www.irenex.ir/ https://www.isipo.ir/ https://www.mcls.gov.ir/ https://www.icccoop.ir/ https://www.irica.ir/ https://www.ntsw.ir/ https://www.otaghiranonline.ir/ https://iranasnaf.ir/ https://isfahancci.ir/ https://mccima.com/ https://www.shccim.ir/ https://tzccim.ir/ https://www.irannsr.org/ https://www.irantradefair.com/""".split()


def sites(R):
    def un(u):
        try:
            P = R.Poli(); c, e, b = P.lire(u, timeout=40, maxi=300000); t = b.decode("utf-8", "replace"); ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
            return f"{u} : {c} {e.get('Content-Type')} {len(b)} | {txt(ti.group(1))[:90] if ti else ''}"
        except Exception as x:
            return f"{u} : {type(x).__name__} {str(x)[:110]}"
    with ThreadPoolExecutor(16) as ex:
        for l in ex.map(un, SITES):
            print("[ir]", l, flush=True)


def catalogues(R):
    P = R.Poli(); q = urllib.parse.quote
    for s in ["iran companies", "iranian companies", "iran company", "persian company", "iran business", "شرکت", "شرکت ها", "iran stock companies", "rrk", "rooznameh rasmi", "iran gazette", "codal", "daneshbonyan", "iran registry"]:
        for n, u in (("hf", f"https://huggingface.co/api/datasets?limit=40&search={q(s)}"), ("gh", f"https://api.github.com/search/repositories?per_page=30&q={q(s + (' dataset' if s.isascii() and ' ' in s else ''))}"),
                     ("zen", f"https://zenodo.org/api/records?size=15&type=dataset&q={q(s)}"), ("kag", f"https://www.kaggle.com/api/v1/datasets/list?search={q(s)}"), ("mend", f"https://data.mendeley.com/api/datasets?search={q(s)}")):
            try:
                c, e, b = P.lire(u, timeout=60); d = json.loads(b)
                l = d if isinstance(d, list) else d.get("items") or (d.get("hits") or {}).get("hits") or []
                print(f"[ir] {n} « {s} » {c} :", " ; ".join(str(x.get("id") if n == "hf" else x.get("full_name") or x.get("ref") or (x.get("metadata") or {}).get("title"))[:70] for x in l), flush=True)
            except Exception as x:
                print(f"[ir] {n} « {s} » : {type(x).__name__} {str(x)[:90]}", flush=True)


def kaggle(R):
    P = R.Poli()
    for r in ("invalizare/inc-reg-iranian-companies", "arshiakhodadadi/iranian-corporate-investment-and-industry-dataset", "tehranindex/iranian-tech-companies-registry-tehran-index", "hocohelper/securities-and-exchange-iran", "amirshnll/tsetmc-dataset"):
        for k in ("view", "list", "metadata"):
            try:
                c, e, b = P.lire(f"https://www.kaggle.com/api/v1/datasets/{k}/{r}", timeout=60); d = json.loads(b); d = d.get("info", d) if isinstance(d, dict) else d
                if k == "list":
                    print("[ir]", r, "fichiers :", [(f.get("name"), f.get("totalBytes"), f.get("creationDate")) for f in d.get("datasetFiles", [])][:30], flush=True)
                else:
                    print("[ir]", r, c, k, {x: str(d.get(x))[:1500] for x in ("title", "subtitle", "licenseName", "licenses", "description", "lastUpdated", "totalBytes") if d.get(x)}, flush=True)
            except Exception as x:
                print("[ir]", r, k, type(x).__name__, str(x)[:120], flush=True)


def liens(R):
    for u in ("https://www.tccim.ir/", "https://tzccim.ir/", "https://www.icccoop.ir/", "https://iranopendata.org/", "https://www.irannsr.org/", "https://www.cbi.ir/", "https://rasm.io/"):
        try:
            c, e, b = R.Poli().lire(u, timeout=60); t = b.decode("utf-8", "replace"); vus = []
            for h, l in re.findall(r'(?is)<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', t):
                x = f"{txt(l)[:45]}={urllib.parse.unquote(h)[:80]}"
                if x not in vus and re.search(r"(?i)عضو|اعضا|شرکت|کارت|بانک اطلاع|داده|member|compan|director|dataset|api|xls|تعاون|موسس", x):
                    vus.append(x)
            print("[ir]", u, c, len(vus), " | ".join(vus[:60])[:3500], flush=True)
        except Exception as x:
            print("[ir]", u, type(x).__name__, str(x)[:120], flush=True)


SITES2 = """https://iccbata.ir/ http://iccbata.ir/ http://daneshbonyan.isti.ir/ http://pub.daneshbonyan.ir/ http://www.codal.ir/ http://sajar.mporg.ir/ http://behinyab.ir/ http://iccima.ir/ http://enamad.ir/ http://data.gov.ir/ http://rrk.ir/ http://www.tpo.ir/ http://www.rmto.ir/ http://www.ifb.ir/
https://en.tse.ir/ https://tse.ir/ https://www.tse.ir/ https://imed.ir/ https://www.imed.ir/ https://en.iccima.ir/ https://yazdcci.ir/ https://www.yazdcci.ir/ https://ahwazccim.ir/ https://otaghahvaz.ir/ https://www.kccim.ir/ https://kermanccim.ir/ https://kccima.ir/ https://qazvinccima.ir/ https://qzccima.ir/ https://qomccima.ir/ https://araccima.ir/ https://arakccima.ir/
https://gilanccima.ir/ https://mazandaranccima.ir/ https://hamedanccima.ir/ https://semnanccima.ir/ https://zanjanccima.ir/ https://bushehrccima.ir/ https://bccim.ir/ https://golestanccima.ir/ https://ardabilccima.ir/ https://urmiaccima.ir/ https://uccima.ir/ https://albccima.ir/ https://alborzccima.ir/ https://fccima.ir/ https://ilamccima.ir/ https://lorestanccima.ir/ https://birjandccima.ir/ https://bandarabbasccima.ir/ https://zahedanccima.ir/ https://www.zccima.ir/
https://www.sanjesh.org/ https://satba.gov.ir/ https://www.cra.ir/ https://asnaf.cra.ir/ https://www.nicc.gov.ir/ https://irannsr.org/ https://www.ict.gov.ir/ https://tehran.irannsr.org/ https://www.investiniran.ir/ https://www.nigc.ir/ https://www.nipc.ir/ https://www.shana.ir/ https://iets.mporg.ir/ http://iets.mporg.ir/ https://www.dolat.ir/ https://sherkat.ir/ https://www.caa.gov.ir/ https://www.cao.ir/ https://www.pmo.ir/ https://www.ivo.ir/
https://www.mcth.ir/ https://www.farhang.gov.ir/ https://www.taavon.ir/ https://www.iraneximbank.com/ https://www.iranhoe.ir/ https://tamin.ir/ https://www.tamin.ir/ https://www.haj.ir/ https://shamad.saramad.ir/ https://g4b.ir/ https://mojavez.ir/ https://qmojavez.ir/ https://www.audit.org.ir/ https://www.iacpa.ir/ https://rade.ir/ https://www.irancode.ir/ https://iran-tech.ir/ https://www.isti.ir/ https://www.techpark.ir/ https://www.isti.ir/daneshbonyan""".split()


def echantillon(R):   # licence Apache 2.0 affichee ; formes et comptes seulement
    import io
    P = R.Poli(); u = "https://www.kaggle.com/api/v1/datasets/download/invalizare/inc-reg-iranian-companies"; c, e, b = P.lire(u, timeout=120); print("[ir] echantillon", c, e.get("Content-Type"), len(b), b[:2] == b"PK", flush=True)
    if b[:2] == b"PK":
        import zipfile; z = zipfile.ZipFile(io.BytesIO(b)); b = z.read(z.namelist()[0])
    d = R.pd.read_csv(io.BytesIO(b), dtype=str)
    print("[ir] echantillon", len(d), "lignes", flush=True)
    for k in d.columns:
        v = d[k].dropna(); print("[ir]   colonne", k, "remplie", len(v), "uniques", v.nunique(), "formes", v.head(3000).map(R.masque).value_counts().head(3).to_dict(), flush=True)


def forme_table(R, n, d):
    print("[ir]", n, len(d), "lignes", flush=True)
    for k in d.columns[:40]:
        v = d[k].dropna().astype(str); print("[ir]    ", str(k)[:60], "| remplie", len(v), "uniques", v.nunique(), "longueur", round(v.str.len().mean() if len(v) else 0, 1), "|", list(v.head(2000).map(R.masque).str[:40].value_counts().head(2).index), flush=True)


def essais4(R):
    import io, zipfile
    P = R.Poli()
    for r in ("Farmaanaa/iran_industrial_licenses_1403.csv", "Hooshaai/Iran_FDA_1400_Dataset", "puriaslm/mashaghel-iran-100", "mrjodi/financial"):
        try:
            d = json.loads(P.lire(f"https://huggingface.co/api/datasets/{r}")[2]); fs = [x["rfilename"] for x in d.get("siblings", [])]
            print("[ir] hf", r, "acces", d.get("gated"), "licence", (d.get("cardData") or {}).get("license"), d.get("lastModified"), fs[:20], flush=True)
            if "README.md" in fs:
                print("[ir]   notice", txt(P.lire(f"https://huggingface.co/datasets/{r}/raw/main/README.md")[2].decode("utf-8", "replace"))[:1200], flush=True)
            for f in [f for f in fs if re.search(r"(csv|xlsx|parquet|json|jsonl)$", f)][:2]:
                b = P.lire(f"https://huggingface.co/datasets/{r}/resolve/main/{urllib.parse.quote(f)}", timeout=200, maxi=60000000)[2]; g = io.BytesIO(b)
                forme_table(R, f, R.pd.read_parquet(g) if f.endswith("parquet") else R.pd.read_excel(g, dtype=str) if f.endswith("xlsx") else R.pd.read_csv(g, dtype=str, on_bad_lines="skip") if f.endswith("csv") else R.pd.read_json(g, lines=f.endswith("l"), dtype=False))
        except Exception as x:
            print("[ir] hf", r, type(x).__name__, str(x)[:200], flush=True)
    for r in ("invalizare/inc-reg-complete", "adivireza/tse-cmi", "themjns/monthly-major-shareholders-in-irans-stock-market"):
        try:
            d = json.loads(P.lire(f"https://www.kaggle.com/api/v1/datasets/view/{r}")[2]); print("[ir] kaggle", r, d.get("licenseName"), d.get("totalBytes"), txt(d.get("description") or "")[:700], flush=True)
            z = zipfile.ZipFile(io.BytesIO(P.lire(f"https://www.kaggle.com/api/v1/datasets/download/{r}", timeout=300)[2])); print("[ir]   fichiers", [(x.filename, x.file_size) for x in z.infolist()][:12], flush=True)
            for f in [x for x in z.namelist() if x.endswith((".csv", ".xlsx"))][:2]:
                g = io.BytesIO(z.read(f)); forme_table(R, f, R.pd.read_csv(g, dtype=str, on_bad_lines="skip") if f.endswith("csv") else R.pd.read_excel(g, dtype=str))
        except Exception as x:
            print("[ir] kaggle", r, type(x).__name__, str(x)[:200], flush=True)
    for u in ("https://www.iacpa.ir/institutions-list", "https://www.techpark.ir/companies", "https://tzccim.ir/?pageid=37", "https://ilamccima.ir/view/page/145/?lang=fa", "https://qomccima.ir/data/", "https://investinilam.ir/search/"):
        try:
            c, e, b = P.lire(u, timeout=90); t = b.decode("utf-8", "replace"); print("[ir] page", u, c, len(b), "tr", len(re.findall("<tr", t)), "entetes", [txt(x)[:25] for x in re.findall(r"(?is)<th[^>]*>(.*?)</th>", t)][:20], "liens fichiers", len(re.findall(r'href="[^"]+\.(?:xlsx?|pdf|csv|zip)', t)), "selects", re.findall(r'<select[^>]*name="([^"]+)', t)[:10], "classes", __import__("collections").Counter(re.findall(r'class="([^"]{3,60})"', t)).most_common(12), flush=True)
            print("[ir]   chemins", __import__("collections").Counter(re.sub(r"\d+", "9", re.sub(r"[?#].*", "", h))[:40] for h in re.findall(r'href="([^"]+)"', t)).most_common(8), "pagination", re.findall(r'href="([^"]*page=\d+[^"]*)"', t)[-3:], flush=True)
        except Exception as x:
            print("[ir] page", u, type(x).__name__, str(x)[:120], flush=True)


LIC = "https://huggingface.co/datasets/Farmaanaa/iran_industrial_licenses_1403.csv/resolve/main/iran_industrial_licenses_1403.csv"


def licences(R):
    c, e, b = R.Poli().lire(LIC, maxi=2000); print("[ir] licences", c, len(b), flush=True)
    R.telecharger(LIC, "/tmp/lic.csv"); return R.pd.read_csv("/tmp/lic.csv", dtype=str, on_bad_lines="skip")


def sonde(R):
    P = R.Poli(); d = licences(R); forme_table(R, "licences", d)
    for k in d.columns:
        if 1 < d[k].nunique() < 60 and not re.search(r"(?i)name|nam|tel|phone|نام|تلفن", str(k)):
            print("[ir]   valeurs", k, d[k].value_counts().head(40).to_dict(), flush=True)
    j = json.loads(P.lire("https://huggingface.co/datasets/Farmaanaa/iran_industrial_licenses_1403.csv/raw/main/datapackage.json")[2])
    print("[ir] datapackage", {k: str(v)[:200] for k, v in j.items() if k != "resources"}, [[f.get("name"), f.get("title"), str(f.get("description"))[:80]] for r in j.get("resources", []) for f in (r.get("schema") or {}).get("fields", [])], flush=True)
    l = json.loads(P.lire("https://huggingface.co/api/datasets?author=Farmaanaa&limit=500")[2]); print("[ir] auteur", len(l), [x["id"].split("/")[1] for x in l], flush=True)
    for q in ("industrial licenses", "پروانه بهره برداری", "iran mines", "iran license", "شرکت", "persian companies", "tehran", "iran tender", "iran export", "farsi business"):
        l = json.loads(P.lire("https://huggingface.co/api/datasets?limit=60&search=" + urllib.parse.quote(q))[2]); print("[ir] hf", q, len(l), [x["id"] for x in l][:40], flush=True)


def recolte(R):
    raise RuntimeError("pas encore de source")
