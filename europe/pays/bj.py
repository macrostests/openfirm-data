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
    for n, h in {1: "28aef1a1c9645bc63cc0", 2: "b35c9e8c0062469f1bc3", 3: "50d4420622625e34ec66", 8: "2496a905ad48fb1e02d9", 9: "788d634c3633ee9a230c", 10: "f61fe5e3eaa15633b5fd"}.items():
        b = v(f"https://www.marches-publics.bj/{n}-es2015.{h}.js", 10); x = b.decode("utf8", "replace")
        print("  API", sorted(set(re.findall(r'.{0,60}\.URL(?:_OLD|_MEDIA)?\+.{0,110}', x)))[:60]); print("  CH", sorted(set(re.findall(r'path:"([^"]{3,80})"', x)))[:60], "decrypt" in x)
    b = v("http://siege.oapi.int/oapibopi/", 10); x = b.decode("utf8", "replace")
    L = list(dict.fromkeys(re.findall(r'href="(publication/[^"]+)"', x))); import collections
    print(collections.Counter("/".join(l.split("/")[1:3]) for l in L)); print([l for l in L if "brevet" not in l and "marque" not in l and "dmi" not in l][:400:5])
    N = [l for l in L if re.search(r"/(nc|nom)", l)]; print(len(N), N[:3], N[-3:])
    for l in N[::max(1, len(N) // 9)]:
        u = "http://siege.oapi.int/oapibopi/" + l; b = v(u, 300, 12)
        for h in re.findall(r'(?:href|src|data)="([^"]+\.pdf[^"]*)"', b.decode("utf8", "replace") if b[:4] != b"%PDF" else "")[:1]: b = v(urllib.parse.urljoin(u + "/", h), 10)
        if b[:4] == b"%PDF":
            t = R._pdf_texte(b); print("  ##", l, len(t), collections.Counter(re.findall(r"\(\s*([A-Z]{2})\s*\)", t)).most_common(18), "n°", len(re.findall(r"(?i)N° d.enregistrement|\(111\)", t))); j = t.find("(BJ)"); print(t[max(0, j - 700):j + 500] if j > 0 else t[len(t) // 2:len(t) // 2 + 500])
    for u in ("https://oapi.int/wp-content/uploads/2026/12/BOPI_12NC2026.pdf",):
        b = v(u, 10); t = R._pdf_texte(b); j = t.find("(BJ)"); print(t[max(0, j - 2500):j + 2500])
