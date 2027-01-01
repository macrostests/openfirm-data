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
    P = R.Poli(); import collections
    c, e, b = P.lire("https://www.obm.bi/entreprises/"); x = b.decode("utf8", "replace"); L = [[txt(q) for q in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", l)] for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]; print(len(L), L[:8], L[30:33])
    c, e, b = P.lire("https://www.obm.bi/publications/"); x = b.decode("utf8", "replace"); A = [(txt(t), h) for h, t in re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', x) if "uploads" in h]
    print(len(A)); K = collections.Counter(re.sub(r"[-_%0-9].*", "", h.split("/")[-1])[:20] for t, h in A); print(K.most_common(40)); print(sorted(collections.Counter(re.search(r"uploads/(\d{4})", h).group(1) for t, h in A if re.search(r"uploads/(\d{4})", h)).items()))
    for t, h in A[30:1400:32]: print("-", t[:420], "|", h.split("/")[-1][:110])
    print([h for h in re.findall(r'href="([^"]+)"', x) if re.search("page/|publications", h)][:10])
    for u in ("https://investburundi.bi/repertoires-des-exportateurs-burundais/", "https://www.obr.bi/index.php/fr/", "https://www.obr.bi/"):
        try:
            c, e, b = P.lire(u); x = b.decode("utf8", "replace"); print("==", u, c, len(b), txt(x)[1300:4000]); print(sorted(set(h for h in re.findall(r'href="([^"]+)"', x) if re.search(r"(?i)quitus|liste|[.]pdf|xls|contribuable", h)))[:60])
        except Exception as q: print(u, type(q).__name__, str(q)[:100])
