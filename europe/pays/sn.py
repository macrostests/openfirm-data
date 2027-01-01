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
    ip = json.loads(P.lire("https://api.ipify.org?format=json")[2])["ip"]; print("adresse du serveur lue", len(ip))   # la page envoie l'adresse du visiteur : la nôtre, telle quelle
    import time
    U = "https://e-ninea.ansd.sn/searchannuaire"
    def rech(q, page=None):
        t = time.time()
        try:
            c, e, b = P.lire(U + "?" + urllib.parse.urlencode({"recherche": q, "page": page})) if page else P.lire(U, urllib.parse.urlencode({"recherche": q, "data": ip}).encode(), {"Content-Type": "application/x-www-form-urlencoded"}, 120)
        except R.Refus: raise
        except Exception as x:
            print("ERR", q, page, type(x).__name__, str(x)[:100], f"{time.time() - t:.1f}s"); return ""
        x = b.decode("utf-8", "replace"); y = texte(b); n = re.search(r"([\d\s.,]+) rés\.", y); pg = re.search(r"page (\d+) / (\d+)", y)
        L = [[texte(k.encode()) for k in re.findall(r"(?s)<t[hd][^>]*>(.*?)</t[hd]>", l)] for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)][1:]
        print("==", repr(q), page, c, len(b), f"{time.time() - t:.1f}s", "résultats", n and n.group(1).strip(), "pages", pg and pg.groups(), "lignes", len(L), "morales", sum("Personne morale" in str(l) for l in L), "physiques", sum("Personne physique" in str(l) for l in L), "premiers NINEA", [l[2] for l in L[:2] if len(l) > 2], "statuts", sorted({l[-1] for l in L}))
        return x
    x = rech("ALBERTO & THIAO")
    for m in list(re.finditer(r"(?s)<tr\b.*?</tr>", x))[1:2]: print("TR", re.sub(r"\s+", " ", re.sub(r'(class|style)="[^"]*"', "", m.group(0)))[:3000])
    i = x.find("ALBERTO", x.find("</table>")); print("APRES", re.sub(r"\s+", " ", re.sub(r'(class|style)="[^"]*"', "", x[i - 1500:i + 2500])) if i > 0 else None)
    for m in re.finditer(r"(?s)<script(?![^>]*src)[^>]*>(.*?)</script>", x): print("SCRIPT", re.sub(r"\s+", " ", m.group(1))[:1200])
    k = texte(x.encode()); print("FIN", k[k.find("Affichage"):][:700])
    for q in ("SN DKR 2012 B", "SN DKR 2012 B 29", "DKR 2012 B 2", "2012 B 2983", "SARL", "SUARL", "00453", "0045314", "SN THS 2015 B", "SN DKR 2012 C", "SENEGAL"): rech(q)
    rech("SENEGAL SARL", 10); rech("SENEGAL SARL", 11); rech("SARL", 2); rech("SARL", 200)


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
