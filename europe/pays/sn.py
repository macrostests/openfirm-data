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
    chaines(R, ("e-ninea.ansd.sn", "annuaire.ansd.sn"))
    x = P.lire("https://e-ninea.ansd.sn/")[2].decode("utf-8", "replace")
    for m in re.finditer(r'(?s)<form action="/searchannuaire".*?</form>', x): print("FORM", re.sub(r"\s+", " ", re.sub(r'class="[^"]*"', "", m.group(0)))[:1500])
    for m in re.finditer(r"Qg9rnus", x): print("LIEN", re.sub(r"\s+", " ", x[max(0, m.start() - 400):m.start() + 400]))
    for m in re.finditer(r"(?s)<script(?![^>]*src)[^>]*>(.*?)</script>", x): print("SCRIPT", re.sub(r"\s+", " ", m.group(1))[:3000])
    i = x.find('id="consultation"'); print("CONSULT", texte(x[i:i + 9000].encode())[:1500])
    v("https://annuaire.ansd.sn/", 1500, 60)
    v("https://e-ninea.ansd.sn/search_annuaire", 1500, 60)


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
