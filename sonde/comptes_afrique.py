"""Sonde du lot comptes-afrique : statuts, tailles, licences, colonnes et formats de numéro. Jamais une ligne de données."""
import json, os, re, sys, time, urllib.parse, urllib.request, urllib.error
sys.path.insert(0, "europe")
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}


def lire(u, t=40, n=3_000_000, data=None, h={}):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={**UA, **h}, data=data), timeout=t) as r:
            return r.status, dict(r.headers), r.read(n)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), b""
    except Exception as e:
        return type(e).__name__ + " " + str(getattr(e, "reason", ""))[:60], {}, b""


def voir(u, texte=0, **k):
    s, h, b = lire(u, **k); print("==", u, s, h.get("Content-Type"), h.get("Content-Length"), len(b), flush=True)
    if texte:
        print(b[:texte].decode("utf-8", "replace"))
    time.sleep(1); return b


def bases():
    import duckdb
    from comptes import RACINE, SEAU, r2
    s3, c, P = r2(), duckdb.connect(), {}
    for p in s3.get_paginator("list_objects_v2").paginate(Bucket=SEAU, Prefix=RACINE):
        for o in p.get("Contents", []):
            x = o["Key"][len(RACINE):].split("/", 1)
            if len(x) == 2:
                P.setdefault(x[0], []).append((x[1], o["Size"]))
    print("pays :", " ".join(sorted(P)))
    print("monde :", P.get("monde"))
    AF = "za ng gh ke ug tz rw et eg ma tn dz ly sn ci bf ml ne tg bj cm ga cg cd cf td gn sl lr gm gw cv st mr mu mg sc km dj so ss sd er zm zw mw mz ao na bw ls sz bi gq il ps jo lb sy iq ir sa ae qa kw bh om ye tr cy".split()
    for cc in AF + [x for x in P if x[:3] in ("ae-", "tr-")]:
        if cc not in P:
            continue
        print(cc, P[cc])
        if any(x[0] == "entreprises.parquet" for x in P[cc]):
            s3.download_file(SEAU, f"{RACINE}{cc}/entreprises.parquet", "/tmp/b.parquet")
            k = [x[0] for x in c.execute("DESCRIBE SELECT * FROM '/tmp/b.parquet'").fetchall()]
            print("  ", c.execute("SELECT count(*), count(numero), count(nom) FROM '/tmp/b.parquet'").fetchone(), c.execute("SELECT regexp_replace(regexp_replace(CAST(numero AS VARCHAR), '[0-9]', '9', 'g'), '[A-Za-z]', 'A', 'g') f, count(*) FROM '/tmp/b.parquet' GROUP BY 1 ORDER BY 2 DESC LIMIT 4").fetchall(), k, flush=True)


CKAN = {"https://data.gov.il/api/3/action/": "עמותות|חברות|תאגידים|בנקים|ביטוח|רישיונות עסק|חברות ממשלתיות|הקדשות|קרנות|מפעלים|יזם|מחזור|מכרזים|קבלנים",
        "https://catalog.data.gov.tn/api/3/action/": "sociétés|entreprises|entreprises publiques|états financiers|permis|hydrocarbures|banques|redevance|effectif",
        "https://www.data.gov.ma/data/api/3/action/": "sociétés|entreprises|établissements publics|permis miniers|banques|assurances|cotées",
        "https://data.gouv.ci/api/3/action/": "sociétés|entreprises", "https://data.gov.gh/api/3/action/": "companies|mining|banks",
        "https://data.gov.mu/api/3/action/": "companies|licence", "https://data.govmu.org/api/3/action/": "companies|licence", "https://data.gov.za/api/3/action/": "companies",
        "https://data.gov.bh/api/3/action/": "companies", "https://www.opendata.go.ke/api/3/action/": "companies", "https://opendata.go.tz/api/3/action/": "companies",
        "https://data.gouv.sn/api/3/action/": "entreprises", "https://data.gov.ng/api/3/action/": "companies", "https://data.gouv.bj/api/3/action/": "entreprises",
        "https://energydata.info/api/3/action/": "eiti|licenses|mining|petroleum companies", "https://data.gov.ae/api/3/action/": "companies", "https://opendata.gov.jo/api/3/action/": "companies", "https://data.gov.qa/api/3/action/": "companies"}


