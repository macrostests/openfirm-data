"""Sonde du lot « brevets » : catalogues officiels de données ouvertes, jeux sur les brevets, marques et dessins. N'affiche que des titres de jeux, licences, adresses de fichiers, statuts et colonnes."""
import json, re, sys, time, urllib.parse, urllib.request, urllib.error
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}


def lire(u, n=None, entetes=None, t=60):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={**UA, **(entetes or {})}), timeout=t) as r:
            return r.status, dict(r.headers), r.read(n) if n else r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), b""
    except Exception as e:
        return type(e).__name__, {}, b""


def jeu(d, maxi=40):
    print("  ##", d.get("name"), "|", str(d.get("title"))[:120], "| licence", d.get("license_id"), d.get("license_title"), "| maj", str(d.get("metadata_modified"))[:10], "| org", (d.get("organization") or {}).get("name"), flush=True)
    for r in (d.get("resources") or [])[:maxi]:
        print("     ", r.get("format"), r.get("size"), str(r.get("last_modified") or r.get("created"))[:10], str(r.get("name"))[:70], r.get("url"), flush=True)


CKAN = {"au": ("https://data.gov.au/data/api/3/action/", ["organization:ip-australia", "iprapid", "ipgod"]),
        "ca": ("https://open.canada.ca/data/api/3/action/", []),
        "lv": ("https://data.gov.lv/dati/api/3/action/", ["preču zīmes", "patenti", "Patentu valde", "dizainparaugi"]),
        "cl": ("https://datos.gob.cl/api/3/action/", ["INAPI", "marcas comerciales", "patentes de invención"]),
        "fi": ("https://avoindata.suomi.fi/data/api/3/action/", ["tavaramerkki", "patentti"]),
        "mx": ("https://www.datos.gob.mx/api/3/action/", ["IMPI", "marcas", "patentes"]),
        "il": ("https://data.gov.il/api/3/action/", ["patents", "trademarks", "סימני מסחר", "פטנטים"]),
        "ro": ("https://data.gov.ro/api/3/action/", ["OSIM", "marci"]),
        "ua": ("https://data.gov.ua/api/3/action/", ["торговельні марки", "винаходи патенти"]),
        "gb": ("https://ckan.publishing.service.gov.uk/api/3/action/", ["organization:intellectual-property-office"]),
        "ie": ("https://data.gov.ie/api/3/action/", ["patents", "trade marks"]),
        "nz": ("https://catalogue.data.govt.nz/api/3/action/", ["IPONZ", "trade marks"]),
        "br": ("https://dadosabertos.inpi.gov.br/api/3/action/", ["*:*"]),
        "us": ("https://catalog.data.gov/api/3/action/", ["trademark case files", "patentsview"]),
        "sg": ("https://data.gov.sg/api/3/action/", []),
        "ar": ("https://datos.gob.ar/api/3/action/", ["INPI marcas", "patentes invención"]),
        "pe": ("https://www.datosabiertos.gob.pe/api/3/action/", ["indecopi marcas"]),
        "uy": ("https://catalogodatos.gub.uy/api/3/action/", ["marcas patentes DNPI"]),
        "ec": ("https://datosabiertos.gob.ec/api/3/action/", ["SENADI", "marcas"]),
        "cz": ("https://data.gov.cz/api/3/action/", [])}


