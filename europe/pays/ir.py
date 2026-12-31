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


def essais3(R):
    import io, zipfile
    P = R.Poli(); q = urllib.parse.quote
    b = P.lire("https://www.kaggle.com/api/v1/datasets/download/invalizare/inc-reg-iranian-companies", timeout=120)[2]; z = zipfile.ZipFile(io.BytesIO(b)); d = R.pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), dtype=str)
    n = d["id"]; print("[ir] longueurs", n.str.len().value_counts().to_dict(), "debuts", n.str[:3].value_counts().head(12).to_dict(), "suffixe .0", int(n.str.endswith(".0").sum()), flush=True)
    c = lambda x: (lambda t: (10 - 0) and ((sum((int(t[i]) + int(t[9]) + 2) * [29, 27, 23, 19, 17][i % 5] for i in range(10)) % 11) % 10) == int(t[10]))(x)
    e = n[n.str.fullmatch(r"\d{11}")]; print("[ir] cle de controle juste", int(e.map(c).sum()), "sur", len(e), "; croissant", bool(n.is_monotonic_increasing), flush=True)
    t = R.collections.Counter(w for x in d["name"] for w in x.split()); print("[ir] mots", [(w, k) for w, k in t.most_common(40)], flush=True); print("[ir] longueur des noms", d["name"].str.len().describe().round(1).to_dict(), flush=True)
    for u in ("https://www.kaggle.com/api/v1/datasets/list?user=invalizare", "https://huggingface.co/api/datasets?author=invalizare", "https://api.github.com/users/invalizare/repos", "https://api.github.com/repos/BaseMax/AmirkabirIndustrialTown", "https://api.github.com/repos/BaseMax/AmirkabirIndustrialTown/contents",
              "https://api.github.com/orgs/Rasmio-com/repos", "https://api.github.com/search/repositories?q=ilenc", "https://api.github.com/search/repositories?q=%s" % q("شناسه ملی"), "https://api.github.com/search/repositories?q=%s" % q("روزنامه رسمی"), "https://api.github.com/search/repositories?q=daneshbonyan", "https://api.github.com/search/repositories?q=%s" % q("دانش بنیان"), "https://api.github.com/search/repositories?q=iran+companies+list",
              "https://huggingface.co/api/datasets?search=inc-reg", "https://huggingface.co/api/datasets?search=iran&limit=300", "https://huggingface.co/api/datasets?search=persian-news&limit=20", "https://www.kaggle.com/api/v1/datasets/list?search=iran+registered+companies", "https://www.kaggle.com/api/v1/datasets/list?search=inc-reg", "https://www.kaggle.com/api/v1/datasets/list?search=tehran+companies", "https://www.kaggle.com/api/v1/datasets/list?search=iran+startups"):
        try:
            c, e, b = P.lire(u, timeout=60); d = json.loads(b); l = d if isinstance(d, list) else d.get("items") or [d]
            print("[ir]", urllib.parse.unquote(u)[-60:], c, len(l), [f"{x.get('full_name') or x.get('ref') or x.get('id') or x.get('name')}|{((x.get('license') or {}) or {}).get('spdx_id') if isinstance(x.get('license'), dict) else x.get('licenseName') or ''}|{x.get('size') or x.get('totalBytes') or ''}" for x in l][:120], flush=True)
        except Exception as x:
            print("[ir]", u[-60:], type(x).__name__, str(x)[:120], flush=True)
    for h in ("https://qlever.dev/api/wikidata", "https://qlever.cs.uni-freiburg.de/api/wikidata"):
        try:
            for nom, w in (("societes", "?s wdt:P17 wd:Q794 . ?s wdt:P31/wdt:P279* wd:Q4830453 ."), ("siege", "?s wdt:P159/wdt:P17 wd:Q794 . ?s wdt:P31/wdt:P279* wd:Q4830453 .")):
                r = "PREFIX wdt: <http://www.wikidata.org/prop/direct/> PREFIX wd: <http://www.wikidata.org/entity/> SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE { " + w + " }"
                c, e, b = P.lire(h + "?query=" + q(r), entetes={"Accept": "application/sparql-results+json"}); print("[ir] qlever", nom, c, [x["n"]["value"] for x in json.loads(b)["results"]["bindings"]], flush=True)
            break
        except Exception as x:
            print("[ir] qlever", h, type(x).__name__, str(x)[:150], flush=True)
    for u in ("https://qomccima.ir/", "https://ilamccima.ir/", "https://www.iacpa.ir/", "https://www.techpark.ir/", "https://www.tccim.ir/", "https://tzccim.ir/", "https://tzccim.ir/?pageid=37", "https://www.icccoop.ir/", "https://rade.ir/"):
        try:
            c, e, b = P.lire(u, timeout=60); t = b.decode("utf-8", "replace"); v = []
            for h, l in re.findall(r'(?is)<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', t):
                x = f"{txt(l)[:30]}={urllib.parse.unquote(h)[:60]}"
                if len(txt(l)) > 2 and len(txt(l)) < 40 and x not in v:
                    v.append(x)
            print("[ir] menu", u, c, len(b), len(v), " | ".join(v[:200])[:6000], flush=True)
        except Exception as x:
            print("[ir] menu", u, type(x).__name__, str(x)[:120], flush=True)


def sonde(R):
    essais3(R)


def recolte(R):
    raise RuntimeError("pas encore de source")
