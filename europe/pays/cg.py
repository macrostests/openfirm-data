"""Congo-Brazzaville : recherche de listes officielles d'entreprises."""
import re, html, io, urllib.parse

MOTS = r"(?i)entrepris|soci[eé]t[eé]s|liste|r[eé]pertoire|fichier|registre|contribuable|agr[eé]|titulaire|fournisseur|op[eé]rateur|statisti|annuaire|quitus|publication"
DEPART = [["https://acpce.cg/fichier-des-entreprises/", "https://acpce.cg/liste-des-entreprises/", "https://acpce.cg/"], ["https://www.impots.gouv.cg/"], ["https://www.armp.cg/"], ["https://ins-congo.cg/"], ["https://liziba.cg/"], ["https://www.finances.gouv.cg/"], ["https://www.cciambrazza.com/"], ["https://itie-congo.org/"]]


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
    try:
        R.r2().download_file("openfirm-site", "_state/europe/cg/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet"); print("base", len(a), a["source"].value_counts().head(12).to_dict(), a["statut"].value_counts().to_dict(), list(a.columns), a["numero"].head(5).tolist())
    except Exception as q: print('base', q)
    c, e, b = P.lire("https://acpce.cg/fichier-des-entreprises/"); x = b.decode("utf8", "replace")
    for u in sorted(set(re.findall(r"https://acpce.cg/wp-content/uploads/[^ \"']+[.]xlsx", x))):
        c, e, b = P.lire(u)
        print(u[-20:], c, e.get("Content-Type"), e.get("Last-Modified"), len(b), b[:24])
        if b[:2] != b"PK": print(txt(b.decode("utf8", "replace"))[:300]); continue
        for f, t in R.pd.read_excel(io.BytesIO(b), sheet_name=None, dtype=str, header=None).items():
            print(u[-20:], e.get("Last-Modified"), f, t.shape); print(t.head(6).to_string()[:2500] if t.shape[0] > 3 else "")
    c, e, b = P.lire("https://acpce.cg/liste-des-entreprises/"); x = b.decode("utf8", "replace"); L = [[txt(q) for q in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", l)] for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]
    print(len(L), L[:3], L[-2:]); print(collections.Counter(len(l) for l in L)); i = x.find("<table"); print(txt(x[:i])[-900:])
    c, e, b = P.lire("https://www.armp.cg/services-companies.php?lang=fr"); x = b.decode("utf8", "replace"); t = txt(x); i = t.find("Entreprises", 1500); print(len(x), t[1200:5000]); print(collections.Counter(re.findall(r'class="([^"]+)"', x)).most_common(40))
    k = len(x) // 2; print(re.sub(r"(?s)data:image[^\"']+", "IMG", x)[40000:46000]); print([h for h in re.findall(r'href="([^"]+)"', x) if "compan" in h or "page" in h][:30])
    c, e, b = P.lire("https://liziba.cg/repertoire-des-entreprises/"); x = b.decode("utf8", "replace"); print(txt(x)[1200:4000]); print(re.findall(r'href="([^"]+)"', x)[-60:])
