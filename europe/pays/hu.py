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
    B = "https://cegportal.im.gov.hu"
    b, h = voirc(R, B + "/frontend/cegkozlony"); x = (b or b"").decode("utf-8", "replace"); js = ""
    for f in re.findall(r'(?:src|href)="([^"]+[.]js)"', x):
        b, h = voirc(R, urllib.parse.urljoin(B + "/frontend/", f)); y = (b or b"").decode("utf-8", "replace"); js += y
        print(f"   {f} {len(y)} captcha={len(re.findall('(?i)captcha|turnstile', y))} morceaux {len(set(re.findall(r'chunk-[A-Z0-9]+[.]js', y)))}", flush=True)
    print("   adresses", sorted(set(re.findall(r'["`\'](/?(?:api|backend|rest|public|cegkozlony|common)[A-Za-z0-9_/.?=&{}$-]{2,90})["`\']', js)))[:120], flush=True)
    for m in list(re.finditer(r"(?i)captcha", js))[:6]:
        print("   captcha :", js[max(0, m.start() - 150):m.start() + 200].replace("\n", " "), flush=True)
    vu = []; p, n, g = R._chrome()
    g.on("request", lambda r: r.resource_type in ("xhr", "fetch", "document") and vu.append(f"{r.method} {r.url[:200]} {str(r.post_data)[:300] if r.post_data else ''}"))
    def note(r):
        if r.request.resource_type in ("xhr", "fetch"):
            try:
                t = r.text(); vu.append(f"  -> {r.status} {r.url[:120]} {r.headers.get('content-type')} {len(t)} : {R.forme_json(json.loads(t))[:900] if t[:1] in '[{' else ''}")
            except Exception:
                pass
    g.on("response", note)
    def pages(u, chaine=False):
        if not (R.permis_chaine(u) if chaine else R.permis(u)):
            print(f"[hu] {u} robots.txt interdit ou illisible", flush=True); return
        vu.clear(); time.sleep(2)
        try:
            r = g.goto(u, wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(9000); c = g.content(); t = txt(c)
            print(f"[hu] {u} : {r.status if r else None} {g.url[:120]} {len(c)} ; captcha={re.findall('(?i)recaptcha|hcaptcha|turnstile|captcha', c)[:3]} ; {t[:900]!r}\n   {liens(c, '.', 40)}\n   champs {g.evaluate('()=>[...document.querySelectorAll(`input,select,button`)].map(e=>[e.tagName,e.name||e.id,e.type,(e.textContent||``).trim().slice(0,30)]).slice(0,50)')}\n   appels", flush=True); print("\n".join("   " + v for v in vu[:25]), flush=True)
        except Exception as e:
            print(f"[hu] {u} : {type(e).__name__} {str(e)[:200]}", flush=True)
    pages(B + "/frontend/cegkozlony", True)
    pages("https://oknyir.kh.gov.hu/Kereses/Uzlet"); pages("https://oknyir.kh.gov.hu/Kereses/Kereskedo")
    pages("https://www.govcenter.hu/uzlet/Public/Uzleteklista.aspx?onk_id=33")
    pages("https://kereso-core.kozbeszerzes.hu/")
    n.close(); p.stop()
    for u in ("https://oknyir.kh.gov.hu/Kereses/Uzlet", "https://www.govcenter.hu/uzlet/Public/Uzleteklista.aspx?onk_id=33"):
        q = urllib.parse.urlsplit(u).netloc
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://{q}/robots.txt", headers=R.UA), timeout=30) as r:
                print(q, r.status, r.read(400), flush=True)
        except Exception as e:
            print(q, type(e).__name__, str(e)[:120], flush=True)
