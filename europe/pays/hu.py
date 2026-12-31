"""Hongrie : listes officielles d'entreprises (sondes)."""
import html as H, json, re, time, urllib.error, urllib.parse, urllib.request

MORTS = set()


def voir(R, u, n=3000000, pause=1.5, tete=False):
    hote = urllib.parse.urlsplit(u).netloc
    if hote in MORTS:
        return None, {}
    time.sleep(pause)
    if not R.permis(u):
        print(f"[hu] {u[:140]} : robots.txt interdit ou illisible", flush=True); return None, {}
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=60) as r:
            b = r.read(n); h = dict(r.headers); print(f"[hu] {r.status} {len(b)} {h.get('Content-Type')} cl={h.get('Content-Length')} {r.geturl()[:150]}", flush=True); return b, h
    except urllib.error.HTTPError as e:
        print(f"[hu] {u[:140]} : HTTP {e.code}", flush=True)
        if e.code in (403, 429):
            MORTS.add(hote)
    except Exception as e:
        print(f"[hu] {u[:140]} : {type(e).__name__} {str(e)[:100]}", flush=True)
    return None, {}


def txt(c):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()


def liens(x, rx, k=40):
    return sorted(set((H.unescape(a)[:170], txt(t)[:60]) for a, t in re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', x) if re.search(rx, a + " " + txt(t), re.I)))[:k]


def sonde(R):
    F = r"[.](zip|csv|xlsx?|txt|xml|pdf|ods)\b|letolt|download|export"
    N = "https://nav.gov.hu/"
    for u in (N + "adatbazisok/adoslista/vegrehajtas_alattiak", N + "adatbazisok/adoslista/archiv_listak", N + "adatbazisok/felfuggeszt/felfuggeszttorolt", N + "adatbazisok/felfugg_adoszam_1200482076267",
              N + "adatbazisok/megbizhato_adozok", N + "adatbazisok/adatbleker/afaalanyok", N + "adatbazisok/adatbleker/egyebszerv", N + "adatbazisok/jovedekei_engedelyesek_1417768231425", N + "adatbazisok/adatbleker/minositett_adozok",
              N + "ado/szja1_1/felajanlasra-jogosultak/regisztralt_civil", N + "ado/szja1_1/kimutatasok_elszamolasok/civil-szervezetek/egyszaz_kiut_index", N + "adatbazisok/bejelentkezesi_kotelezettseget_elmulaszto_adozok",
              "https://hvd.gov.hu/", "https://kozadat.hu/", "https://adatportal.gov.hu/", "https://opendata.hu/", "https://www.palyazat.gov.hu/", "https://www.palyazat.gov.hu/tamogatott-projektek", "https://kohesio.ec.europa.eu/hu/adatok",
              "https://ekr.gov.hu/", "https://www.kozbeszerzes.hu/", "https://birosag.hu/civil-szervezetek-nevjegyzeke", "https://www.mvh.allamkincstar.gov.hu/", "https://www.allamkincstar.gov.hu/", "https://kivreg.mkik.hu/", "https://mkik.hu/",
              "https://kozpenzpalyazat.gov.hu/", "https://portal.nebih.gov.hu/", "https://web.okir.hu/", "https://cegkozlony.hu/", "https://civil.info.hu/", "https://intezet.nti.hu/", "https://www.ksh.hu/gszr", "https://www.ksh.hu/regiszterek"):
        b, h = voir(R, u); x = (b or b"").decode("utf-8", "replace")
        if x:
            print(f"   captcha={'captcha' in x.lower()} ; {txt(x)[:200]!r} ; {liens(x, F + '|adatb|nyilvantart|kereso|kedvezm|lista|jegyzek', 25)}", flush=True)
    for q in ("hungarian companies", "hungary company", "magyar cegek", "hungary firms", "hungarian company registry"):
        b, h = voir(R, "https://huggingface.co/api/datasets?limit=20&search=" + urllib.parse.quote(q))
        print("   HF", [d["id"] for d in json.loads(b)] if b else None, flush=True)
    for q in ("hungarian companies", "magyar cégek", "cégjegyzék", "adószám cég", "agrártámogatás", "hungary company data", "közbeszerzés"):
        b, h = voir(R, "https://api.github.com/search/repositories?per_page=15&q=" + urllib.parse.quote(q), pause=7)
        print("   GH", [(d["full_name"], (d["description"] or "")[:70], d["size"], (d["license"] or {}).get("spdx_id")) for d in json.loads(b)["items"]] if b else None, flush=True)
    for q in ("hungarian companies", "hungary firm-level", "hungary procurement", "magyar cégek"):
        b, h = voir(R, "https://zenodo.org/api/records?size=10&type=dataset&q=" + urllib.parse.quote(q))
        print("   ZEN", [(d["id"], d["metadata"]["title"][:80], (d["metadata"].get("license") or {}).get("id")) for d in json.loads(b)["hits"]["hits"]] if b else None, flush=True)
    for q in ("cég", "company register", "vállalkozások", "kedvezményezett", "nyilvántartás", "engedély"):
        b, h = voir(R, "https://data.europa.eu/api/hub/search/search?filter=dataset&limit=25&facets=" + urllib.parse.quote('{"country":["hu"]}') + "&q=" + urllib.parse.quote(q))
        if b:
            r = json.loads(b)["result"]; print("   EU", q, r["count"], [(next(iter((d.get("title") or {"": ""}).values()))[:70], d["id"][:60]) for d in r["results"]], flush=True)
