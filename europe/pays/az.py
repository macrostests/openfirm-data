"""Azerbaïdjan : listes officielles d'entreprises (le registre du fisc refuse GitHub). Jamais de personnes, de téléphones ni de courriels."""
import re, json, time, html as H, urllib.parse

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()


def forme(R, P, nom, u, liens=60, **k):
    try:
        c, e, b = P.lire(u, timeout=60, maxi=3000000, **k)
    except R.Refus as x:
        print(f"[{nom}] REFUS {x}", flush=True); return None
    except Exception as x:
        print(f"[{nom}] {u} : {type(x).__name__} {str(x)[:150]}", flush=True); return None
    ct = e.get("Content-Type") or ""; t = b.decode("utf-8", "replace")
    ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
    print(f"[{nom}] {u} : HTTP {c}, {len(b)} o, {ct[:40]}, titre {txt(ti.group(1))[:90] if ti else None}, lignes de tableau {len(re.findall('<tr', t))}, VÖEN {len(re.findall(r'(?i)v[öo]en', t))}, nombres à dix chiffres {len(set(re.findall(r'(?<!\d)\d{9}[12](?!\d)', t)))}, MMC {len(re.findall(r'\bMMC\b', t))}", flush=True)
    if "html" in ct and liens:
        L = list(dict.fromkeys(urllib.parse.urljoin(u, H.unescape(x)) for x in re.findall(r"""(?:href|src|action)=["']([^"'#]+)""", t)))
        F = [x for x in L if re.search(r"(?i)\.(xlsx?|csv|zip|pdf|json|docx?)(\?|$)", x)]
        J = [x for x in L if re.search(r"(?i)\.js(\?|$)", x)]
        M = [x for x in L if x not in F + J and re.search(r"(?i)reye?str|regist|siyah|list|lisen|licen|voen|v[öo]en|sirket|şirk|compan|muess|müəss|axtar|search|export|ixrac|uzv|member|dataset|open|emitent|subyekt|katal|catal|sened|qeydiyyat", x)]
        print(f"[{nom}]   liens {len(L)} ; fichiers {[x[-110:] for x in F[:12]]} ; js {[x[-80:] for x in J[:10]]} ; utiles {[x[-110:] for x in M[:liens]]}", flush=True)
    elif "json" in ct:
        try:
            j = json.loads(b); print(f"[{nom}]   {cles(j)}", flush=True)
        except Exception as x:
            print(f"[{nom}]   json {x}", flush=True)
    return t


def cles(j, p=0):
    if isinstance(j, dict):
        return "{" + ", ".join(f"{k}: {cles(v, p + 1)}" if p < 4 else k for k, v in list(j.items())[:40]) + "}"
    if isinstance(j, list):
        return f"[{len(j)} x {cles(j[0], p + 1) if j else ''}]"
    return str(j) if isinstance(j, (int, float, bool)) and p < 2 else type(j).__name__


SITES = """https://www.e-taxes.gov.az/
https://new.e-taxes.gov.az/
https://opendata.az/
https://etender.gov.az/
https://www.stat.gov.az/
https://azexport.az/
https://azpromo.az/
https://smb.gov.az/
https://kobim.az/
https://lisenziya.gov.az/
https://www.cbar.az/
https://www.bfb.az/
https://www.afsa.gov.az/
https://afsa.gov.az/
https://ayna.gov.az/
https://justice.gov.az/
https://economy.gov.az/
https://competition.gov.az/
https://ask.org.az/
https://azstand.gov.az/
https://www.e-gov.az/
https://tender.gov.az/
https://e-qanun.az/
https://yellowpages.az/
https://customs.gov.az/
https://eco.gov.az/
https://mida.gov.az/
https://e-emdk.gov.az/
https://emlak.gov.az/
https://privatization.az/
https://accreditation.gov.az/
https://tourism.gov.az/
https://mincom.gov.az/
https://dsk.gov.az/
https://chamber.az/
https://audit.gov.az/
https://www.audit.org.az/""".split()


API = re.compile(r"""["'`]((?:https?://[^"'`\s<>]{3,120}|/?(?:api|v1|v2|public|open|registr|reestr|licen|dataset|search)[A-Za-z0-9_/{}$.?=&-]{2,90}))["'`]""")


