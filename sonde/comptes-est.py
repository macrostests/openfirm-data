"""Sonde du lot comptes-est : statuts, licences, titres de jeux et noms de fichiers seulement, jamais une ligne de données."""
import json, os, re, sys, time, urllib.parse, urllib.request, urllib.error, concurrent.futures
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}


def lire(u, t=60, n=3_000_000):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t) as r:
        return r.status, dict(r.headers), r.read(n)


def err(e):
    return f"{type(e).__name__} {getattr(e, 'code', '')} {str(getattr(e, 'reason', ''))[:80]}"


def ckan(nom, api, mots):
    O = []
    for m in mots:
        try:
            j = json.loads(lire(f"{api}/package_search?rows=12&q=" + urllib.parse.quote(m))[2])["result"]
            O.append(f"[{nom}] « {m} » : {j['count']} jeux")
            for d in j["results"]:
                O.append(f"   - {d['name'][:80]} | {(d.get('title') or '')[:90]} | {d.get('license_id')} | {len(d['resources'])} fichiers {sorted({str(x.get('format')) for x in d['resources']})[:5]}")
        except Exception as e:
            O.append(f"[{nom}] « {m} » : {err(e)}")
            if getattr(e, "code", 0) in (403, 429, 503):
                break
        time.sleep(2)
    return "\n".join(O)


def ue(pays, m):
    try:
        u = "https://data.europa.eu/api/hub/search/search?filter=dataset&limit=12&q=" + urllib.parse.quote(m) + "&facets=" + urllib.parse.quote(json.dumps({"country": [pays]}))
        r = json.loads(lire(u)[2])["result"]; O = [f"[UE {pays}] « {m} » : {r['count']}"]
        for d in r["results"]:
            t = d.get("title") or {}; D = d.get("distributions") or []
            O.append(f"   - {d['id'][:70]} | {str(next(iter(t.values()), ''))[:90]} | {len(D)} fichiers | " + str([(x.get('access_url') or [''])[0][:110] for x in D[:2]]))
        return "\n".join(O)
    except Exception as e:
        return f"[UE {pays}] « {m} » : {err(e)}"


def pg(nom, u, motif=r"(?i)\.(xlsx?|csv|zip|json|xml|ods|pdf)\b|shkarko|download|opendata|open-data"):
    O = [f"[{nom}] {u}"]
    try:
        try:
            r = lire(urllib.parse.urljoin(u, "/robots.txt"), 30, 20000)[2].decode("utf-8", "replace")
            O.append("   robots : " + (" / ".join(x.strip() for x in re.findall(r"(?im)^(?:user-agent|disallow|crawl-delay):.*$", r))[:260] if "<html" not in r.lower() else "page html"))
        except Exception as e:
            O.append("   robots : " + err(e))
        s, h, b = lire(u); ty = h.get("Content-Type", "")
        O.append(f"   {s} {ty} {h.get('Content-Length')} lus {len(b)}")
        if "html" in ty:
            p = b.decode("utf-8", "replace"); t = re.search(r"<title[^>]*>(.*?)</title>", p, re.S)
            O.append("   titre : " + (re.sub(r"\s+", " ", t[1])[:100] if t else "-"))
            L = list(dict.fromkeys((a[:140], re.sub(r"<[^>]+>|\s+", " ", x).strip()[:80]) for a, x in re.findall(r'<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', p, re.S) if re.search(motif, a)))
            O += [f"     {a} | {x}" for a, x in L[:30]]
            if not L:
                O.append("   scripts : " + str(re.findall(r'<script[^>]*src="([^"]+)"', p)[:6]))
        elif "json" in ty:
            j = json.loads(b); O.append("   json : " + (str(list(j)[:25]) if isinstance(j, dict) else f"liste {len(j)}, clés {list(j[0])[:25] if j and isinstance(j[0], dict) else type(j[0]).__name__ if j else '-'}"))
        else:
            O.append("   octets : " + b[:4].hex())
    except Exception as e:
        O.append("   " + err(e))
    return "\n".join(O)


