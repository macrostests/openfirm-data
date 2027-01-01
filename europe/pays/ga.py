"""Gabon : recherche de listes officielles d'entreprises."""
import re, html, io, urllib.parse

MOTS = r"(?i)entrepris|soci[eé]t[eé]s|liste|r[eé]pertoire|fichier|registre|contribuable|agr[eé]|titulaire|fournisseur|op[eé]rateur|statisti|annuaire|quitus|publication"
DEPART = [["https://dgi.ga/contribuables/", "https://dgi.ga/"], ["https://www.anpigabon.com/"], ["https://www.instatgabon.org/"], ["https://www.dgmp.gouv.ga/"], ["https://www.itiegabon.ga/"], ["https://www.budget.gouv.ga/"]]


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
    import collections
    P = R.Poli(); F = collections.Counter(); S = collections.Counter()
    for u in ("https://dgi.ga/mentions-legales/", "https://dgi.ga/conditions-generales-dutilisation/"):
        c, e, b = P.lire(u); print(u, c, txt(b.decode("utf8", "replace"))[2500:6000] if c == 200 else "")
    for i in (1, 2, 40, 120, 200, 280, 350):
        c, e, b = P.lire("https://dgi.ga/contribuables/?recherche=&lignes=100&tri=0&ordre=asc&registre_page=" + str(i)); x = b.decode("utf8", "replace")
        L = [[txt(q) for q in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", l)] for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]; K = next(l for l in L if len(l) > 12)
        if i == 1: k = x.lower().index("<table"); print(txt(x[:k])[-700:]); print(K); print(re.findall(r"(?i)[^<>]{0,80}conditions[^<>]{0,80}", x)[:5])
        n = 0
        for l in L:
            if len(l) == len(K) and l[0].isdigit(): F[l[[q.split(" ")[0] for q in K].index("Forme")]] += 1; n += 1
        print(i, c, len(b), n)
    print(F.most_common(40))
