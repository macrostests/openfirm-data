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


def sonde(R):
    from collections import Counter
    P = R.Poli(); J = jeux(P); S = [u for u in J if CHOIX.search(u.rsplit("/", 1)[1])]
    print(f"[plan] {len(J)} jeux, {len(S)} retenus", flush=True); O = Counter(u.split("/@")[1].split("/")[0] for u in J)
    print("[org]", O.most_common(160), flush=True)
    G = {}
    for u in S:
        o, n = u.split("/@")[1].split("/", 1); G.setdefault(o, []).append(n[:75])
    for o in sorted(G, key=lambda o: -len(G[o])):
        for i in range(0, len(G[o]), 10):
            print(f"[jeux] {o} : {' | '.join(G[o][i:i + 10])}", flush=True)
    for u in S[:3]:
        c, e, b = P.lire(u); t = b.decode("utf-8", "replace"); print(f"[jeu] {c}, {len(b)} o, {cles(nd(b) or {})[:1500]}", flush=True)
        print("[jeu] liens", [urllib.parse.unquote(x)[-140:] for x in dict.fromkeys(re.findall(r'href="([^"]+)"', t)) if re.search("download|resource|dataset|upload", x)][:15], flush=True)
