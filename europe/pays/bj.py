"""Bénin : sources officielles (DGI, marchés publics, ministères)."""
import json, re, urllib.parse


def texte(b):
    import html as H
    x = b.decode("utf-8", "replace"); x = re.sub(r"(?s)<(script|style)\b.*?</\1>", " ", x)
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", x))).strip()


def chaines(R, H):   # serveurs qui n'envoient pas leur certificat intermédiaire : vérification entière, intermédiaire pris à l'adresse écrite dans le certificat
    import urllib.request
    C = {}
    for h in H:
        try:
            C[h] = R.contexte_chaine(h)
        except Exception as x:
            print("chaîne", h, type(x).__name__, str(x)[:150])
    vrai = urllib.request.urlopen
    def ouvrir(q, *a, **k):
        u = q.full_url if hasattr(q, "full_url") else q; h = urllib.parse.urlsplit(u).netloc
        if h in C: k["context"] = C[h]
        return vrai(q, *a, **k)
    urllib.request.urlopen = ouvrir


def sonde(R):
    chaines(R, ["www.impots.finances.gouv.bj", "impots.finances.gouv.bj", "jnmp.marches-publics.bj", "www.marches-publics.bj"])
    P = R.Poli()
    def v(u, n=400, l=40, motif="."):
        try:
            c, e, b = P.lire(u, timeout=60)
        except R.Refus as x:
            print("REFUS", u, x); return b""
        except Exception as x:
            print("ERR", u, type(x).__name__, str(x)[:150]); return b""
        print("==", c, u, len(b), e.get("Content-Type"), e.get("Last-Modified"))
        if "html" in (e.get("Content-Type") or ""):
            x = b.decode("utf-8", "replace"); print("  T:", texte(b)[:n])
            L = list(dict.fromkeys(re.findall(r'(?:href|action|src|data)=["\']([^"\']+)["\']', x))); print("  L:", len(L), [q[:130] for q in L if re.search(motif, q, re.I) and not re.search(r"\.(css|png|jpg|svg|ico|woff2?)", q)][:l])
        elif b[:4] == b"%PDF":
            try:
                t = R._pdf_texte(b); print("  PDF:", t.count("\f"), "pages", len(t), "car ; IFU", len(re.findall(r"\b[0-9]{13}\b", t)), "SARL", len(re.findall(r"SARL|S\.A", t))); print(t[:n])
            except Exception as x: print("  PDF ERR", x)
        else:
            print("  B:", b[:n])
        return b
    try:
        R.r2().download_file("openfirm-site", "_state/europe/bj/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet")
        print("BASE", len(a), a.source.value_counts().to_dict(), a.statut.value_counts().to_dict(), a.individuelle.value_counts(dropna=False).to_dict()); print(a.drop_duplicates("source").T.to_string()[:2500])
    except Exception as x: print("BASE", x)
    U = "https://www.impots.finances.gouv.bj/la-dgi-publie-la-liste-des-entreprises-assujetties-a-la-tva/"
    b = v(U, 1500, 30, r"pdf|xls|csv")
    for h in list(dict.fromkeys(re.findall(r'(?i)(?:href|src|data)="([^"]+\.(?:pdf|xlsx?|csv))', b.decode("utf8", "replace"))))[:4]:
        v(urllib.parse.urljoin(U, h), 1500)
    v("https://www.impots.finances.gouv.bj/?s=liste", 800, 60, "liste|entrepr|contrib")
    v("https://www.impots.finances.gouv.bj/wp-json/wp/v2/media?search=liste&per_page=100", 3000)
    v("https://jnmp.marches-publics.bj/", 500, 40)
    v("https://jnmp.marches-publics.bj/journal/journal396.pdf", 1500)
    v("https://www.marches-publics.bj/", 800, 60)
    v("https://armp.bj/", 600, 60)
    v("https://www.ahilido.bj/entreprises", 800, 40)
    v("https://oapi.int/wp-content/uploads/2026/08/BOPI_08NC2026.pdf", 1500)
    v("https://data.gouv.bj/", 500); v("https://benin.opendataforafrica.org/robots.txt")
    v("https://instad.bj/", 300, 60, "repert|entrepr|immatric")
    v("https://www.cci.bj/", 300, 50); v("https://cci.bj/", 300, 50)
    v("https://arcep.bj/", 300, 60, "liste|operat|agre|autoris"); v("https://abmed.bj/", 300, 60, "liste|agre|pharm|etabl")
    v("https://portals.landfolio.com/benin/"); v("https://itiebenin.org/", 300, 50); v("https://sgg.gouv.bj/", 300, 50)
    v("https://www.mincom.gouv.bj/", 300, 40); v("https://adpme.bj/", 300, 40)
