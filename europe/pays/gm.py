"""Gambie : recherche de listes officielles d'entreprises."""
import re, html, io, urllib.parse

MOTS = r"(?i)compan|business|supplier|regist|licen|operator|member|director|list|taxpayer|vendor|download|publication"
DEPART = [["https://gppa.gm/"], ["https://moj.gov.gm/?p=4040", "https://moj.gov.gm/"], ["https://www.moj.gm/companies-division", "https://www.moj.gm/company-registration"], ["https://www.gra.gm/"], ["https://giepa.gm/"], ["https://pura.gm/"], ["https://www.cbg.gm/"], ["https://www.gcci.gm/"], ["https://www.gbosdata.org/"], ["https://gtboard.gm/"], ["https://www.visitthegambia.gm/"]]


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
    try:
        R.r2().download_file("openfirm-site", "_state/europe/gm/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet"); print("base", len(a), a["source"].value_counts().head(12).to_dict(), a["statut"].value_counts().to_dict(), list(a.columns), a["numero"].head(5).tolist())
    except Exception as q: print('base', q)
    P = R.Poli(); c, e, b = P.lire("https://gppa.gm/suppliers/registered"); x = b.decode("utf8", "replace"); J = sorted(set(re.findall(r"/_next/static/chunks/[\w.-]+[.]js", x))); print(J)
    for j in J:
        c, e, b = P.lire("https://gppa.gm" + j); y = b.decode("utf8", "replace")
        k = sorted(set(re.findall(r'["`](https?://[^"`\s]{5,120}|/?api/[^"`\s]{2,100}|/?[\w/-]*suppliers?[\w/?=&${}.-]*)["`]', y)))
        print(j[-20:], len(y), k[:60])
        for m in re.finditer(r"(?i)registered-?suppliers|baseURL", y): print("   ..", y[max(0, m.start() - 200):m.start() + 300].replace("\n", " "))
    for u in ("https://gppa.gm/terms-of-use", "https://gppa.gm/terms"):
        c, e, b = P.lire(u); print(u, c, txt(b.decode("utf8", "replace"))[700:5000])
