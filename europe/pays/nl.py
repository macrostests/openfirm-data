"""Pays-Bas : listes officielles ouvertes d'entreprises (le registre KVK est payant)."""
import json, re, time, urllib.parse, urllib.error, html

DOC = re.compile(r'(?i)(?:href|src|data-href)="([^"]+?(?:\.(?:xlsx?|csv|ods|zip|xml|json|pdf)\b|/download|/binaries/|rest/v|format=)[^"]*)"')


def page(R, u, voir=25):
    try:
        if not R.permis(u):
            print("[nl] robots interdit", u, flush=True); return ""
        time.sleep(1.1); b = R.get(u, 90); t = b.decode("utf8", "ignore"); L = list(dict.fromkeys(html.unescape(x) for x in DOC.findall(t)))
        print(f"[nl] 200 {u} {len(b)} o, {len(L)} documents : {[x[-150:] for x in L[:voir]]}", flush=True); return t
    except urllib.error.HTTPError as e:
        print("[nl] HTTP", e.code, u, flush=True)
    except Exception as e:
        print("[nl]", type(e).__name__, str(e)[:120], u, flush=True)
    return ""


def sonde(R):
    N = ["2021/register-derde", "2021/register-vierde", "2021/register-vijfde", "2022/register-eerste", "2022/register-tweede", "2022/register-zesde", "2022/register-zevende", "2022/register-achtste"]
    for u in [f"https://www.uwv.nl/nl/wet-open-overheid/documenten/{x}-aanvraagperiode-now" for x in N] + [
            "https://www.rijksfinancien.nl/open-data/financi%C3%ABle%20instrumenten", "https://data.overheid.nl/dataset/financile-instrumenten-2022", "https://www.rvo.nl/onderwerpen/open-data",
            "https://www.rvo.nl/subsidies-financiering/tvl/publicatieplicht-staatssteun-tvl", "https://www.jaarverantwoordingzorg.nl/gegevens-bekijken", "https://www.landelijkregisterkinderopvang.nl/", "https://www.landelijkregisterkinderopvang.nl/opendata",
            "https://ind.nl/nl/openbaar-register-erkende-referenten/openbaar-register-arbeid-regulier-en-kennismigranten", "https://ind.nl/nl/openbaar-register-erkende-referenten", "https://www.niwo.nl/", "https://www.skal.nl/", "https://www.tenderned.nl/cms/nl/aanbesteden-in-cijfers/datasets-aanbestedingen",
            "https://stagemarkt.nl/", "https://insolventies.rechtspraak.nl/", "https://www.kvk.nl/zoeken/", "https://www.zorgkaartnederland.nl/", "https://www.zoeken.lrza.nl/", "https://www.transparantieregister.nl/", "https://www.afm.nl/nl-nl/sector/registers"]:
        page(R, u)
    vus = set()
    for q in ("kvk", "kvk-nummer", "bedrijven register", "handelsregister", "vergunninghouders", "subsidieontvangers", "erkende bedrijven", "bedrijvenregister", "zorgaanbieders", "leerbedrijven", "ondernemingen lijst"):
        u = "https://data.overheid.nl/data/api/3/action/package_search?rows=60&q=" + urllib.parse.quote(q)
        try:
            if not R.permis(u):
                print("[nl] robots interdit", u); break
            time.sleep(1.1); j = json.loads(R.get(u, 90))["result"]; print(f"[nl] data.overheid « {q} » : {j['count']}", flush=True)
            for p in j["results"]:
                if p["name"] in vus:
                    continue
                vus.add(p["name"]); f = sorted({(r.get("format") or "").rsplit("/", 1)[-1] for r in p["resources"]})
                print("   ", p["name"][:70], "|", p["title"][:80], "|", f[:5], "|", str(p.get("license_id"))[-25:], flush=True)
        except Exception as e:
            print("[nl] overheid", type(e).__name__, str(e)[:150], flush=True); break
    for q in ("kvk", "netherlands companies", "dutch companies", "nederlandse bedrijven", "handelsregister"):
        try:
            j = json.loads(R.get("https://huggingface.co/api/datasets?limit=40&search=" + urllib.parse.quote(q), 60)); print("[nl] HF", q, [x["id"] for x in j], flush=True)
            j = json.loads(R.get("https://zenodo.org/api/records?size=15&type=dataset&q=" + urllib.parse.quote(q), 60)); print("[nl] zenodo", q, [x["metadata"]["title"][:70] for x in j["hits"]["hits"]], flush=True)
        except Exception as e:
            print("[nl] hf/zenodo", type(e).__name__, str(e)[:100], flush=True)
    for q in ("erkende", "bedrijf", "erkenninghouder"):
        try:
            j = json.loads(R.get("https://api.eu.socrata.com/api/catalog/v1?domains=opendata.rdw.nl&limit=40&q=" + q, 60)); print("[nl] RDW", q, [(x["resource"]["id"], x["resource"]["name"][:60], x["resource"]["columns_field_name"][:12]) for x in j["results"]], flush=True)
        except Exception as e:
            print("[nl] rdw", type(e).__name__, str(e)[:100], flush=True)


def recolte(R):
    raise RuntimeError("nl : pas encore de lecture")
