# Kazakhstan : recherche d'une liste officielle plus large que le centre financier d'Astana.
# BIN = numéro d'une société ; IIN = numéro d'une personne : un IIN n'est jamais gardé.
import html, io, json, re, time, urllib.error, urllib.parse


GZ = "https://old.goszakup.gov.kz/ru/registry/supplierreg"   # robots.txt : permis, 5 secondes entre deux demandes


def _liste(P, taille=2000, page=1, **f):
    """Une page de la liste des participants : (annoncé, lignes [numéro, nom, BIN], lignes écartées car numéro de personne)."""
    q = [(f"filter[{k}][]" if k in ("type", "year", "country") else f"filter[{k}]", v) for k, v in f.items()] + [("count_record", taille), ("page", page)]
    for k in range(4):   # connexion expirée : reprise après 1, 3 puis 6 minutes ; un refus (403, 429, captcha) n'est jamais repris
        try:
            c, e, b = P.lire(GZ + "?" + urllib.parse.urlencode(q), timeout=300); break
        except (urllib.error.URLError, TimeoutError, ConnectionError) as x:
            print(f"[gz] coupure : {type(x).__name__} {str(x)[:80]}", flush=True)
            if k == 3:
                raise
            time.sleep((60, 180, 360)[k])
    x = b.decode("utf-8", "replace")
    if c != 200 or "№ Участника" not in x:
        raise RuntimeError(f"page inattendue : HTTP {c}, {len(b)} o")
    t = x[x.index("№ Участника"):]; t = t[:t.find("</table>")]; L = []; pers = 0
    for l in re.findall(r"(?s)<tr.*?</tr>", t):
        v = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", l)]
        if len(v) >= 4:
            if v[3] or not v[0].isdigit():
                pers += 1
            else:
                L.append(v[:3])
    m = re.search(r"Показано c\s*(\d+)\s*по\s*(\d+)\s*из\s*(\d+)\s*записей", x)
    return (tuple(map(int, m.groups())) if m else None), L, pers


def _regles(R):
    """Lit robots.txt par la voie commune et dit pourquoi il est illisible, le cas échéant (même demande, aucune en plus)."""
    o = R.urllib.request.urlopen; coupe = []
    def f(*a, **k):
        try:
            r = o(*a, **k); print("[gz] robots.txt : HTTP", r.status, r.headers.get("Content-Type"), flush=True); return r
        except Exception as x:
            coupe.append(not isinstance(x, urllib.error.HTTPError)); print("[gz] robots.txt :", type(x).__name__, str(x)[:150], flush=True); raise
    R.urllib.request.urlopen = f
    try:
        for k in range(4):   # robots.txt non lu à cause d'une coupure : on le redemande plus tard ; sans lui, rien n'est lu
            if R.permis(GZ):
                return True
            if k == 3 or not coupe[-1:] or not coupe[-1]:
                return False
            time.sleep((120, 300, 600)[k]); R.permis.__defaults__[0].pop("https://old.goszakup.gov.kz", None)
    finally:
        R.urllib.request.urlopen = o


def sonde(R):
    if not _regles(R):
        return
    P = R.Poli(pause=10)
    def voir(nom, **k):
        a, L, p = _liste(P, **k); n = {l[0] for l in L}; b = R.pd.Series([l[2] for l in L], dtype=str)
        print(f"[gz] {nom} : annoncé {a}, {len(L)} lignes sans IIN, {p} avec ; BIN de 12 chiffres {int(b.str.fullmatch(r'[0-9]{12}').sum())}, 5e signe {b[b.str.len() == 12].str[4].value_counts().to_dict()}", flush=True); return n
    v = {}
    for p in (5, 6):
        v[p] = voir(f"type 3 page {p}", type=3, page=p)
    print("[gz] communs 5-6", len(v[5] & v[6]), "sur", len(v[5]), len(v[6]))
    for t in (1, 2, 5, 6, 7, 8, 9, 10):
        voir(f"type {t}", type=t, taille=50)
    for y in range(2016, 2027):
        voir(f"type 3, année {y}", type=3, year=y, taille=50)
    voir("type 3, nom", type=3, name="ТОО", taille=50)
    a = voir("type 3, région 75", type=3, kato="750000000", taille=50)
    c, e, b = P.lire(GZ); x = b.decode("utf-8", "replace"); print("[gz] kato", [re.sub(r"\d{5,}", "9", m)[:200] for m in re.findall(r".{0,120}kato.{0,200}", x)[:8]], re.findall(r'src="([^"]+\.js[^"]*)', x)[-12:])


def recolte(R):
    raise RuntimeError("aucune source retenue")
