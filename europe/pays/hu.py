"""Hongrie : listes officielles d'entreprises (sondes)."""
import html as H, json, re, time, urllib.error, urllib.parse, urllib.request

MORTS = set()
BLOQUE = {}


def permis(R, u, regles={}):
    """Comme R.permis, mais lit aussi un robots.txt qui commence par une marque d'ordre des octets (sinon sa première règle est perdue)."""
    import urllib.robotparser
    if not R.permis(u):
        return False
    q = urllib.parse.urlsplit(u); b = f"{q.scheme}://{q.netloc}"
    if b not in regles:
        r = urllib.robotparser.RobotFileParser()
        try:
            time.sleep(1)
            with urllib.request.urlopen(urllib.request.Request(b + "/robots.txt", headers=R.UA), timeout=60) as x:
                t = "" if "html" in (x.headers.get("Content-Type") or "") else x.read(200000).decode("utf-8-sig", "replace")
        except urllib.error.HTTPError as e:
            t = "" if 400 <= e.code < 500 else "User-agent: *\nDisallow: /"
        except Exception:
            t = "User-agent: *\nDisallow: /"
        r.parse(t.splitlines()); r.modified(); regles[b] = r; print(f"[robots] {b} {t[:200]!r}", flush=True)
        BLOQUE[b] = [l for l in re.findall(r"(?im)^\s*disallow:\s*(/?\*.*|/\*.*)$", t)]
    if any(l.strip() in ("/*", "*") for l in BLOQUE.get(b, [])):   # « /* » = tout le site (forme que robotparser ne comprend pas)
        return False
    return regles[b].can_fetch(R.UA["User-Agent"], u)


def voir(R, u, n=3000000, pause=1.5, tete=False):
    hote = urllib.parse.urlsplit(u).netloc
    if hote in MORTS:
        return None, {}
    time.sleep(pause)
    if not permis(R, u):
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


def cellules(l):
    return [txt(c) for c in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", l)]


def forme(v):
    return re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(v)))[:45]


def sonde(R):
    import io
    G = "https://www.govcenter.hu/uzlet/Public/Uzleteklista.aspx?onk_id="
    b, h = voir(R, G + "33"); x = b.decode("utf-8", "replace"); t = re.findall(r"(?s)<table.*?</table>", x)[1]; L = re.findall(r"(?s)<tr.*?</tr>", t)
    print("   entêtes", cellules(L[0]), cellules(L[1]), flush=True); [print("   ", [forme(c) for c in cellules(l)], flush=True) for l in L[2:7]]
    print("   listes", re.findall(r'(?s)<select[^>]*(?:aktiv|darab)[^>]*>.*?</select>', x), re.findall(r"<input[^>]*(?:submit|button)[^>]*>", x)[:4], flush=True); print("   haut", [forme(v) if 0 else v for v in re.findall(r"(?i)[^<>]{0,60}(?:tal.lat|els. 200|darab)[^<>]{0,60}", x)][:6], flush=True)
    c = {k: H.unescape(v) for k, v in re.findall(r'<input type="hidden" name="([^"]+)"[^>]*value="([^"]*)"', x)}
    n = lambda s_: next(iter(re.findall(r'<(?:select|input)[^>]*name="([^"]*' + s_ + r')"', x)), None)
    o = re.search(r'(?s)<select[^>]*szurdarabDDL.*?</select>', x); v = re.findall(r'value="([^"]*)"[^>]*>([^<]*)', o.group(0)) if o else []; print("   options", v, flush=True)
    d = {**c, n("szurnevText"): "", n("szurcimText"): "", n("szuruzemeltetoText"): "", n("szuraktivDDL"): (re.findall(r'(?s)<select[^>]*szuraktivDDL.*?value="([^"]*)"', x) or [""])[0], n("szurtermekDDL"): (re.findall(r'(?s)<select[^>]*szurtermekDDL.*?value="([^"]*)"', x) or [""])[0], n("SzuresBtn"): (re.findall(r'<input[^>]*SzuresBtn[^>]*value="([^"]*)"', x) or [""])[0]}
    for val, lib in v[:3]:
        try:
            time.sleep(2); y = urllib.request.urlopen(urllib.request.Request(G + "33", data=urllib.parse.urlencode({**d, n("szurdarabDDL"): val}).encode(), headers=R.UA), timeout=120).read().decode("utf-8", "replace")
            q = re.findall(r"(?s)<table.*?</table>", y); print("   envoi", lib, len(y), [len(re.findall("<tr", z)) for z in q], flush=True)
        except Exception as e:
            print("   envoi", lib, type(e).__name__, str(e)[:100], flush=True)
    r = {}
    for i in list(range(3, 33)) + [40, 60, 80, 150, 200, 250, 300, 350, 400, 450, 550, 600, 700, 800, 900, 1100, 1500, 2000, 3000, 3100]:
        try:
            time.sleep(1); y = urllib.request.urlopen(urllib.request.Request(G + str(i), headers=R.UA), timeout=60).read().decode("utf-8", "replace"); r[i] = len(re.findall("<tr", y)) - 8
        except Exception as e:
            r[i] = type(e).__name__ + str(getattr(e, "code", ""))
    print("   lignes par onk_id", r, flush=True)
    N = "https://nav.gov.hu/pfile/file?path=/ado/szja1_1/kimutatasok_elszamolasok/civil-szervezetek/"
    b, h = voir(R, N + "egyszaz_kiut_2026/Szja_1-os_felajanlasban_reszesult_regisztralt_civil_kedvezmenyezettek_2026.xlsx", 30000000)
    if b:
        d = R.pd.read_excel(io.BytesIO(b), header=None, dtype=str); print("   civil", d.shape, [[str(v)[:60] for v in l] for l in d.head(4).values.tolist()][:3], [forme(v) for v in d.iloc[len(d) // 2]], flush=True)
    for f in ("eu-kereso/eu.csv", "CartoDB/EU_2007_2013_tamogatas.csv"):
        b, h = voir(R, "https://raw.githubusercontent.com/atlatszo/data/master/" + f, 60000000)
        if b:
            l = b.decode("utf-8", "replace").splitlines(); print("   ", f, len(l), l[0][:500], "|", [forme(v) for v in re.split("[,;\t]", l[5])][:25], flush=True)
    for u in ("https://nav.gov.hu/adatbazisok/jovedekei_engedelyesek_1417768231425", "https://nav.gov.hu/adatbazisok/bejelentkezesi_kotelezettseget_elmulaszto_adozok", "https://nav.gov.hu/adatbazisok/adoslista/archiv_listak"):
        b, h = voir(R, u); x = (b or b"").decode("utf-8", "replace"); print("   scripts", [v for v in re.findall(r"""["'](https?://[^"' ]+|/[a-z][^"' ]{5,120})["']""", x) if re.search("(?i)adatb|csv|zip|xls|leker|kozzetetel|jovedek", v) and not v.startswith("/adatbazisok")][:20], len(re.findall("<table", x)), flush=True)
    b, h = voir(R, "https://www.enhat.mekh.hu/s/Nagyvallalati_regisztraciok_2021_20220215.xlsx", 9000000)
    if b:
        d = R.pd.read_excel(io.BytesIO(b), header=None, dtype=str); print("   mekh", d.shape, [[str(v)[:40] for v in l] for l in d.head(2).values.tolist()], flush=True)
