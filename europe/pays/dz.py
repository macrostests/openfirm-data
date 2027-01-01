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
    def html_de(u):
        b = voir(R, P, u, False); return (b or b"").decode("utf-8", "replace")
    for p in ("fai", "audiotex", "call", "voip", "vsat", "cloud", "gmpcs", "agr"):
        s = html_de("https://www.arpce.dz/fr/service/" + p)
        for r in re.findall(r"(?is)<tr\b.*?</tr>", s)[:5]:
            print("    ligne", [propre(x)[:60] for x in re.findall(r"(?is)<t[dh]\b[^>]*>(.*?)</t[dh]>", r)])
    s = html_de("https://www.arpce.dz/fr"); print(sorted(set(re.findall(r'href="(/fr/service/[^"#]+)"', s))))
    s = html_de("https://cosob.dz/emetteurs/liste-des-emetteurs/"); t = propre(s); print(len(t), t[:3000]); print(len(re.findall(r"<h[2-5]", s)))
    c, e, b = P.lire("https://www.fgcmpi.org.dz/Liste_Affiliation", timeout=600); s = b.decode("utf-8", "replace"); print("FGCMPI", c, len(b), e.get("Last-Modified"))
    L = [[propre(x) for x in re.findall(r"(?is)<td\b[^>]*>(.*?)</td>", r)] for r in re.findall(r"(?is)<tr\b.*?</tr>", s)]
    print(collections.Counter(map(len, L))); L = [x for x in L if len(x) == 8]; d = R.pd.DataFrame(L, columns=["aff", "agr", "tnpi", "nom", "dir", "siege", "tel", "wilaya"])
    print("vides", {c: int(d[c].eq("").sum()) for c in d}, "uniques", d.nunique().to_dict())
    lettre = d["tnpi"].str.extract(r"-([A-Z]+)\d*$")[0]; print(lettre.value_counts(dropna=False).head(12).to_dict()); print(d["agr"].str.replace(r"\d+", "9", regex=True).value_counts().head(15).to_dict())
    print("nom = dirigeant", d["nom"].eq(d["dir"]).groupby(lettre).agg(["sum", "size"]).to_dict()); print("formes", d["nom"].str.extract(r"(?i)\b(SARL|EURL|SPA|SNC|EPIC|SCI|ETS|ENTREPRISE|COOPERATIVE|OPGI)\b")[0].str.upper().value_counts(dropna=False).to_dict())
    print(d["wilaya"].value_counts().to_dict()); M = d[lettre.str.startswith("M", na=False)]; print(M["nom"].sample(25, random_state=1).tolist()); print(M["siege"].sample(15, random_state=1).tolist())
    with_cne = d["siege"].str.contains(r"Cne", case=False); print("avec commune", int(with_cne.sum())); print("doublons", d[d.duplicated("aff", keep=False)].shape, int(M["nom"].duplicated().sum()))
    c, e, b = P.lire("https://www.ambassade-algerie.ch/economie/algerie-exportateurs.pdf", timeout=600)
    with pdfplumber.open(io.BytesIO(b)) as D:
        for k, p in enumerate(D.pages):
            t = p.extract_text() or ""
            if re.search(r"(?i)copyright|©|[ée]dit[ée] par|[ée]diteur|published|droits? r[ée]serv|reproduction|r[ée]alisation", t):
                print("  éditeur page", k, [x[:200] for x in t.splitlines() if re.search(r"(?i)copyright|©|[ée]dit|publish|droits?|reproduc|r[ée]alis", x)][:6])
        print("longueurs", [(k, len(p.extract_text() or "")) for k, p in enumerate(D.pages)])
        for k in (3, 4, 6, 20, 97, 140, 150):
            p = D.pages[k]; print("  --- page", k, p.width, p.height)
            for w in p.extract_words(extra_attrs=["fontname", "size"], keep_blank_chars=True)[:45]:
                print("   ", round(w["x0"]), round(w["top"]), round(w["size"], 1), w["fontname"][-22:], w["text"][:70])
