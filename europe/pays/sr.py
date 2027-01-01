"""Suriname : listes officielles publiées de sociétés."""
import re, html, json, collections, urllib.parse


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


def api(P, cookie, **q):
    c, e, b = P.lire(U + "?" + urllib.parse.urlencode(q), entetes={"accept": "application/json", "content-type": "application/json", "x-requested-with": "XMLHttpRequest", "cookie": cookie})
    if c != 200 or "json" not in (e.get("Content-Type") or ""):
        raise RuntimeError(f"sr : réponse inattendue, HTTP {c}, {len(b)} octets")
    return json.loads(b)["BTW"]


def session(P):   # la page remet un cookie de session, comme à tout visiteur
    c, e, b = P.lire(U); return "; ".join(x.split(";")[0] for x in e.get_all("Set-Cookie") or [])


def sonde(R):
    chaine(R); P = R.Poli(); k = session(P); print("cookies", re.sub(r"=[^;]+", "=…", k))
    for q in ({"FIN": "200"}, {"FIN": "100"}, {"Belastingplichtige": "bouw"}):
        j = api(P, k, pagesize=50, **q); print(q, {a: (v if a in ("_links", "page", "paging", "total", "offset") else type(v).__name__) for a, v in j.items()}); z = j["_embedded"]["BTWRegister_Overzicht"] if "_embedded" in j else []; print(len(z), str(z[:2])[:900]); print({a: (v if isinstance(v, (int, str)) else str(v)[:300]) for a, v in j.items() if a not in ("_embedded", "dynamicschema")})
        if "dynamicschema" in j:
            print({a: (len(v), v[:8]) for a, v in j["dynamicschema"].items()})
