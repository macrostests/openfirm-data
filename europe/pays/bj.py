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
    A = "https://api.marches-publics.bj/v2/api/"; O = "https://api.marches-publics.bj/api/"
    def j(u, n=2500):
        b = v(u, 10)
        try:
            z = json.loads(b); print("   ", {k: w for k, w in z.items() if k not in ("content",)} if isinstance(z, dict) else len(z)); c = z.get("content") or z if isinstance(z, dict) else z; print("   ", json.dumps(c[0] if isinstance(c, list) and c else c, ensure_ascii=False)[:n])
        except Exception as e: print("   ?", e, b[:200])
    import time
    M = lambda a: int(time.mktime((a, 1, 1, 0, 0, 0, 0, 0, 0)) * 1000)
    for t in ("provisoire", "definitive"):
        j(A + f"portail/avisattributions?page=0&size=2&search=&type={t}&startedAt={M(2018)}&endedAt={M(2027)}"); j(A + f"portail/avisattributions?page=0&size=2&search=&type={t}&startedAt=-1&endedAt=-1", 300); j(A + f"portail/avisattributions/stat?search=&type={t}", 500)
    for u in ("portail/journaux?page=0&size=600&search=",):
        b = v(A + u, 10); J = json.loads(b)["content"]; F = [(z["title"], (z.get("attachedFile") or {}).get("size"), (z.get("attachedFile") or {}).get("url"), (z.get("publishedAt") or "")[:10]) for z in J]
        print(len(F), "Mo total", sum(f[1] or 0 for f in F) // 10**6, [(f[0][-8:], (f[1] or 0) // 10**6, f[3]) for f in F][::12])
        for f in [F[0], F[len(F) // 4], F[len(F) // 2], F[-5]]:
            b = v("https://api.marches-publics.bj/v2/" + f[2], 100)
            if b[:4] == b"%PDF":
                t = R._pdf_texte(b); print("  ##", f, len(b), len(t), "attributaire", len(re.findall(r"(?i)attributaire", t)), "IFU", len(re.findall(r"\b[0-9]{13}\b", t)), "pages", t.count("\f"))
                for m in list(re.finditer(r"(?i)attributaire", t))[2:12:4]: print("  ..", t[max(0, m.start() - 300):m.end() + 600])
