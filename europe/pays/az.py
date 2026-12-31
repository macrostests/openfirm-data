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
    P = R.Poli(); import urllib.request, urllib.error
    print("[base]", R.r2_json("az/stats.json"), flush=True)
    try:
        R.r2().download_file("openfirm-site", "_state/europe/az/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet"); print("[base]", len(a), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict(), a["numero_registre"].notna().sum(), flush=True)
    except Exception as x:
        print("[base]", type(x).__name__, str(x)[:100], flush=True)
    for h in ("admin.opendata.az", "etender.gov.az"):   # motif : le fichier robots.txt lui-même
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://{h}/robots.txt", headers=R.UA), timeout=60) as x:
                print(f"[motif] {h} {x.status} {x.headers.get('Content-Type')} {len(x.read())}", flush=True)
        except Exception as x:
            print(f"[motif] {h} {type(x).__name__} {str(x)[:200]}", flush=True)
    for nom, u in (("objets", "https://afsa.gov.az/az/qida-obyektleri"), ("sujets", "https://afsa.gov.az/az/qida-subyektleri"), ("materiaux", "https://afsa.gov.az/az/qida-mehsullari-ile-temasda-olan-material-ve-memulatlarin-istehsalini-ve-emalini-heyata-keciren-obyektler"), ("etrangers", "https://afsa.gov.az/az/xarici-qida-obyektleri/xarici-qida-obyektlerinin-reyestri"), ("bfb", "https://www.bfb.az/az/emitentler"), ("tdr", "https://tdr.e-tikinti.gov.az/"), ("licences", "https://lisenziya.gov.az/license-search"), ("startup", "https://www.smb.gov.az/az/nav/startap-sehadetnamesi"), ("ayna", "https://ayna.gov.az/az/services")):
        t = forme(R, P, nom, u, 0)
        if not t:
            continue
        print(f"[{nom}] formulaires {[re.sub(r'\\s+', ' ', x)[:200] for x in re.findall(r'<form[^>]*>', t)][:6]} ; champs {re.findall(r'<(?:input|select)[^>]*name=.([^ >]+?).[ >]', t)[:30]} ; captcha {len(re.findall('(?i)recaptcha|captcha', t))}", flush=True)
        c = re.sub(r"(?s)^.*?<body", "", t); print(f"[{nom}] textes {re.sub('[0-9]{5,}', 'N', txt(c))[-900:]}", flush=True)
        for x in re.findall(r"(?s)<script(?![^>]*src)[^>]*>(.*?)</script>", t):
            if re.search(r"ajax|fetch\(|axios|\$\.(get|post)|url\s*:", x):
                print(f"[{nom}] script {re.sub(r'\\s+', ' ', x)[:1500]}", flush=True)
        print(f"[{nom}] scripts {[x[-80:] for x in re.findall(r'src=.([^ >]+?[.]js[^ >]*).[ >]', t)][:20]}", flush=True)
    c, e, b = P.lire("https://lisenziya.gov.az/"); s = re.findall(r'src="(main[^"]+)"', b.decode())
    for x in s:
        j = P.lire("https://lisenziya.gov.az/" + x)[2].decode("utf-8", "replace")
        for m in list(re.finditer(r"license-search|/api/|recaptcha/api|executeRecaptcha|GetForPublic|[Pp]ublicLicen|LicenseSearch|SearchLicen", j))[:25]:
            print("[lic js]", re.sub(r"\s+", " ", j[max(0, m.start() - 160):m.end() + 200]), flush=True)