def ckan():
    for b, q in CKAN.items():
        vus = {}
        for m in q.split("|"):
            s, h, d = lire(b + "package_search?rows=60&q=" + urllib.parse.quote(m)); time.sleep(.7)
            try:
                j = json.loads(d)["result"]
            except Exception:
                print("##", b, m, s, h.get("Content-Type"), len(d), flush=True); break
            for p in j["results"]:
                vus[p["name"]] = p
        print("##", b, len(vus), "jeux")
        for p in list(vus.values())[:260]:
            f = {}
            for r in p["resources"]:
                f[str(r.get("format"))] = f.get(str(r.get("format")), 0) + 1
            print("-", p["name"][:60], "|", str(p.get("title"))[:90], "|", p.get("license_id") or p.get("license_title"), "|", (p.get("organization") or {}).get("title", "")[:30], "|", f, "|", str(p.get("metadata_modified"))[:10])


def divers():
    voir("https://eiti-database.eiti.org/robots.txt", 500); voir("https://eiti.org/robots.txt", 1500); voir("https://api.eiti.org/robots.txt", 300)
    b = voir("https://eiti.org/api"); print(sorted(set(re.findall(r'href="([^"]*api[^"]*)"', b.decode("utf-8", "replace"))))[:40]); print(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", b.decode("utf-8", "replace")))[-6000:])
    for u in ("https://eiti.org/api/v2.0", "https://eiti.org/api/v2.0/summary_data?page=1", "https://eiti.org/api/v2.0/organisation?page=1", "https://eiti.org/api/v2.0/revenue?page=1", "https://api.eiti.org/api/v2.0/organisation", "https://eiti.org/api/v1.0/organisation"):
        voir(u, 700)
    for u in ("https://extractives.company-information.service.gov.uk/", "https://extractives.companieshouse.gov.uk/", "https://natural-resources.canada.ca/minerals-mining/services-mining-industry/extractive-sector-transparency/links-estma-reports",
              "https://www.resbank.co.za/en/home/what-we-do/statistics/releases/banking-sector-information/banking-sector-data/total-banks-data", "https://www.resbank.co.za/robots.txt", "https://www.jse.co.za/terms-and-conditions", "https://www.brvm.org/robots.txt", "https://www.casablanca-bourse.com/fr/conditions-d-utilisation",
              "https://maps.gov.il/robots.txt", "https://www.guidestar.org.il/robots.txt", "https://dados.gov.mz", "https://data.gov.sa/api/", "https://www.data.gov.qa/api/explore/v2.1/catalog/datasets?limit=1", "https://www.data.gov.bh/api/explore/v2.1/catalog/datasets?limit=1",
              "https://data.bayanat.ae/api/3/action/package_list", "https://www.dubaipulse.gov.ae/", "https://portals.landfolio.com/", "https://portals.landfolio.com/zambia/", "https://portals.landfolio.com/namibia/", "https://portals.landfolio.com/kenya/", "https://portals.landfolio.com/mozambique/", "https://portal.madini.go.tz/map/", "https://www.petroleum.gov.gh", "https://www.ghanapetroleumregister.com/", "https://ghana.revenuedev.org/", "https://drclicences.cami.cd/", "https://sierraleone.revenuedev.org/", "https://rdc.revenuedev.org/", "https://mali.revenuedev.org/", "https://liberia.revenuedev.org", "https://itie.sn", "https://contrats.itie.sn", "https://donnees.itie.sn", "https://neiti.gov.ng", "https://bo.neiti.gov.ng"):
        voir(u)


if __name__ == "__main__":
    for x in sys.argv[1:]:
        print("######", x, flush=True); globals()[x]()
