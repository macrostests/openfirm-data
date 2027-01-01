"""Oman : recherche d'une liste officielle ou libre d'entreprises."""
import re, json, urllib.parse


def voir(R, P, urls, motif=r"(?i)compan|establish|supplier|vendor|contract|directory|licen|factor|member|list|data|شرك|مؤسس|منشآ|مصنع|دليل|سجل|موردي|مكاتب|بيانات|قائمة", n=45):
    for u in urls:
        try:
            c, e, b = P.lire(u, timeout=45)
        except R.Refus as x:
            print("REFUS", u, x); continue
        except Exception as x:
            print("ERREUR", u, type(x).__name__, str(x)[:120]); continue
        t = b.decode("utf8", "replace"); ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
        print("==", c, len(b), e.get("Content-Type"), u, "|", ti.group(1).strip()[:90] if ti else t[:150].replace("\n", " "))
        vus = set()
        for h, x in re.findall(r"""(?is)<a\b[^>]*href=["']([^"'#]+)["'][^>]*>(.*?)</a>""", t):
            x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x)).strip()[:70]
            if h not in vus and re.search(motif, h + " " + x) and len(vus) < n:
                vus.add(h); print("   ", urllib.parse.urljoin(u, h)[:170], "|", x)
        for s in re.findall(r"""(?is)<script[^>]+src=["']([^"']+)""", t)[:6] if not vus else []:
            print("    js", s[:150])


def sonde(R):
    P = R.Poli()
    voir(R, P, ["https://data.gov.om/", "https://www.data.gov.om/", "https://opendata.gov.om/", "https://oman.gov.om/", "https://www.ncsi.gov.om/",
        "https://etendering.tenderboard.gov.om/product/publicDash", "https://www.tenderboard.gov.om/", "https://tejarah.gov.om/", "https://www.sme.gov.om/", "https://riyada.gov.om/",
        "https://chamberoman.om/", "https://www.chamberoman.om/", "https://chamberoman.com/", "https://www.msx.om/companies.aspx", "https://www.msx.om/", "https://cbo.gov.om/", "https://fsa.gov.om/", "https://www.cma.gov.om/",
        "https://opaz.gov.om/", "https://www.madayn.om/", "https://madayn.om/", "https://www.mol.gov.om/", "https://www.mtcit.gov.om/", "https://mht.gov.om/", "https://tms.taxoman.gov.om/", "https://taxoman.gov.om/",
        "https://www.businessgateways.com/", "https://qanoon.om/", "https://moh.gov.om/", "https://www.ea.gov.om/", "https://tra.gov.om/", "https://omanmade.om/", "https://www.omanindustry.om/", "https://sohar.om/", "https://www.soharportandfreezone.com/", "https://freezone-sohar.com/", "https://www.duqm.gov.om/", "https://sfzco.om/", "https://manafith.om/", "https://moei.gov.om/", "https://mem.gov.om/", "https://www.mm.gov.om/", "https://oman-sme-intel.pages.dev/"])
    for q in ["oman companies", "oman company", "oman business directory", "oman suppliers", "muscat companies"]:
        for u in ["https://api.github.com/search/repositories?per_page=30&q=", "https://huggingface.co/api/datasets?limit=50&search=", "https://zenodo.org/api/records?size=20&q="]:
            try:
                c, e, b = P.lire(u + urllib.parse.quote(q)); j = json.loads(b)
                L = [(r["full_name"], (r["description"] or "")[:90]) for r in j["items"]] if "github" in u else [r["id"] for r in j] if "hugging" in u else [(r["id"], r["metadata"]["title"][:80]) for r in j["hits"]["hits"]]
                print("##", q, u[:35], c, L)
            except Exception as x:
                print("##", q, u[:35], type(x).__name__, str(x)[:100])
