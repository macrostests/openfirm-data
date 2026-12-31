"""Hongrie : listes officielles d'entreprises (sondes)."""
import html as H, json, re, time, urllib.error, urllib.parse, urllib.request

MORTS = set()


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


def sonde(R):
    def tables(x, k=2):
        for t in re.findall(r"(?s)<table.*?</table>", x)[:6]:
            l = re.findall(r"(?s)<tr.*?</tr>", t)
            print(f"   tableau : {len(l)} lignes ; {[[txt(c)[:40] for c in re.findall(r'(?s)<th.*?</th>', y)] for y in l[:k]]} ; formes {[[re.sub('[^ ,.;:/()-]', lambda m: '9' if m.group().isdigit() else 'x', txt(c))[:45] for c in re.findall(r'(?s)<td.*?</td>', y)] for y in l[1:4]]}", flush=True)
    G = "https://www.govcenter.hu/uzlet/Public/Uzleteklista.aspx?onk_id="
    for i in (33, 500, 1, 2, 34, 100, 1000, 2500):
        b, h = voir(R, G + str(i)); x = (b or b"").decode("utf-8", "replace")
        if x:
            t = txt(x); print(f"   {i} : {t[-250:]!r}" if i in (33, 500) else f"   {i} : {len(x)}", flush=True); tables(x) if i in (33, 500) else None
    b, h = voir(R, "https://www.govcenter.hu/"); print("   ", liens((b or b"").decode("utf-8", "replace"), ".", 40), flush=True)
    C = "https://kereso-core.kozbeszerzes.hu"
    b, h = voir(R, C + "/lista/kozbeszerzes/"); x = (b or b"").decode("utf-8", "replace"); print("   ", re.sub(r"\d", "9", txt(x))[:300], liens(x, "[?]|oldal|page|export|csv|xls|json", 25), [re.sub(r"[^\W\d_]", "x", v) for v in re.findall(r"[0-9][0-9 .]* (?:db|tal.lat)[^<]{0,30}", x)][:5], flush=True); print("   comptes", re.findall(r"(?i)([0-9][0-9 .\xa0]{2,}) *(?:db|találat|szerződés)", txt(x))[:5]); tables(x)
    f = [a for a, _ in liens(x, "/adatlap|/reszlet|/kozbeszerzes/[0-9]|/szerzodes", 400)]; print("   fiches", len(f), [re.sub(r"\d", "9", a) for a in f[:3]], flush=True)
    if f:
        b, h = voir(R, urllib.parse.urljoin(C, f[0])); y = (b or b"").decode("utf-8", "replace"); print("   libellés", [txt(v)[:50] for v in re.findall(r"(?s)<(?:th|dt|label|strong|b|h[2-5])[^>]*>(.*?)</(?:th|dt|label|strong|b|h[2-5])>", y)][:70], flush=True)
    N = "https://nav.gov.hu"
    vus = set(); f = ["/ado/szja1_1/kimutatasok_elszamolasok/civil-szervezetek", "/kozadat/egyedi_kozzeteteli_lista", "/ado/szja1_1/felajanlasra-jogosultak"]
    while f and len(vus) < 14:
        u = f.pop(0); vus.add(u); b, h = voir(R, N + u); x = (b or b"").decode("utf-8", "replace")
        l = [a for a, _ in liens(x, "szja|civil|felaj|kozzeteteli_lista/", 300) if a.startswith("/") and "acpid" not in a and "lang=" not in a and re.search("civil|felaj|1_1-kal|szja_1", a)]
        print("   nav", u, [a for a in l if a not in vus][:14], flush=True); f += [a for a in l if a not in vus and a not in f and re.search("civil|informaciok", a) and "tajekoztat" not in a]
    b, h = voir(R, "https://www.mvh.allamkincstar.gov.hu/kozzeteteli-listak2"); x = (b or b"").decode("utf-8", "replace"); print("   mvh", re.findall(r'href="([^"]+)"[^>]*>[^<]*(?:<[^>]+>)*[^<]*Támogatási adatok', x)[:4], [re.sub(r"\s+", " ", x[m.start() - 400:m.start() + 30]) for m in re.finditer("Támogatási adatok", x)][:3], flush=True)
    for r_ in ("atlatszo/data", "k-monitor/procurement-explorer", "k-monitor/adatsprint", "ceumicrodata/pir_search"):
        b, h = voir(R, f"https://api.github.com/repos/{r_}"); d = json.loads(b) if b else {}
        b, h = voir(R, f"https://api.github.com/repos/{r_}/git/trees/{d.get('default_branch')}?recursive=1", 9000000)
        if b:
            t = sorted(json.loads(b)["tree"], key=lambda v: -(v.get("size") or 0)); print("   GH", r_, (d.get("license") or {}).get("spdx_id"), d.get("pushed_at"), len(t), [(v["path"][-90:], v.get("size")) for v in t[:25]], flush=True)
