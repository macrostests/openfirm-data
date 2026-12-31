"""Serbie : recherche d'une liste officielle ou libre d'entreprises (hors APR, qui refuse nos demandes)."""
import json, re, time, urllib.error, urllib.parse, urllib.request

ARRET = set()


def lire(R, u, m=3000000, entetes=None):
    """robots.txt d'abord, une demande par seconde au plus, arrêt du site au premier 403 ou 429."""
    h = urllib.parse.urlsplit(u).netloc
    if h in ARRET:
        return None, "site arrêté"
    if not R.permis(u):
        return None, "robots.txt : non"
    time.sleep(1.2)
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={**R.UA, **(entetes or {})}), timeout=90) as r:
            return r.read(m), f"{r.status} {r.headers.get('Content-Type')} {r.headers.get('Content-Length')}"
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            ARRET.add(h)
        return None, f"HTTP {e.code}"
    except Exception as e:
        return None, f"{type(e).__name__} {str(e)[:100]}"


MOTS = re.compile(r"прив?ред|privred|preduze|предузе|друштв|drustv|društv|компаниј|kompanij|регист|regist|рачун|racun|račun|дужни|dužni|duzni|обвезни|obvezni|ПДВ|PDV|набавк|nabavk|корисни|korisni|подстица|podstic|субвенц|subvenc|лиценц|licenc|дозвол|dozvol|оператор|operator|увозни|uvozni|извозни|izvozni|послодав|poslodav|апотек|apotek|објек|objek|удруже|udruž|понуђа|добављ|dobavlj", re.I)


SLUGS = ["podatsi-iz-oglasa-javnikh-nabavki-sa-portala-javni", "centralniregistar", "skup-podataka-privrednika-na-teritoriji-grada-kral", "evidentsija-operatora-javnikh-komunikatsionikh-mre",
         "registar-izdatikh-i-oduzetikh-dozvola-poshtanskim-", "izveshtaji-iz-jedinstvenog-informatsionog-sistema-", "periodichni-izveshtaj-o-broju-i-strukturi-organiza", "registar-povlashtshenikh-proizvodjacha-elektrichne",
         "registar-litsentsi-za-rad-geodetskikh-organizatsij", "drushtva-sa-statusom-sotsijalnog-preduzetnishtva", "spisak-preduzetsha-za-profesionalnu-rekhabilitatsi", "izvod-iz-registra-pravnikh-litsa-koja-obavljaju-po",
         "covid-19-registar-maloprodajnikh-objekata-za-osobe", "dodela-bespovratnih-sredstava-za-podrsku-razvoju-p", "api-za-registar-privrednikh-drushtava"]


def catalogue(R):
    tout = []
    for p in range(1, 80):
        b, s = lire(R, f"https://data.gov.rs/api/1/datasets/?page_size=100&page={p}", 60000000)
        if not b:
            raise RuntimeError(f"catalogue data.gov.rs : page {p}, {s}")
        j = json.loads(b); tout += j["data"]
        if not j.get("next_page"):
            return tout


