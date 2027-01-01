"""Burundi : recherche de listes officielles d'entreprises."""
import re, html, io, urllib.parse

MOTS = r"(?i)entrepris|soci[eé]t[eé]s|liste|r[eé]pertoire|fichier|registre|contribuable|agr[eé]|titulaire|fournisseur|op[eé]rateur|statisti|annuaire|quitus|publication"
DEPART = [["https://obr.bi/"], ["https://www.investburundi.bi/"], ["https://www.armp.bi/"], ["https://insbu.bi/"], ["https://www.isteebu.bi/"], ["https://www.brb.bi/"], ["https://cfcib.bi/"], ["https://www.obm.bi/"]]


def txt(c):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", " ", c)))).strip()


def explorer(R, P, depart, maxi=7):   # page d'accueil, puis les pages dont le lien parle d'entreprises
    file, vus, fichiers = list(depart), set(), set()
    while file and len(vus) < maxi:
        u = file.pop(0)
        if u in vus: continue
        vus.add(u)
        try:
            c, e, b = P.lire(u, timeout=60)
        except R.Refus as x:
            print("REFUS", u, x); return
        except Exception as x:
            print("ERREUR", u, type(x).__name__, str(x)[:120]); continue
        x = b.decode("utf-8", "replace"); print("==", u, c, len(b), e.get("Content-Type"), "|", txt(x)[:350], "| lignes de tableau", len(re.findall("<tr", x)))
        L = {}
        for h, t in re.findall(r"(?s)<a[^>]+href=[\"']([^\"'#]+)[\"'][^>]*>(.*?)</a>", x):
            L[urllib.parse.urljoin(u, html.unescape(h)).replace(" ", "%20")] = txt(t)[:60]
        print("   liens", len(L), [(t, h[-70:]) for h, t in L.items() if h not in vus][:45] if len(vus) == 1 else "")
        for h, t in L.items():
            if re.search(r"(?i)\.(pdf|xlsx?|csv|docx?)(\?|$)", h):
                if h not in fichiers: fichiers.add(h); print("   FICHIER", t, h)
            elif re.search(MOTS, t + " " + h) and urllib.parse.urlsplit(h).netloc.replace("www.", "") == urllib.parse.urlsplit(u).netloc.replace("www.", "") and h not in vus:
                file.append(h)


def sonde(R):
    P = R.Poli()
    c, e, b = P.lire("https://www.brb.bi/"); x = b.decode("utf8", "replace"); print([(txt(t)[:70], h) for h, t in re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', x) if re.search(r"(?i)banque|microfin|agr[eé]|liste|[eé]tablissement|change|paiement", t)][:50])
    for u in ("https://www.brb.bi/node/119", "https://www.brb.bi/node/120", "https://www.brb.bi/node/2928", "https://cfcib.bi/grandeentreprise.aspx", "https://cfcib.bi/chambresectorielle.aspx", "https://investburundi.bi/exportateurs/", "https://investburundi.bi/rapport/", "https://investburundi.bi/annonces/"):
        try:
            c, e, b = P.lire(u); x = b.decode("utf8", "replace"); t = txt(x); print("==", u, c, len(b), x.count("<tr"), t[700:2800]); print(sorted(set(h for h in re.findall(r'href="([^"]+)"', x) if re.search(r"(?i)[.](pdf|xlsx?|docx?)|liste", h)))[:25])
        except R.Refus as q: print(u, q)
