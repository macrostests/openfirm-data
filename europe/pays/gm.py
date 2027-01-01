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
    import json, collections
    P = R.Poli(); c, e, b = P.lire("https://gppa.gm/suppliers/registered"); x = b.decode("utf8", "replace")
    for j in sorted(set(re.findall(r"/_next/static/chunks/[\w.-]+[.]js", x))):
        y = P.lire("https://gppa.gm" + j)[2].decode("utf8", "replace")
        if re.search("getBusinessRegisteration|supplierStatus|business_name|businessName", y): print(j[-20:], [y[max(0, m.start() - 300):m.start() + 500] for m in re.finditer("supplierStatus|[bB]usiness_?[nN]ame", y)][:6])
    c, e, b = P.lire("https://gppa.gm/robots.txt"); print("robots", c, b[:400]); print("api permis", R.permis("https://api.gppa.gm/api/v1/bussinessRegistration/getBusinessRegisteration/"))
    for u in ("https://api.gppa.gm/api/v1/bussinessRegistration/getBusinessRegisteration/?filters%5BsupplierStatus%5D%5B%24eq%5D=registered",):   # demande telle que la page publique la fait, sans clé
        c, e, b = P.lire(u, maxi=3000000); print(c, e.get("Content-Type"), len(b))
        try: d = json.loads(b)
        except Exception as q: print("pas de JSON complet", b[:200]); continue
        if isinstance(d, dict): print({k: (type(v).__name__, len(v) if hasattr(v, "__len__") else v) for k, v in d.items()}); d = next((v for v in d.values() if isinstance(v, list)), [])
        print(len(d)); D = R.pd.json_normalize(d)
        for k in D.columns: print(k, int(D[k].notna().sum()), D[k].astype(str).nunique(), R.masque(D[k].dropna().iloc[0]) if D[k].notna().any() else "")
