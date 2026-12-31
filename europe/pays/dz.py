"""Algérie : le registre du commerce (Sidjilcom, CNRC) demande un compte. Recherche de listes publiques officielles."""
import collections, hashlib, html, io, json, re, sys, time, urllib.parse

MOTS = r"(?i)\bliste|annuaire|agr[eé]ment|agr[eé]{2}|r[eé]pertoire|fichier|registre|recherche|boal|exportateur|importateur|adh[eé]rent|membres|op[eé]rateur|qualifi|label|données|datasets?|sommiers|radi[eé]|fraudeur|قائمة|دليل|معتمد|سجل|بحث|شركات|مؤسسات"


def propre(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", " ", str(s or ""))))).strip()


def voir(R, P, u, liens=True, n=30):
    try:
        c, e, b = P.lire(u, timeout=45, maxi=6_000_000)
    except R.Refus as x:
        print("REFUS", u[:130], "|", str(x)[:120], flush=True); return None
    except Exception as x:
        print("ÉCHEC", u[:130], "|", type(x).__name__, str(x)[:110], flush=True); return None
    ct = str(e.get("Content-Type") or ""); print("HTTP", c, len(b), ct[:40], u[:140], flush=True)
    if "html" not in ct:
        return b
    s = b.decode("utf-8", "replace"); t = re.search(r"(?is)<title[^>]*>(.*?)</title>", s); print("   titre", propre(t.group(1))[:90] if t else None, "; tableaux", s.count("<table"), "lignes", s.count("<tr"))
    if liens and c == 200:
        vus = {}
        for a, x in re.findall(r'(?is)<a[^>]+href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', s):
            x = propre(x)[:60]
            if re.search(r"(?i)doc_just|\d{5}", a + x):   # un nom de fichier peut porter le numéro d'une entreprise : jamais affiché
                continue
            if re.search(MOTS, x + " " + urllib.parse.unquote(a)) or re.search(r"(?i)\.(pdf|xlsx?|csv|zip)$", a):
                vus.setdefault(a, x)
        for a, x in list(vus.items())[:n]:
            print("     ", x, "|", urllib.parse.unquote(a)[:150])
    return b


def champs(b):
    s = (b or b"").decode("utf-8", "replace")
    s = re.sub(r"(?s)<style.*?</style>", "", s)
    for q in re.findall(r"(?is)<(?:form|input|select|button)\b[^>]*>", s)[:25]:
        if not re.search("(?i)token|VIEWSTATE", q):
            print("      champ", re.sub(r"\s+", " ", q)[:200])
    for t in re.findall(r"(?is)<th\b[^>]*>(.*?)</th>", s)[:20]:
        print("      colonne", propre(t)[:60])
    for a in sorted(set(re.findall(r"""["']((?:https?:)?/[^"'<> ]*(?:api|ajax|search|json|page=)[^"'<> ]*)["']""", s)))[:20]:
        print("      adresse", a[:160])
    for a in re.findall(r"""(?i)(?:url|ajax)\s*[:=]\s*["']([^"']{3,150})["']""", s)[:12]:
        print("      url", a)


def sonde(R):
    import urllib.request
    P = R.Poli()
    for u in ("https://www.fgcmpi.org.dz/Affiliation_ar", "https://www.fgcmpi.org.dz/Affiliation", "https://www.fgcmpi.org.dz/Promoteur_defaillants_ar", "https://www.fgcmpi.org.dz/Recherche_Projet_ar", "https://directory.anae.dz/", "https://www.caci.dz/", "https://www.mcepe.gov.dz/Catalogue-potentiel", "https://www.inapi.org/bdd"):
        champs(voir(R, P, u))
    b = voir(R, P, "https://sidjilcom.cnrc.dz/web/sidjilcom/rechercheambulant", False); champs(b)
    b = voir(R, P, "https://www.arpce.dz/fr", False) or b""
    for a in sorted(set(re.findall(r'href="(/fr/[^"#]+)"', b.decode("utf-8", "replace"))))[:70]:
        print("     ", a[:90])
    b = voir(R, P, "https://cosob.dz/", False) or b""
    for a in sorted(set(re.findall(r'href="(https://cosob.dz/[^"#]+)"', b.decode("utf-8", "replace"))))[:90]:
        if not re.search("wp-|feed|/20[12]", a):
            print("     ", a[:110])
    try:
        c, e, b = P.lire("https://www.ambassade-algerie.ch/economie/algerie-exportateurs.pdf", timeout=300); open("/tmp/exp.pdf", "wb").write(b); import subprocess
        t = subprocess.run(["pdftotext", "-layout", "/tmp/exp.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace"); L = t.splitlines()
        print("PDF exportateurs", len(b), "octets", t.count(chr(12)), "pages", len(t), "car.", "NIF", len(re.findall(r"(?i)\bNIF\b", t)), "SARL", len(re.findall(r"\b(?:SARL|EURL|SPA)\b", t)), "fax", len(re.findall("(?i)fax", t)), "dates", collections.Counter(re.findall(r"\b20[012]\d\b", t)).most_common(5))
        for x in [x for x in L if x.strip()][3000:3040]:
            print("      ", re.sub(r"[^\W\d_]", "a", re.sub(r"\d", "9", x))[:150])
    except Exception as x:
        print("PDF exportateurs", type(x).__name__, str(x)[:200])
    for h in ("commerce.gov.dz", "www.commerce.gov.dz", "www.algex.dz", "algex.dz", "www.mta.gov.dz", "mta.gov.dz", "www.miph.gov.dz", "miph.gov.dz", "www.industrie.gov.dz", "www.mhuv.gov.dz", "www.mfdgi.gov.dz", "nif.mfdgi.gov.dz", "www.sante.gov.dz", "data.gov.dz", "bomop.anep.dz", "www.onpo.dz", "www.cnrc.dz", "www.douane.gov.dz"):
        time.sleep(1.1)   # robots.txt seulement : pourquoi est-il illisible ?
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://{h}/robots.txt", headers=R.UA), timeout=20) as r:
                print("robots", h, r.status, r.headers.get("Content-Type"), re.findall(r"(?i)disallow:[^\n]*", r.read(5000).decode("utf-8", "replace"))[:4])
        except Exception as x:
            print("robots", h, type(x).__name__, str(x)[:130])
