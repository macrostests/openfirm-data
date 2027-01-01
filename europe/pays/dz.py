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
    import subprocess
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=True); import pdfplumber
    P = R.Poli()
    st = R.r2_json("dz/stats.json") or {}; print("base actuelle", {k: v for k, v in st.items() if k != "journal"})
    def html_de(u):
        b = voir(R, P, u, False); return (b or b"").decode("utf-8", "replace")
    for u in ("Liste_Affiliation", "Promoteur_defaillants", "Resultat_Projet?Promoteur=&intitule=&Wilaya=&type="):
        s = html_de("https://www.fgcmpi.org.dz/" + u); champs(s.encode())
        for r in re.findall(r"(?is)<tr\b.*?</tr>", s)[:6]:
            print("    ligne", [propre(x)[:45] for x in re.findall(r"(?is)<t[dh]\b[^>]*>(.*?)</t[dh]>", r)])
        m = re.search(r"(?is)</nav>(.*)", s); print("    texte", propre(m.group(1) if m else s)[:1200])
    for p in ("fai", "audiotex", "call", "gmpcs", "agr", "voip", "vsat", "cloud", "crypt"):
        s = html_de("https://www.arpce.dz/fr/service/" + p); print("    ", s.count("<li"), "texte", propre(s)[1000:2200]); print("    ", sorted(set(re.findall(r'href="([^"]*(?:/file|/doc|pdf|xls)[^"]*)"', s)))[:10])
    for u in ("https://cosob.dz/emetteurs/", "https://cosob.dz/entreprises-et-professionnels-du-marche/"):
        s = html_de(u); print("    texte", propre(s)[-5000:-2500]); print("    ", sorted(set(re.findall(r'href="(https://cosob.dz/[^"#]*(?:emet|inter|societ|liste|capital|titre)[^"#]*)"', s)))[:40])
    for nom, u in (("exportateurs", "https://www.ambassade-algerie.ch/economie/algerie-exportateurs.pdf"), ("groupes", "https://www.mcepe.gov.dz/assets/img/doc/Consolide%20potentiel%20d%20exportation%20IATF2025.pdf")):
        try:
            c, e, b = P.lire(u, timeout=600); print("PDF", nom, c, len(b), e.get("Last-Modified"))
            with pdfplumber.open(io.BytesIO(b)) as d:
                n = len(d.pages); print("  pages", n, d.metadata.get("CreationDate"))
                for k in sorted({0, 1, 2, 5, 10, n // 3, n // 2, n - 2}):
                    if 0 <= k < n:
                        t = d.pages[k].extract_text() or ""; print("  --- page", k, len(t), "tableaux", len(d.pages[k].find_tables()), "images", len(d.pages[k].images)); print(t[:1100])
        except Exception as x:
            print("PDF", nom, type(x).__name__, str(x)[:200])
