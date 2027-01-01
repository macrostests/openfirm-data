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
    b = v("https://www.marches-publics.bj/main-es2015.9bbe3114a6751391ade5.js", 50)
    x = b.decode("utf8", "replace"); print(len(x)); print(sorted(set(re.findall(r'https?://[^"\'`\s\\]{4,100}', x)))[:60])
    print(sorted(set(re.findall(r'["\'`]/?((?:api|rest|ws|v1|public|portail)[\w/{}$.?=&-]{3,90})["\'`]', x)))[:150])
    print(sorted(set(re.findall(r'.{0,80}\.get\(.{0,140}', x)))[:60])
    for m in re.finditer(r"(?i)attribut", x[:]): print("   ..", x[max(0, m.start() - 60):m.end() + 80].replace("\n", " ")); 
    v("https://www.marches-publics.bj/robots.txt"); v("https://www.marches-publics.bj/pv-attribution-provisoire", 2500, 60); v("https://www.marches-publics.bj/statistiques", 1500, 5); v("https://www.marches-publics.bj/plan-de-passation", 1500, 5)
    b = v("https://oapi.int/wp-content/uploads/2026/08/BOPI_08NC2026.pdf", 10); t = R._pdf_texte(b); i = t.find("DEUXIEME PARTIE", 3000); print(t[i:i + 6000])
    v("https://oapi.int/", 300, 90, "bopi|public|condition|mention|legal"); v("https://oapi.int/robots.txt")
    b = v("https://oapi.int/wp-json/wp/v2/media?search=BOPI&per_page=100", 300)
    try: print([(q["source_url"][-60:], q["date"][:10]) for q in json.loads(b)])
    except Exception as e: print(e)
    v("https://abmed.bj/licence-etablissements", 1500, 90); v("https://abmed.bj/autres-etablissements", 1500, 60); v("https://abmed.bj/referentiels-listes", 1500, 90)
    v("https://arcep.bj/autorisations/", 1500, 90, "pdf|xls|liste"); v("https://arcep.bj/lagrement/", 800, 90, "pdf|xls|liste")
    v("https://www.ahilido.bj/robots.txt"); b = v("https://www.ahilido.bj/assets/index-1HCttPgC.js", 50); x = b.decode("utf8", "replace"); print(sorted(set(re.findall(r'https?://[^"\'`\s\\]{4,100}', x)))[:60]); print(sorted(set(re.findall(r'["\'`]/?(api/[\w/{}$.?=&-]{3,90})', x)))[:100])
    v("https://ccib.bj/fr", 300, 60, "annuaire|entrepr|repert")
    for u in ("https://www.impots.finances.gouv.bj/robots.txt", "https://instad.bj/robots.txt", "https://data.gouv.bj/robots.txt", "https://itiebenin.org/robots.txt", "https://armp.bj/robots.txt"): v(u)