def scripts(R, P, nom, u, t, motif=None, n=30):
    vus = set()
    for s in list(dict.fromkeys(re.findall(r"""src=["']([^"']+\.js[^"']*)["']""", t or "")))[:n]:
        s = urllib.parse.urljoin(u, s)
        if urllib.parse.urlsplit(s).netloc != urllib.parse.urlsplit(u).netloc or re.search(r"polyfill|jquery|bootstrap|framework", s):
            continue
        try:
            c, e, b = P.lire(s)
        except Exception as x:
            print(f"[{nom} js] {type(x).__name__} {str(x)[:120]}", flush=True); return
        j = b.decode("utf-8", "replace"); vus |= {x for x in API.findall(j) if not re.search(r"w3\.org|reactjs|github|google|mozilla|\.(png|svg|jpg|css)", x)}
    V = sorted(vus); print(f"[{nom} js] {len(V)} adresses", flush=True)
    for i in range(0, min(len(V), 160), 12):
        print(f"[{nom} js]   {[x[:100] for x in V[i:i + 12]]}", flush=True)


def liens_texte(nom, u, t, motif):   # menus : adresse et libellé général
    L = [(urllib.parse.unquote(urllib.parse.urljoin(u, a))[-90:], txt(b)[:50]) for a, b in re.findall(r"""(?s)<a[^>]+href=["']([^"'#]+)["'][^>]*>(.*?)</a>""", t or "")]
    L = [x for x in dict.fromkeys(L) if re.search(motif, x[0] + " " + x[1], re.I)]
    for i in range(0, min(len(L), 60), 8):
        print(f"[{nom} liens] {L[i:i + 8]}", flush=True)


OD = "https://opendata.az"


def nd(b):   # données que la page porte elle-même
    m = re.search(r'(?s)<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', b.decode("utf-8", "replace")); return json.loads(m.group(1)) if m else None


CHOIX = re.compile(r"mu[e]?ssise|sirket|sahibkar|subyekt|huquqi-sexs|vergi|kommersiya|cemiyyet|lisenz|re[ye]*estr|operator|provayder|obyekt|aptek|klinik|otel|mehmanxana|turizm-agent|podrat|satinalma|satinalin|tender|icaze|sertifikat|ixrac|idxal|fermer|teserrufat|bank|sigorta|istehsal|rezident|qht|assosiasiya|birlik|firma|mmc|voen|investor|dasiyici|laborator|auditor|restoran|zavod|fabrik|sexs", re.I)


def jeux(P):   # le plan du site donne l'adresse de tous les jeux
    c, e, b = P.lire(OD + "/sitemap.xml"); U = [H.unescape(x) for x in re.findall(r"<loc>([^<]+)</loc>", b.decode("utf-8", "replace"))]
    return list(dict.fromkeys(OD + urllib.parse.urlsplit(u).path.replace("/az/", "/", 1) for u in U if "/@" in u and u.count("/") >= 4))


PRIO = re.compile(r"qida-(ob|sub)|turizm-reyes|mehmanxanalar$|azexport|ozel-tibb|audit|podratc|iri-senaye|xarici-qida|ixracatci|tibb-muessiseleri$|senaye|istismar|provayder|operator|sirket", re.I)
AUTRE = re.compile(r"muess?i?sel|sahibkar|obyekt|subyekt|aptek|otel|mehmanxana|bank|lisenz|icaze|sahe-subyekt|xidmet-muess|teserrufat-subyekt|zavod|fabrik|reyestr|siyahi", re.I)


def tables(b, u, R):   # les tableaux d'un fichier : liste de DataFrame de textes
    import io, csv
    x = u.lower().split("?")[0].rsplit(".", 1)[-1]
    if b[:2] == b"PK" or b[:4] == b"\xd0\xcf\x11\xe0":
        if b[:2] != b"PK":
            import subprocess, sys; subprocess.run([sys.executable, "-m", "pip", "install", "-q", "xlrd"], check=False)
        return [d for d in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str).values() if len(d)]
    for enc in ("utf-8-sig", "utf-16" if b[:2] in (b"\xff\xfe", b"\xfe\xff") else "cp1254", "latin-1"):
        try:
            t = b.decode(enc); break
        except UnicodeError:
            continue
    if t.lstrip()[:1] in "[{":
        j = json.loads(t)
        while isinstance(j, dict):
            L = [v for v in j.values() if isinstance(v, (list, dict)) and v]
            if not L:
                return []
            j = max(L, key=len)
        if j and isinstance(j[0], dict):
            c = list(dict.fromkeys(k for l in j for k in l)); return [R.pd.DataFrame([c] + [[None if l.get(k) is None else str(l.get(k)) for k in c] for l in j])]
        return []
    if t.lstrip()[:1] == "<":
        return []
    l1 = "\n".join(t.splitlines()[:5]); sep = max(",;\t|", key=l1.count); L = [l for l in csv.reader(io.StringIO(t), delimiter=sep) if any(l)]
    return [R.pd.DataFrame(L)] if L else []


