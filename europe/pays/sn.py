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
    for q in ("SNDKR2012B2983", "SN DKR 2012 B 2983", "SNDKR2012B29", "SN.DKR.2020.B.1234", "SAHEL BTP", "SENEGAL SARL"):
        t = time.time()
        try:
            c, e, b = P.lire("https://e-ninea.ansd.sn/searchannuaire", urllib.parse.urlencode({"recherche": q, "data": ip}).encode(), {"Content-Type": "application/x-www-form-urlencoded"}, 90)
        except R.Refus as x:
            print("REFUS", x); break
        except Exception as x:
            print("ERR", q, type(x).__name__, x); continue
        x = b.decode("utf-8", "replace"); m = re.search(r"(?s)<(main|body)\b.*", x); y = texte(m.group(0).encode() if m else b)
        L = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x); print("==", q, c, len(b), f"{time.time() - t:.1f}s", "lignes de tableau", len(L), "captcha", "captcha" in x.lower(), "liens", [u for u in dict.fromkeys(re.findall(r'(?:href|action)="([^"#]+)"', x)) if "http" not in u][:15])
        for l in L[:3]: print("   ", [texte(k.encode())[:80] for k in re.findall(r"(?s)<t[hd][^>]*>(.*?)</t[hd]>", l)])
        k = re.search(r"(?i)r[ée]sultat|aucun|trouv", y); print("   T", y[max(0, k.start() - 100) if k else 0:][:500])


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
