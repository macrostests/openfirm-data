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
    import socket, urllib.request
    vrai = urllib.request.urlopen
    def suivi(q, *a, **k):
        try:
            return vrai(q, *a, **k)
        except Exception as x:
            print("   ", getattr(q, "full_url", q), type(x).__name__, str(x)[:140]); raise
    urllib.request.urlopen = suivi
    etat = {}
    for h in "creationdentreprise.sn www.creationdentreprise.sn e-ninea.ansd.sn www.marchespublics.sn www.ansd.sn adepme.sn investinsenegal.com data.gouv.sn itie.sn artp.sn www.impotsetdomaines.gouv.sn rccm.sn".split():
        try:
            ip = socket.gethostbyname(h)
        except Exception as x:
            print(h, "DNS", x); etat[h] = "dns"; continue
        ok = R.permis(f"https://{h}/"); r = R.permis.__defaults__[0][f"https://{h}"]
        etat[h] = "illisible" if r.disallow_all else "regles"
        print(h, "DNS ok ; permis", ok, "; illisible", r.disallow_all, "; règles", str(r)[:300].replace("\n", " | "))
    v("https://www.data.gouv.fr/api/1/datasets/marches-publics-du-senegal-publies-par-l-armp/", 3500)
    v("https://ditp.sec.gouv.sn/", 800, 60, "liste|agr|entrep|doc|pdf")
    v("https://budget.sec.gouv.sn/", 800, 60, "liste|agr|entrep|doc|pdf|march")
    v("https://www.senelec.sn/marches", 800, 60, "attrib|fourn|march|pdf")
    v("https://cciad.sn/", 100, 90, "entrepr|annuaire|member|membre|liste|cciad.sn/[a-z-]+/$")
    v("https://arcop.sn/", 100, 90, "attrib|march|rapport|liste|exclu|noire|donn")
    v("https://www.dgid.sn/", 100, 80, "liste|entrep|ninea|contrib|publi|download")
    v("https://www.bmn.sn/", 100, 90, "entrep|liste|consult|agr|projet")
    v("https://www.vie-publique.sn/", 500, 90, "entre|soci|ninea|journal|robots|docum")
    v("https://oapi.int/publications/", 300, 60, "bopi|pdf")
    v("https://rccm.sn/", 600)
