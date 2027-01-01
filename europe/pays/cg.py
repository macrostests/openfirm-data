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
    import json, collections
    P = R.Poli()
    R.r2().download_file("openfirm-site", "_state/europe/cg/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet"); o = a[a["source"].str.contains("OHADA")]
    print(o[["numero", "numero_registre", "forme_brute", "date_debut", "ville"]].sample(12, random_state=1).to_string()); print(o["forme_brute"].value_counts().head(20).to_dict())
    c, e, b = P.lire("https://acpce.cg/liste-des-entreprises/"); x = b.decode("utf8", "replace"); L = [[txt(q) for q in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", l)] for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]; d = R.pd.DataFrame(L[1:], columns=L[0])
    print(d["Forme juridique"].value_counts().to_dict()); print(d["RCCM"].map(R.masque).value_counts().head(25).to_dict()); print(d["Date d'établissement du RCCM"].map(R.masque).value_counts().head(8).to_dict(), d["Date de création"].map(R.masque).value_counts().head(12).to_dict()); print(d.iloc[:, 0].nunique(), d["RCCM"].nunique(), d["Dénomination"].eq("").sum(), d["Dénomination"].nunique())
    cle = lambda s: re.sub(r"[^A-Z0-9]", "", str(s).upper()); print("noms communs", len(set(d["Dénomination"].map(cle)) & set(a["nom"].map(cle))), "numéros communs", len(set(d["RCCM"].map(cle)) & set(a["numero_registre"].map(cle)) | set(d["RCCM"].map(cle)) & set(a["numero"].map(cle))))
    print(d["Adresse"].head(25).tolist())
    c, e, b = P.lire("https://www.armp.cg/services-companies.php?lang=fr"); x = b.decode("utf8", "replace"); C = [json.loads(html.unescape(q)) for q in re.findall(r"(?s)data-company='(\{.*?\})'\s+title", x)]; c = R.pd.DataFrame(C); print(len(c), c.notna().sum().to_dict()); print(c["status"].value_counts().to_dict(), c["category_name_fr"].value_counts().to_dict(), c["legal_form"].value_counts().head().to_dict(), c["registration_number"].head(300).dropna().head(5).tolist(), c["name"].nunique(), c["address"].head(12).tolist())
    print("noms communs", len(set(c["name"].map(cle)) & (set(a["nom"].map(cle)) | set(d["Dénomination"].map(cle))))); c, e, b = P.lire("https://www.armp.cg/disputes-excluded.php?lang=fr"); print(txt(b.decode("utf8", "replace"))[1300:3000])