def bases():
    import boto3, duckdb
    s3 = boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com", aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"], region_name="auto")
    for cc in "ro sk cz hu pl si hr rs ba mk al xk me bg md ge am az kz uz kg by lt tj mn tm".split():
        K = [(x["Key"].removeprefix("_state/europe/"), x["Size"]) for x in s3.list_objects_v2(Bucket="openfirm-site", Prefix=f"_state/europe/{cc}/").get("Contents", [])]
        print(cc, [(k, round(t / 1e6, 1)) for k, t in K if not k.endswith("stats.json")], flush=True)
        if any(k == f"{cc}/entreprises.parquet" for k, _ in K):
            s3.download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/b.parquet")
            c = duckdb.connect(); C = [x[0] for x in c.execute("DESCRIBE SELECT * FROM '/tmp/b.parquet'").fetchall()]
            print("   ", C, c.execute("SELECT count(*) FROM '/tmp/b.parquet'").fetchone(), c.execute("SELECT regexp_replace(CAST(numero AS VARCHAR), '[0-9]', '9', 'g') m, count(*) FROM '/tmp/b.parquet' GROUP BY 1 ORDER BY 2 DESC LIMIT 4").fetchall(), flush=True)
            if "individuelle" in C:
                print("    individuelle :", c.execute("SELECT CAST(individuelle AS VARCHAR), count(*) FROM '/tmp/b.parquet' GROUP BY 1").fetchall(), flush=True)


