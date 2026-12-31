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


def sonde(R):
    P = R.Poli(); RG = R.permis.__defaults__[0]
    for u in ("https://etender.gov.az", "https://www.e-taxes.gov.az", "https://new.e-taxes.gov.az", "https://www.e-gov.az", "https://dsk.gov.az", "https://www.audit.org.az", "https://e-emdk.gov.az"):
        ok = R.permis(u + "/"); r = RG.get(u); print(f"[robots] {u} : permis {ok}, illisible {r.disallow_all}, règles lues {len(r.entries) + bool(r.default_entry)}", flush=True)
    M = r"reyestr|reestr|siyah|lisenz|üzv|uzv|emitent|şirkət|sirket|müəssis|muessis|icazə|icaze|operator|subyekt|statistik|data|açıq|aciq"
    for nom, u, m in (("opendata", "https://opendata.az/az", "."), ("lisenziya", "https://lisenziya.gov.az/", None), ("azexport", "https://azexport.az/", "."), ("chambre", "https://chamber.az/static/tsp-nin-uzvleri", M),
                      ("chambre2", "https://chamber.az/membership", M), ("afsa", "https://afsa.gov.az/", M), ("mincom", "https://mincom.gov.az/az/qanunvericilik/reyestrler", M), ("mincom2", "https://mincom.gov.az/az/qanunvericilik/lisenziyalasdirma", M), ("economy", "https://economy.gov.az/az/page/lisenziyalasdirma", M),
                      ("economy2", "https://economy.gov.az/az/page/sahibkarliq/sahibkarliq-subyektlerinin-bolgusu", M), ("smb", "https://smb.gov.az/", M), ("kobim", "https://kobim.az/", r"reyestr|siyah|üzv|uzv|sirket|subyekt"), ("emlak", "https://emlak.gov.az/", M), ("bfb", "https://www.bfb.az/az/emitentler", M), ("cbar", "https://www.cbar.az/", M),
                      ("eco", "https://eco.gov.az/", M), ("ayna", "https://ayna.gov.az/", M), ("customs", "https://customs.gov.az/", M), ("competition", "https://competition.gov.az/", M), ("tourism", "https://tourism.gov.az/", M), ("accr", "https://accreditation.gov.az/", M), ("stat", "https://www.stat.gov.az/", r"reyestr|reestr|regist|müəssis"),
                      ("env", "https://lisenziya.gov.az/assets/env.js", None), ("justice", "https://justice.gov.az/az/open-info", M), ("export", "http://export.az/", M)):
        t = forme(R, P, nom, u, 0)
        if t and m:
            liens_texte(nom, u, t, m)
        if nom in ("opendata", "lisenziya", "azexport"):
            scripts(R, P, nom, u, t)
        if nom == "env" and t:
            print("[env]", re.sub(r"\s+", " ", t)[:900], flush=True)
