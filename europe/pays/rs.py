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
    tout = catalogue(R); import collections, io
    print("[rs] organismes", collections.Counter((d.get("organization") or {}).get("name") or "-" for d in tout).most_common(90))
    for d in tout:
        if not any(d["slug"].startswith(x) for x in SLUGS):
            continue
        print("[rsd]", d["slug"][:60], "| maj", str(d.get("last_modified"))[:10], "|", re.sub(r"\s+", " ", d.get("description") or "")[:200])
        for x in d["resources"][:14]:
            u = x["url"]; print("[rsd]   ", x.get("title", "")[:70], x.get("format"), x.get("filesize"), str(x.get("last_modified"))[:10], u[:170])
        if "api-za" in d["slug"]:
            continue   # APR : métadonnées du catalogue seulement
        for x in d["resources"][:3 if "nabavki" not in d["slug"] else 12]:
            f = str(x.get("format")).lower()
            if f not in ("csv", "xls", "xlsx", "zip", "json"):
                continue
            b, s = lire(R, x["url"], 80000000)
            if not b:
                print("[rsd]    ->", s); continue
            try:
                if f in ("xls", "xlsx") or b[:2] == b"PK" and f != "zip":
                    for n, t in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str).items():
                        i = int(t.head(15).notna().sum(axis=1).idxmax()) if len(t) else 0
                        print("[rsd]    ->", s[:30], n[:30], t.shape, "entête", i, [str(c)[:30] for c in t.iloc[i].tolist()][:40] if len(t) else "")
                elif f == "zip":
                    import zipfile
                    z = zipfile.ZipFile(io.BytesIO(b)); print("[rsd]    -> zip", [(i.filename, i.file_size) for i in z.infolist()][:12])
                    for i in z.infolist()[:3]:
                        with z.open(i) as g:
                            print("[rsd]       entête", g.readline()[:900].decode("utf-8", "replace"))
                else:
                    c = b.decode("utf-8", "replace"); print("[rsd]    ->", s[:40], c.count("\n"), "lignes ; entête", re.sub(r"[\r\n].*", "", c[:900], flags=re.S))
            except Exception as e:
                print("[rsd]    -> illisible", type(e).__name__, str(e)[:100])


def recolte(R):
    raise RuntimeError("rs : aucune source retenue")
