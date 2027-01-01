"""Guinée équatoriale : recherche de listes officielles d'entreprises."""
import re, html, io, urllib.parse

MOTS = r"(?i)empres|registr|lista|censo|directorio|proveedor|contratist|operador|publicaci|sociedad"
DEPART = [["https://inege.org/"], ["https://www.vue.gq/"], ["https://ventanillaunica.gob.gq/"], ["https://www.mmie.gob.gq/"], ["https://www.ahoraeg.com/"], ["https://www.camaramalabo.com/"], ["https://minhacienda-gob.com/"], ["https://dgi.gob.gq/"]]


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
    R.r2().download_file("openfirm-site", "_state/europe/gq/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet"); print("base", len(a), a["source"].value_counts().head(12).to_dict(), a["statut"].value_counts().to_dict(), list(a.columns), a["numero"].head(5).tolist())
    P = R.Poli()
    for u in ("https://minhacienda-gob.com/beneficiarios-finales-covid-7m", "https://minhacienda-gob.com/archivos", "https://minhacienda-gob.com/doing-bussines-en-eg", "https://www.guineaecuatorialpress.com/legal"):
        c, e, b = P.lire(u); x = b.decode("utf8", "replace"); print("==", u, c, len(b), x.count("<tr"), txt(x)[900:6000]); print([(txt(t)[:80], h) for h, t in re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', x)][40:90])