def sonde(R):
    import collections, io
    print("[rs] base d'avant", {k: v for k, v in (R.r2_json("rs/stats.json") or {}).items() if k in ("total", "actives", "source", "licence", "registre", "partiel", "note")})
    for h in ("https://jnportal.ujn.gov.rs", "https://portal.ujn.gov.rs", "https://registar.ratel.rs", "https://www.rfzo.rs", "https://www.purs.gov.rs", "https://www.belex.rs", "https://data.opensanctions.org", "https://zenodo.org", "https://data.sepa.gov.rs", "https://data.poverenik.rs", "https://www.alims.gov.rs", "https://www.akm.gov.rs", "https://www.carina.rs"):
        time.sleep(1)   # le fichier de règles lui-même : interdit, ou illisible ?
        try:
            with urllib.request.urlopen(urllib.request.Request(h + "/robots.txt", headers=R.UA), timeout=60) as r:
                print("[rs] règles", h, r.status, r.headers.get("Content-Type"), re.sub(r"\s+", " ", r.read(20000).decode("utf-8", "replace"))[:300])
        except Exception as e:
            print("[rs] règles", h, type(e).__name__, str(e)[:120])
    for u in ("https://data.poverenik.rs/api/3/action/package_search?rows=200", "https://data.poverenik.rs/dataset", "https://www.akm.gov.rs/", "https://www.alims.gov.rs/", "https://www.carina.rs/", "https://data.sepa.gov.rs/", "https://www.poverenik.rs/en/catalogue-of-bodies.html"):
        b, s = lire(R, u, 20000000); c = (b or b"").decode("utf-8", "replace")
        if "package_search" in u and b:
            for d in json.loads(c)["result"]["results"]:
                print("[rsp]", d["title"][:90], d.get("license_title"), [(x.get("name", "")[:40], x.get("format"), x.get("size"), x["url"][:200]) for x in d["resources"]][:6])
        else:
            print("[rs]", u, s, [l[:120] for l in dict.fromkeys(re.findall(r'href="([^"]+)"', c)) if re.search(r"csv|xls|zip|json|open|otvoren|registar|regist|evidenc|spisak|dataset/|ovlasc", l, re.I)][:30])
    q = "SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE { ?s wdt:P17 wd:Q403 ; wdt:P31/wdt:P279* wd:Q4830453 }"
    b, s = lire(R, "https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(q)); print("[rs] wikidata", s, re.findall(r'"value" *: *"(\d+)"', (b or b"").decode()))
    COL = re.compile(r"мат\w*\.? *бр|mat\w*\.? *br|maticni|\bМБ\b|\bMB\b|ПИБ|PIB|послов\w* *(име|назив)|poslov\w* *(ime|naziv)|назив *(фирме|предузе|привред|правн)|naziv *(firme|preduze|privred|pravn)", re.I)
    n = 0; t0 = time.time()
    for d in catalogue(R):
        o = (d.get("organization") or {}).get("name") or "-"
        if re.search(r"статистик|јавно здравље|одрживог|привредне регистре", o) or any(d["slug"].startswith(x) for x in SLUGS):
            continue
        vus = 0
        for x in sorted(d["resources"], key=lambda x: str(x.get("last_modified")), reverse=True):
            f = str(x.get("format")).lower(); u = x["url"]
            if f not in ("csv", "xls", "xlsx", "ods") or not u.startswith("https://data.gov.rs/s/") or (x.get("filesize") or 0) > 15000000 or vus >= 8 or time.time() - t0 > 3000:
                continue
            vus += 1; n += 1; b, s = lire(R, u, 15000000)
            if not b:
                continue
            try:
                if f == "csv":
                    F = {"csv": R.pd.DataFrame([l.split(";" if l.count(";") > l.count(",") else ",") for l in b[:60000].decode("utf-8", "replace").splitlines()[:12]])}; lg = b.count(b"\n")
                else:
                    F = R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str, engine="odf" if f == "ods" else None); lg = 0
                for k, t in F.items():
                    for i in range(min(10, len(t))):
                        l = [str(c) for c in t.iloc[i].tolist() if isinstance(c, str)]
                        if len(l) > 2 and any(COL.search(c) and len(c) < 60 for c in l):
                            print("[rsk]", o[:30], "|", d["slug"][:60], "|", x.get("title", "")[:40], f, str(x.get("last_modified"))[:10], "|", k[:20], lg or len(t), "l. |", i, [c[:22] for c in l][:22]); break
            except Exception as e:
                print("[rsk] illisible", d["slug"][:50], f, type(e).__name__, str(e)[:60])
    print("[rs] fichiers examinés", n, f"{time.time() - t0:.0f}s")


def recolte(R):
    raise RuntimeError("rs : aucune source retenue")