T = []
A = lambda *x: T.append(x)
if __name__ == "__main__":
    bases()
    A(ckan, "RO", "https://data.gov.ro/api/3/action", ["situatii financiare", "bilant agenti economici", "mari contribuabili"])
    A(ckan, "MD", "https://dataset.gov.md/api/3/action", ["situatii financiare", "contribuabili mari impozite achitate", "rapoarte financiare", "Serviciul Fiscal de Stat", "întreprinderi de stat indicatori"])
    A(ckan, "SI", "https://podatki.gov.si/api/3/action", ["letna poročila poslovni izid", "davek od dohodkov pravnih oseb", "AJPES", "FURS zavezanci"])
    A(ckan, "HR", "https://data.gov.hr/ckan/api/3/action", ["RGFI javna objava", "godišnji financijski izvještaji", "porez na dobit obveznici", "FINA"])
    A(ckan, "HR2", "https://data.gov.hr/api/3/action", ["RGFI"])
    A(ckan, "SK", "https://data.gov.sk/api/3/action", ["register uctovnych zavierok", "dan z prijmov pravnickych osob"])
    A(ckan, "MK", "https://data.gov.mk/api/3/action", ["годишни сметки", "даночни обврзници", "Централен регистар"])
    A(ckan, "XK", "https://opendata.rks-gov.net/api/3/action", ["tax", "business", "tatim"])
    A(ckan, "AL", "https://opendata.gov.al/api/3/action", ["tatim", "biznes"])
    A(ckan, "ME", "https://data.gov.me/api/3/action", ["finansijski iskazi", "porez"])
    A(ckan, "GE", "https://data.gov.ge/api/3/action", ["financial", "tax"])
    A(ckan, "BA", "https://opendata.ba/api/3/action", ["firme", "porez"])
    A(ckan, "AM", "https://data.opendata.am/api/3/action", ["tax", "հարկ", "taxpayers"])
    A(ckan, "KG", "https://data.gov.kg/api/3/action", ["налог", "предприятия финансовые"])
    for p, M in {"ro": ["situatii financiare", "bilant"], "sk": ["účtovná závierka", "daň z príjmov právnických osôb"], "cz": ["účetní závěrka", "daň z příjmů právnických osob"], "hr": ["RGFI financijski izvještaji"], "si": ["davek od dohodkov pravnih oseb", "letna poročila"], "bg": ["годишни финансови отчети", "корпоративен данък"], "hu": ["éves beszámoló vállalkozások", "adózók"], "pl": ["sprawozdania finansowe spółek", "CIT podatnicy"], "rs": ["finansijski izveštaji"], "lt": ["finansinė atskaitomybė balansas", "sumokėti mokesčiai"]}.items():
        for m in M:
            A(ue, p, m)
    for n, u in {
        "RO liste": "https://data.gov.ro/dataset?q=situatii+financiare", "RO mfinante": "https://mfinante.gov.ro/info-pj-selectie-dupa-nume", "RO anaf mari": "https://www.anaf.ro/anaf/internet/ANAF/asistenta_contribuabili/mari_contribuabili",
        "SK ruz": "https://www.registeruz.sk/cruz-public/api/uctovne-jednotky?zmenene-od=2026-12-20&max-zaznamov=5", "SK ruz doc": "https://www.registeruz.sk/cruz-public/home/api",
        "SK fs": "https://opendata.financnasprava.sk/", "SK fs2": "https://www.financnasprava.sk/sk/elektronicke-sluzby/verejne-sluzby/zoznamy/exporty-z-online-informacnych", "SK zip": "https://report.financnasprava.sk/ds_dppos.zip", "SK dphs": "https://report.financnasprava.sk/ds_dppo.zip", "SK zoznamy": "https://www.financnasprava.sk/sk/elektronicke-sluzby/verejne-sluzby/zoznamy",
        "CZ top100": "https://financnisprava.gov.cz/cs/dane/placeni-dani/ocenovani-poplatniku/2026/vybrane-pravnicke-osoby-seznam-top-100", "CZ ocen": "https://financnisprava.gov.cz/cs/dane/placeni-dani/ocenovani-poplatniku",
        "RS portal": "https://data.gov.rs/api/1/datasets/?q=finansijski&page_size=20", "RS apr": "https://data.gov.rs/api/1/datasets/?q=APR&page_size=20", "RS poreska": "https://data.gov.rs/api/1/datasets/?q=poreski&page_size=20", "RS bilten": "https://apr.gov.rs/registers/financial-statements/publications/financial-statements-annual-bulletin.1804.html",
        "HR rgfi": "https://data.gov.hr/ckan/en/dataset/e7e594f7-6b6a-48f7-9600-eadcff3ec85b/resource/e35c7574-b59b-47cf-b16f-391222fbce4d",
        "SI furs": "https://www.fu.gov.si/davki_in_druge_dajatve/podrocja/davek_od_dohodkov_pravnih_oseb_ddpo", "SI ajpes": "https://www.ajpes.si/Letna_porocila",
        "BG": "https://data.egov.bg/data?q=%D1%84%D0%B8%D0%BD%D0%B0%D0%BD%D1%81%D0%BE%D0%B2%D0%B8+%D0%BE%D1%82%D1%87%D0%B5%D1%82%D0%B8", "BG dp": "https://www.minfin.bg/bg/948",
        "GE": "https://reportal.ge/en", "GE about": "https://reportal.ge/en/page/portalis-shesaxeb",
        "AM": "https://www.petekamutner.am/Content.aspx?itn=tsTILists", "AM2": "https://www.petekamutner.am/tsTaxpayersLists.aspx", "AM3": "https://www.src.am/am/taxPayersInfo",
        "AZ": "https://www.taxes.gov.az/az/page/en-iri-vergi-odeyicileri", "AZ2": "https://opendata.az/", "KZ": "https://kgd.gov.kz/ru/content/perechen-krupnyh-nalogoplatelshchikov", "KZ2": "https://data.egov.kz/datasets/search?text=%D0%BD%D0%B0%D0%BB%D0%BE%D0%B3", "KZ dfo": "https://opi.dfo.kz/",
        "UZ": "https://gov.uz/oz/soliq/sections/soliq-qo-mitasining-ochiq-ma-lumotlari_", "UZ2": "https://gov.uz/oz/soliq/sections/soliq-qo-mitasi-vakolatidagi-ochiq-ma-lumotlar", "UZ3": "https://data.egov.uz/", "UZ4": "https://openinfo.uz/", "UZ5": "https://api.openinfo.uz/",
        "KG": "https://sti.gov.kg/", "KG2": "https://salyk.kg/", "BY": "https://nalog.gov.by/", "BY2": "https://data.gov.by/", "BY3": "https://epfr.gov.by/",
        "AL": "https://www.tatime.gov.al/", "XK": "https://www.atk-ks.org/", "ME": "https://taxis.poreskauprava.gov.me/", "ME2": "https://eprijava.tax.gov.me/TaxisPortal?lang=", "MK": "https://www.ujp.gov.mk/", "MK2": "https://www.crm.com.mk/mk/otvoreni-podatotsi",
        "BA RS": "https://www.apif.net/", "BA FIA": "https://www.fia.ba/", "BA PU": "https://www.pufbih.ba/", "HU": "https://e-beszamolo.im.gov.hu/", "HU nav": "https://nav.gov.hu/adatbazisok", "MD": "https://depozitar.statistica.md/", "MD2": "https://sfs.md/ro/informatii-publice", "MD3": "https://app.statistica.md/",
    }.items():
        A(pg, n, u)
    with concurrent.futures.ThreadPoolExecutor(12) as x:
        for r in x.map(lambda t: t[0](*t[1:]), T):
            print(r, flush=True)
