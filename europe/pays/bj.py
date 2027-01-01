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
    b = v("https://www.ahilido.bj/assets/index-1HCttPgC.js", 50); x = b.decode("utf8", "replace")
    for m in list(re.finditer(r"partnership-search|api/organization-types|api/chamberOfCommerces", x))[:8]: print("  API..", x[max(0, m.start() - 500):m.end() + 400].replace("\n", " "))
    for m in list(re.finditer(r"(?i)reproduction|extraction|propriété intellectuelle|réutilis|robots? |aspir|scrap", x))[:25]: print("  CGU..", re.sub(r"<[^>]+>", " ", x[max(0, m.start() - 200):m.end() + 300]).replace("\n", " "))
    A = "https://api-portal.businessconnect.bj/"
    v(A + "robots.txt"); print(sorted(set(re.findall(r'"(assets/[\w-]+\.js)"', x)))[:150])
    b = v("https://www.marches-publics.bj/main-es2015.9bbe3114a6751391ade5.js", 50); x = b.decode("utf8", "replace")
    for m in list(re.finditer(r"api\.marches-publics\.bj", x)): print("  MP..", x[max(0, m.start() - 300):m.end() + 300])
    print(sorted(set(re.findall(r'(?:http|_http|httpClient)\.(?:get|post)\([^)]{3,160}', x)))[:80])
    print(sorted(set(re.findall(r'path:"([^"]{3,80})"', x)))[:80])
    b = v("https://www.marches-publics.bj/runtime-es2015.67dd11cf2c85286400a5.js", 3000)
    v("https://api.marches-publics.bj/robots.txt")
    v("https://armp.bj/robots.txt"); b = v("https://armp.bj/", 800, 90)
    v("http://siege.oapi.int/robots.txt"); v("http://siege.oapi.int/oapibopi/", 1500, 60)
    N = []
    for q in ("NC2026", "NC2025", "NC2024", "NC2023", "NC 2022", "NC2021", "NC", "Noms commerciaux"):
        b = v("https://oapi.int/wp-json/wp/v2/media?per_page=100&_fields=source_url,date,mime_type&search=" + urllib.parse.quote(q), 10)
        try: N += [(z["date"][:10], z["source_url"]) for z in json.loads(b) if "pdf" in z["mime_type"]]
        except Exception as e: print(e)
    N = sorted(set(N)); print(len(N)); print("\n".join(d + " " + u for d, u in N if "NC" in u or "omm" in u))
    import collections
    for u in [u for d, u in N if re.search(r"NC.{0,3}20", u)][-4:]:
        b = v(u, 10); t = R._pdf_texte(b); print("  pays", collections.Counter(re.findall(r"\(\s*([A-Z]{2})\s*\)", t)).most_common(20)); print("  n°", len(re.findall(r"N° d.enregistrement", t)))
    b = v("https://oapi.int/category/bopi/noms-commerciaux/", 300, 120, "nom|nc")
