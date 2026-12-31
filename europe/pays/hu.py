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
    F = r"[.](zip|csv|xlsx?|txt|xml|ods|pdf|docx?)\b|/download|/documents/|file/|pfile"
    for h in ("hvd.gov.hu", "adatportal.gov.hu", "opendata.hu", "www.palyazat.gov.hu", "ekr.gov.hu", "kivreg.mkik.hu", "kozpenzpalyazat.gov.hu", "web.okir.hu", "cegkozlony.hu", "www.cegkozlony.hu", "civil.info.hu", "zenodo.org", "kfkip.mkik.hu", "www.e-cegjegyzek.hu", "archive.palyazat.gov.hu", "ginapp.fair.gov.hu", "www.szechenyiterv.gov.hu"):
        time.sleep(0.5)
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://{h}/robots.txt", headers=R.UA), timeout=30) as r:
                print(f"[robots] {h} {r.status} {r.headers.get('Content-Type')} {r.read(500)!r}", flush=True)
        except Exception as e:
            print(f"[robots] {h} {type(e).__name__} {str(e)[:120]}", flush=True)
    N = "https://nav.gov.hu/"
    for u in (N + "adatbazisok/jovedekei_engedelyesek_1417768231425", N + "ado/szja1_1/felajanlasra-jogosultak/regisztralt_civil", N + "ado/szja1_1/kimutatasok_elszamolasok/civil-szervezetek/egyszaz_kiut_index", N + "adatbazisok/adoslista/archiv_listak", N + "adatbazisok/bejelentkezesi_kotelezettseget_elmulaszto_adozok", N + "adatbazisok/reklamado_nyilvantartas", N + "adatbazisok/afad-tv.-szerinti-bizonytalan-es-megbizhatatlan-adatszolgaltatok",
              "https://www.mvh.allamkincstar.gov.hu/kozzeteteli-listak2", "https://www.kozbeszerzes.hu/adatbazisok/", "https://portal.nebih.gov.hu/adatbazisok-elelmiszer", "https://portal.nebih.gov.hu/adatbazis-egyeb", "https://www.allamkincstar.gov.hu/Koltsegvetes/Torzskonyvi_nyilvantartas/ktorzs"):
        b, h = voir(R, u); x = (b or b"").decode("utf-8", "replace")
        if x:
            t = txt(x); k = t.rfind("Részletek"); print(f"   fichiers {liens(x, F, 30)}\n   liens {[l for l in liens(x, 'list|adatb|keres|jegyz|ny.lv', 400) if 'nav.gov' not in u][:60]}\n   cadres {re.findall(r'<(?:iframe|form)[^>]*(?:src|action)=.([^ >]+)', x)[:8]} ; texte {t[len(t)//2:len(t)//2+500]!r}", flush=True)
    vus = {}
    for p in range(0, 60):
        b, h = voir(R, f"https://data.europa.eu/api/hub/search/search?filter=dataset&limit=100&page={p}&includes=id,title,catalog.id,distributions.format.id&facets=" + urllib.parse.quote('{"country":["hu"]}'), 9000000, 0.6)
        if not b:
            break
        r = json.loads(b)["result"]; print("   total", r["count"]) if not p else None
        for d in r["results"]:
            vus[d["id"]] = ((d.get("title") or {}).get("hu") or next(iter((d.get("title") or {"": ""}).values())), (d.get("catalog") or {}).get("id"))
        if len(r["results"]) < 100:
            break
    import collections
    print("   catalogues", collections.Counter(v[1] for v in vus.values()).most_common(10), flush=True)
    c = [(i[:40], t[:80]) for i, (t, _) in vus.items() if re.search(r"n.vjegyz|nyilv.ntart|jegyz.k|list.ja|c.gek|c.gjegy|enged.lyes|szolg.ltat.k|v.llalkoz.k|t.rsas.gok|kedvezm|t.mogat|szerz.d.s|register|adataalany|partner", t, re.I) and not re.search("%", t)]
    for k in range(0, min(len(c), 300), 8):
        print("   ", c[k:k + 8], flush=True)
    b, h = voir(R, "https://api.github.com/repos/ceumicrodata/regi.kozbeszerzes.hu/git/trees/master?recursive=1")
    if b:
        t = json.loads(b)["tree"]; print("   GH", len(t), [(x["path"][:60], x.get("size")) for x in t[:15]], flush=True)
    for q in ("user:ceumicrodata", "user:k-monitor", "user:atlatszo", "user:crcb"):
        b, h = voir(R, "https://api.github.com/search/repositories?per_page=100&q=" + urllib.parse.quote(q), pause=7)
        print("   GH", q, [(d["name"], (d["description"] or "")[:60], d["size"]) for d in json.loads(b)["items"]] if b else None, flush=True)
