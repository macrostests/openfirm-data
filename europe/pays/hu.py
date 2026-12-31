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


def voirc(R, u, n=6000000):
    """Page d'un serveur dont la chaîne de certificats est incomplète (certificat vérifié avec l'intermédiaire publié par l'autorité)."""
    hote = urllib.parse.urlsplit(u).hostname
    if hote in MORTS:
        return None, {}
    time.sleep(1.5)
    try:
        if not R.permis_chaine(u):
            print(f"[hu] {u[:120]} : robots.txt interdit ou illisible", flush=True); return None, {}
        with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=90, context=R.contexte_chaine(hote)) as r:
            b = r.read(n); print(f"[hu] {r.status} {len(b)} {r.headers.get('Content-Type')} {r.geturl()[:150]}", flush=True); return b, dict(r.headers)
    except urllib.error.HTTPError as e:
        print(f"[hu] {u[:140]} : HTTP {e.code}", flush=True)
        if e.code in (403, 429):
            MORTS.add(hote)
    except Exception as e:
        print(f"[hu] {u[:140]} : {type(e).__name__} {str(e)[:120]}", flush=True)
    return None, {}


def sonde(R):
    for u in ("https://cegkozlony.hu/", "https://www.cegkozlony.hu/", "https://kozpenzpalyazat.gov.hu/"):
        b, h = voirc(R, u); x = (b or b"").decode("utf-8", "replace")
        if x:
            print(f"   captcha={'captcha' in x.lower()} ; {txt(x)[:700]!r} ; {liens(x, '.', 40)} ; cadres {re.findall(r'<(?:iframe|form|script)[^>]*(?:src|action)=.([^ >]+)', x)[:15]}", flush=True)
    for u in ("https://www.e-cegjegyzek.hu/?cegkozlony", "https://www.kozbeszerzes.hu/adatbazisok/core-publikus-kereso/", "https://www.kozbeszerzes.hu/adatbazisok/kozbeszerzesi-adatbazis/", "https://www.mvh.allamkincstar.gov.hu/kozzeteteli-listak2",
              "https://ohp-20.asp.lgov.hu/nyitolap", "https://ohp-20.asp.lgov.hu/nyilvantartasok", "https://ohp.asp.lgov.hu/nyilvantartasok"):
        b, h = voir(R, u); x = (b or b"").decode("utf-8", "replace")
        if x:
            t = txt(x); i = t.rfind("Támogatási adatok"); print(f"   captcha={'captcha' in x.lower()} ; {t[:300]!r} ... {t[-500:]!r} ; {liens(x, 't.mogat.si adat|keres|core|k.zl.ny|lgov|nyilv', 40)} ; cadres {re.findall(r'<(?:iframe|form|script)[^>]*(?:src|action)=.([^ >]+)', x)[:15]}", flush=True)
    for i in ("100ea8c4-e5d4-46e3-937d-56b859e9f873", "9e02474c-fbce-487d-8602-3558e13be5a3", "c5e6a2ec-c341-4637-a8ae-49fc17516817", "7fcc5683-a51b-456b-8a64-13536f172fd8", "97e0e6b0-2fc6-4c53-9051-1d0f6a7f097a", "f03231a4-4fce-4097-8271-8f52f711d74f"):
        b, h = voir(R, f"https://data.europa.eu/api/hub/search/datasets/{i}")
        if b:
            d = json.loads(b)["result"]; print("   ", d.get("title"), str(d.get("description"))[:300], d.get("modified"), [(x.get("access_url"), x.get("download_url"), (x.get("format") or {}).get("id"), (x.get("license") or {}).get("id")) for x in d.get("distributions") or []][:6], flush=True)
    b, h = voir(R, "https://nav.gov.hu/ado/szja1_1/kimutatasok_elszamolasok/civil-szervezetek/egyszaz_kiut_index"); x = (b or b"").decode("utf-8", "replace")
    print("   civil", [l for l in liens(x, "szja1_1", 80) if "civil" in l[0]], flush=True); t = txt(x); i = t.rfind("Kiutalásban részesült"); print("   ", t[i:i + 900], flush=True)
    b, h = voir(R, "https://raw.githubusercontent.com/ceumicrodata/regi.kozbeszerzes.hu/master/README.md"); print("   GH", (b or b"")[:1500].decode("utf-8", "replace"), flush=True)
    b, h = voir(R, "https://api.github.com/repos/ceumicrodata/regi.kozbeszerzes.hu/contents/"); print("   GH", [(x["name"], x["size"], x["type"]) for x in json.loads(b)][:30] if b else None, flush=True)
    for q in ("user:ceumicrodata", "user:k-monitor", "user:atlatszo"):
        b, h = voir(R, "https://api.github.com/search/repositories?per_page=100&q=" + urllib.parse.quote(q), pause=7)
        print("   GH", q, [(d["name"], (d["description"] or "")[:60], d["size"]) for d in json.loads(b)["items"]] if b else None, flush=True)