def main():
    for cc, (b, Q) in CKAN.items():
        for q in Q:
            s, h, x = lire(b + "package_search?" + urllib.parse.urlencode({"q": q, "rows": 12}))
            try:
                r = json.loads(x)["result"]
            except Exception:
                print("==", cc, q, s, h.get("Content-Type"), "pas de JSON", flush=True); time.sleep(2); continue
            print("==", cc, q, s, r["count"], flush=True)
            for d in r["results"]:
                jeu(d, 30 if cc in ("au", "br", "lv", "il") else 8)
            time.sleep(1)
    for i in ("4bf74760-7ae7-4c83-ace8-b84a3b9aea8d", "fe1dfbb9-0fc3-42ca-b2a9-6ca4c05dbac9", "d92aacca-769f-4e8e-9d79-0bcf3078ff21"):
        s, h, x = lire("https://open.canada.ca/data/api/3/action/package_show?id=" + i)
        d = json.loads(x)["result"]; d["resources"] = [r for r in d["resources"] if re.search("main|party|dictionary|registr", r["url"], re.I)]
        print("== ca", s); jeu(d, 60)
    for q in ("marcas", "patentes concedidas", "patentes presentadas", "propiedad industrial", "signos distintivos"):
        s, h, x = lire("https://api.us.socrata.com/api/catalog/v1?" + urllib.parse.urlencode({"domains": "www.datos.gov.co", "search_context": "www.datos.gov.co", "q": q, "limit": 8}))
        print("== co", q, s)
        for r in json.loads(x).get("results", []) if x else []:
            y = r["resource"]; print("  ##", y["id"], y["name"][:100], "|", r.get("metadata", {}).get("license"), "|", y.get("attribution"), y.get("data_updated_at", "")[:10], y.get("columns_name"), flush=True)
    for cc, u in {"fr": "https://www.data.gouv.fr/api/1/datasets/?q=inpi+brevets+marques&page_size=12", "fr2": "https://www.data.gouv.fr/api/1/datasets/?organization=534fffa8a3a7292c64a7809e&page_size=30", "pt": "https://dados.gov.pt/api/1/datasets/?q=marcas+patentes+INPI&page_size=12"}.items():
        s, h, x = lire(u); print("==", cc, s)
        for d in json.loads(x).get("data", []) if x else []:
            print("  ##", d["id"], d["title"][:100], d.get("license"), str(d.get("last_modified"))[:10], [(r.get("format"), r.get("filesize"), r["url"]) for r in d["resources"][:4]], flush=True)
    for cc, u in {"es": "https://datos.gob.es/apidata/catalog/dataset/title/marcas.json?_pageSize=10", "es2": "https://datos.gob.es/apidata/catalog/dataset/title/patentes.json?_pageSize=10", "pl": "https://api.dane.gov.pl/1.4/search?q=znaki%20towarowe%20patenty&per_page=10", "no": "https://data.brreg.no/fullmakt",
                  "lt": "https://data.gov.lt/datasets/?q=patent", "ee": "https://avaandmed.eesti.ee/api/datasets?search=patent&limit=10", "tw": "https://data.gov.tw/dataset/15979", "tw2": "https://cloud.tipo.gov.tw/S220/opdata/api/file/api/patent", "euipo": "https://euipo.europa.eu/robots.txt", "wipo": "https://www.wipo.int/robots.txt",
                  "eu": "https://data.europa.eu/api/hub/search/search?q=trademarks%20patents%20register&limit=20", "cz": "https://upv.gov.cz/sluzby-uradu/otevrena-data", "cz2": "https://isdv.upv.gov.cz/webapp/opendata", "gb": "https://www.gov.uk/api/content/government/publications/ipo-patent-data", "ctgov": "https://clinicaltrials.gov/api/v2/stats/size",
                  "ge": "https://www.sakpatenti.gov.ge/en/", "us": "https://data.uspto.gov/robots.txt", "in": "https://www.data.gov.in/robots.txt"}.items():
        s, h, x = lire(u); t = x.decode("utf-8", "replace")
        print("==", cc, s, h.get("Content-Type"), len(x), flush=True)
        if "json" in str(h.get("Content-Type")):
            print("    ", sorted(set(re.findall(r'"(?:title|landingPage|downloadURL|accessURL|name|link|download_url|format)"\s*:\s*"([^"]{3,160})"', t)))[:60], flush=True)
        elif "robots" in u:
            print(t[:600], flush=True)
        else:
            print("    ", sorted(set(re.findall(r'href="([^"]*(?:patent|znack|opendata|open-data|otevren|marke|\.zip|\.csv|\.xml|dataset)[^"]*)"', t, re.I)))[:60], flush=True)
        time.sleep(1)


main()
