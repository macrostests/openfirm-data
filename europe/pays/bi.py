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
    R.r2().download_file("openfirm-site", "_state/europe/bi/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet"); print("base", len(a), a["source"].value_counts().head(12).to_dict(), a["statut"].value_counts().to_dict(), list(a.columns), a["numero"].head(5).tolist())
    P = R.Poli(); import collections
    c, e, b = P.lire("https://www.obm.bi/publications/"); x = b.decode("utf8", "replace"); A = [(txt(t), h) for h, t in re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', x) if "uploads" in h]
    N = collections.Counter(); autres = []
    for t, h in A:
        m = re.search(r"(?i)(?:en\s+faveur|au profit|pour la|attribu\w+)\s+(?:de\s+la|de\s+l.|du|des|de|d.)?\s*(.+)$", t)
        m = m or re.search(r"(?i)((?:la )?(?:coop|soci[eé]t|entreprise|groupement|comptoir).+)$", t)
        if m: N[m.group(1)[:90]] += 1
        else: autres.append((t[-160:], h[-60:]))
    print(len(A), len(N)); print([n for n, k in N.most_common(900) if not re.match(r"(?i)(de )?(monsieur|mr|madame)", n)]); print(len(autres), autres[:60])
    c, e, b = P.lire("https://investburundi.bi/repertoires-des-exportateurs-burundais/"); x = b.decode("utf8", "replace"); print(x.count("<table"), x.count("<tr"), re.sub(r"\s+", " ", x[x.find("Aproco") - 2500:x.find("Aproco") + 600]))
