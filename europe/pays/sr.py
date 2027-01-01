"""Suriname : listes officielles publiées de sociétés."""
import re, html, urllib.parse


def lire(R, P, u, **k):
    try:
        c, e, b = P.lire(u, **k); print(f"[sr] {c} {len(b)} {e.get('Content-Type')} {u[:170]}", flush=True)
        return c, b
    except R.Refus as x:
        print(f"[sr] REFUS {x} {u[:120]}", flush=True)
    except Exception as x:
        print(f"[sr] {type(x).__name__} {str(x)[:110]} {u[:120]}", flush=True)
    return 0, b""


def pdf(b):
    import subprocess, sys
    try:
        import pymupdf
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pymupdf"], check=True); import pymupdf
    return pymupdf.open(stream=b, filetype="pdf")


def liens(u, b):
    return [(urllib.parse.urljoin(u, html.unescape(l)), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()) for l, t in re.findall(r'(?s)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', b.decode("utf8", "replace"))]


H = "register.belastingdienst.sr"; U = f"https://{H}/REG/btw-register/btw"


def chaine(R):   # le serveur n'envoie pas son certificat intermédiaire : il est pris à l'adresse écrite dans le certificat, la vérification reste entière
    import urllib.request
    ctx = R.contexte_chaine(H); o = urllib.request.urlopen

    def f(q, *a, **k):
        u = q if isinstance(q, str) else q.full_url
        if urllib.parse.urlsplit(u).netloc == H:
            k["context"] = ctx
        return o(q, *a, **k)
    urllib.request.urlopen = f


def navigateur(R, P, vu, rep):   # les demandes de la page passent par la connexion vérifiée et par la lecture polie
    p, n, g = R._chrome()

    def servir(route):
        r = route.request
        if urllib.parse.urlsplit(r.url).netloc != H or re.search(r"\.(woff2?|ttf|eot|png|jpg|webp|svg)(\?|$)", r.url):
            return route.abort()
        h = {k: v for k, v in r.headers.items() if k.lower() in ("accept", "content-type", "x-requested-with", "cookie") or k.lower().startswith("x-")}
        try:
            c, e, b = P.lire(r.url, data=r.post_data_buffer, entetes=h)
        except R.Refus as x:
            print("REFUS", x); return route.abort()
        if r.resource_type in ("xhr", "fetch"):
            vu.append((r.method, r.url, r.post_data, h)); rep.append((c, e.get("Content-Type"), b))
        route.fulfill(status=c, headers={k: v for k, v in e.items() if k.lower() in ("content-type", "set-cookie") or k.lower().startswith("x-")}, body=b)
    g.route("**/*", servir)
    return p, n, g


def sonde(R):
    chaine(R); P = R.Poli(); vu = []; rep = []; p, n, g = navigateur(R, P, vu, rep)

    def etat(t):
        i = g.locator("input:visible, select:visible, button:visible, a:visible"); print("##", t, g.url, "| tr", g.locator("tr").count(), "| champs", [(i.nth(k).evaluate("e => e.tagName + ' ' + (e.id || e.name || '')"), (i.nth(k).get_attribute("placeholder") or i.nth(k).inner_text() or "")[:40]) for k in range(min(40, i.count()))])
        print("texte", re.sub(r"\s+", " ", g.inner_text("body"))[:1000])
        while vu:
            m, u, d, h = vu.pop(0); c, ct, b = rep.pop(0); print("  >", m, u[:250], str(d)[:500], {k: v[:60] for k, v in h.items()}); print("  <", c, ct, len(b), b[:1100] if b'dynamicschema' not in b[:900] else b'...' + b[-3500:])
    try:
        g.goto(U, wait_until="domcontentloaded", timeout=120000); g.wait_for_timeout(25000); vu.clear(); rep.clear()
        for champ, v in (("Belastingplichtige", "bouw"), ("Belastingplichtige", "a"), ("Belastingplichtige", "N.V.")):
            i = g.locator(f'input[name="BTW~{champ}"]:visible, input[id="BTW~{champ}"]:visible').first; i.fill(v); g.locator("button:visible", has_text="Filter toepassen").first.click(); g.wait_for_timeout(9000); etat(f"{champ}={v}")
    finally:
        n.close(); p.stop()
