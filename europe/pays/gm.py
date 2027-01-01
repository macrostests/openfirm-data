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
    import json
    P = R.Poli(); c, e, b = P.lire("https://api.gppa.gm/api/v1/bussinessRegistration/getBusinessRegisteration/?filters%5BsupplierStatus%5D%5B%24eq%5D=registered"); D = R.pd.DataFrame(json.loads(b)["data"])
    for k in ("typeOfBusiness", "businessStatus", "paymentStatus", "groupCompany", "fullOwned", "country"): print(k, D[k].astype(str).value_counts().to_dict())
    print(D["city"].value_counts().head(60).to_dict()); print(D["natureOfBusiness"].value_counts().head(15).to_dict()); print(D["experteAreaOfBusiness"].head(8).tolist()); print(D["nameOfBusiness"].sample(25, random_state=2).tolist()); print(D["createdAt"].str[:7].value_counts().sort_index().to_dict()); print(D[["address1", "postBox"]].head(12).to_dict("list"))
    print(R.pd.crosstab(D["typeOfBusiness"], D["nameOfBusiness"].str.contains(r"(?i)\b(?:ltd|limited|plc|company)\b")))
    p, n, g = R._chrome(); g.goto("https://gppa.gm/suppliers/registered", wait_until="networkidle", timeout=90000); g.wait_for_timeout(5000); t = re.sub(r"\s+", " ", g.inner_text("body")); i = t.find("Browse the directory"); print("PAGE", len(t), t[i:i + 2200]); n.close(); p.stop()
