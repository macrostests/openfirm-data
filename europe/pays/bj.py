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
    b = v("https://www.marches-publics.bj/1-es2015.28aef1a1c9645bc63cc0.js", 10); x = b.decode("utf8", "replace")
    b = v("https://www.marches-publics.bj/2-es2015.b35c9e8c0062469f1bc3.js", 10); x += b.decode("utf8", "replace")
    for m in list(re.finditer(r"\.(?:getAvisAttributions|getPvOuverture|filterAvisAttributions|getDocuments?|getJournaux|getListeRouge\w+)\(", x))[:10]: print("  C", x[max(0, m.start() - 500):m.end() + 300])
    for m in list(re.finditer(r"(?i)attributaire|adjudicataire|titulaire|montantattrib|raisonsociale", x))[:25]: print("  F", x[max(0, m.start() - 120):m.end() + 160].replace("\n", " "))
    A = "https://api.marches-publics.bj/v2/api/"; O = "https://api.marches-publics.bj/api/"
    def j(u, n=2500):
        b = v(u, 10)
        try:
            z = json.loads(b); print("   ", {k: w for k, w in z.items() if k not in ("content",)} if isinstance(z, dict) else len(z)); c = z.get("content") or z if isinstance(z, dict) else z; print("   ", json.dumps(c[0] if isinstance(c, list) and c else c, ensure_ascii=False)[:n])
        except Exception as e: print("   ?", e, b[:200])
    for t in ("provisoire", "PROVISOIRE", "definitive", "definitif", "DEFINITIF", "1", "0", "2", "attribution", ""):
        j(A + "portail/avisattributions?page=0&size=2&search=&type=" + t, 3500 if t in ("1", "provisoire") else 900)
    j(A + "portail/listerougefournisseurs?page=0&size=2&search="); j(A + "portail/pvouverture?page=0&size=2&search="); j(A + "portail/journaux?page=0&size=2&search="); j(A + "portail/appelsoffres?page=0&size=2&search=")
    j(O + "portail/avisattributions?page=0&size=2&search=&type=1"); j(O + "portail/homestats")
