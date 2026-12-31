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


def sonde(R):
    kaggle(R); liens(R)


def recolte(R):
    raise RuntimeError("pas encore de source")
