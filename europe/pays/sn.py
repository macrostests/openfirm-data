"""Sénégal : sources officielles (ANSD e-NINEA, BCE, marchés publics, ministères)."""
import json, re, urllib.parse


def texte(b):
    import html as H
    x = b.decode("utf-8", "replace"); x = re.sub(r"(?s)<(script|style)\b.*?</\1>", " ", x)
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", x))).strip()


def sonde(R):
    P = R.Poli()
    def v(u, n=500, l=40, motif="."):
        try:
            c, e, b = P.lire(u, timeout=60)
        except R.Refus as x:
            print("REFUS", u, x); return b""
        except Exception as x:
            print("ERR", u, type(x).__name__, str(x)[:150]); return b""
        print("==", c, u, len(b), e.get("Content-Type"))
        if "html" in (e.get("Content-Type") or ""):
            x = b.decode("utf-8", "replace"); print("  T:", texte(b)[:n])
            L = list(dict.fromkeys(re.findall(r'(?:href|action|src)=["\']([^"\']+)["\']', x))); print("  L:", len(L), [q[:130] for q in L if re.search(motif, q, re.I) and not re.search(r"\.(css|png|jpg|svg|ico|woff2?)", q)][:l])
            print("  F:", [re.sub(r"\s+", " ", q)[:160] for q in re.findall(r"<(?:form|input|select)\b[^>]*>", x)][:12])
        else:
            print("  B:", b[:n])
        return b
    chaines(R, ("e-ninea.ansd.sn", "www.ansd.sn", "itie.sn", "artp.sn", "www.impotsetdomaines.gouv.sn"))
    b = v("https://e-ninea.ansd.sn/", 2500, 80)
    for m in re.findall(r'src="([^"]+\.js[^"]*)"', b.decode("utf-8", "replace"))[:12]:
        u = urllib.parse.urljoin("https://e-ninea.ansd.sn/", m)
        if urllib.parse.urlsplit(u).netloc != "e-ninea.ansd.sn" or re.search("jquery|bootstrap", u): continue
        try:
            x = P.lire(u)[2].decode("utf-8", "replace")
        except Exception as q:
            print("js", u, type(q).__name__, q); continue
        print("js", u, len(x), sorted(set(re.findall(r"""["'`](/?(?:api|public|rech|search|entre|ninea)[\w/${}.?=&-]{2,90})["'`]""", x)))[:80], sorted(set(re.findall(r"https?://[\w.:-]+sn[\w/.-]*", x)))[:20])
    v("https://www.ansd.sn/", 300, 100, "entrep|annuaire|repert|ninea|donn|recens")
    v("https://itie.sn/", 300, 80, "entrep|donn|cadastre|repert|liste|xls")
    v("https://artp.sn/", 300, 80, "liste|agr|operat|titul|licen|autoris")
    v("https://www.impotsetdomaines.gouv.sn/", 300, 80, "liste|entrep|ninea|contrib")
    v("https://arcop.sn/2026/08/07/liste-rouge/", 1500, 30, "pdf|xls")
    c, e, b = P.lire("https://raw.githubusercontent.com/aliounedia/bce-data/master/datas/link.json"); x = b.decode("utf-8", "replace"); print(len(x), x[:600], x.count("http"), x.count("\n"))
    c, e, b = P.lire("https://www.data.gouv.fr/api/1/datasets/?q=S%C3%A9n%C3%A9gal&page_size=50"); print([(d["title"], d["license"]) for d in json.loads(b)["data"]])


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
        try:
            return vrai(q, *a, **k)
        except Exception as x:
            print("   ", u[:120], type(x).__name__, str(x)[:140]); raise
    urllib.request.urlopen = ouvrir