def ressources(P, u):
    c, e, b = P.lire(u); d = ((nd(b) or {}).get("props") or {}).get("pageProps", {}).get("dataset") or {}
    return d, [r for r in d.get("resources") or [] if r.get("url")]


def sonde(R):
    P = R.Poli(); RG = R.permis.__defaults__[0]; J = [u for u in jeux(P) if "/@dsk/" not in u]; N = lambda u: u.rsplit("/", 1)[1]
    R.permis("https://admin.opendata.az/dataset/x"); r = RG["https://admin.opendata.az"]
    print("[robots admin]", r.disallow_all, " | ".join(str(x).replace("\n", " ; ") for x in ([r.default_entry] if r.default_entry else []) + r.entries)[:1800], flush=True)
    for u in [u for u in J if re.search(r"qida-(ob|sub)|azexport|ozel-tibb|xarici-qida|mehmanxanalar$|turizm-reyes|tehlukeli-meh|qida-teh", u.split("/@")[1])]:
        d, Q = ressources(P, u)
        print(f"[d] {N(u)[:80]} : licence {d.get('license_id')} / {d.get('license_title')} ; {[((r.get('format')), r['url'].split('?')[0][-130:], r.get('size'), r.get('datastore_active')) for r in Q]} ; notes {len(d.get('notes') or '')}", flush=True)
        for r in Q:
            if "admin.opendata" in r["url"] or "azexport" in N(u):
                continue
            try:
                c, e, b = P.lire(r["url"], maxi=30000000); print(f"[d]   {c} {e.get('Content-Type')} {len(b)} o ; MMC {len(re.findall(rb'MMC', b))} ; n° {len(set(re.findall(rb'(?<!\\d)\\d{9}[12](?!\\d)', b)))}", flush=True)
                if b.lstrip()[:1] in b"[{":
                    print("[d]   forme", cles(json.loads(b))[:900], flush=True)
            except Exception as x:
                print("[d]  ", type(x).__name__, str(x)[:150], flush=True)
    M = r"reyestr|reestr|siyah|lisenz|üzv|uzv|emitent|şirkət|sirket|müəssis|muessis|operator|daşıyıcı|dasiyici|agent|otel"
    for nom, u in (("tourism", "https://data.tourism.gov.az/"), ("tourism2", "https://tourism.gov.az/page/statistics"), ("qht", "https://qht.gov.az/"), ("afsa ouvert", "https://afsa.gov.az/az/ictimaiyyetle-elaqeler/aciq-melumatlar"), ("customs", "https://customs.gov.az/az/sahibkarlar-ucun/sio"), ("smb ouvert", "https://smb.gov.az/az/nav/ictimai-aciq-melumat-bazasi"),
                   ("eco ouvert", "https://eco.gov.az/index.php?ln=az&pg=701"), ("mincom ouvert", "https://mincom.gov.az/az/nazirlik/aciq-melumatlar"), ("economy ouvert", "https://economy.gov.az/az/page/aciq-melumatlar"), ("cbar invest", "https://www.cbar.az/page-200/investment-companies"), ("cbar credit", "https://www.cbar.az/page-188/credit-institutions"),
                   ("its", "https://its.gov.az/"), ("regulator", "https://regulator.gov.az/en/tenzimlenen-muessiseler/lisenziyalar-ve-icazeler"), ("fhn", "https://fhn.gov.az/"), ("arxkom", "https://arxkom.gov.az/"), ("aztc", "https://portal.azertag.az/"), ("ses", "https://pharma.az/"), ("bfb", "https://www.bfb.az/bfb-data"), ("parks", "https://idda.az/"), ("aliz", "https://alatzone.com/"), ("economiczones", "https://economiczones.gov.az/"), ("asa", "https://asa.gov.az/")):
        t = forme(R, P, nom, u, 0)
        if t:
            liens_texte(nom, u, t, M)
            F = [x[-120:] for x in dict.fromkeys(re.findall(r"""href=["']([^"']+\.(?:xlsx?|csv|pdf|json|docx?))["']""", t))]; print(f"[{nom}] fichiers {len(F)} {[urllib.parse.unquote(x)[-80:] for x in F[:25]]}", flush=True)
