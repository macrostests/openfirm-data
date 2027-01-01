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
    v("https://raw.githubusercontent.com/aliounedia/bce-data/master/datapackage.json", 3000)
    v("https://raw.githubusercontent.com/aliounedia/bce-data/master/scripts/app.js", 3500)
    v("https://api.github.com/repos/aliounedia/bce-data/git/trees/master?recursive=1", 3000)
    for u in ("https://e-ninea.ansd.sn/", "https://eninea.ansd.sn/", "https://www.ninea.sn/", "https://creationdentreprise.sn/", "https://www.creationdentreprise.sn/", "https://www.marchespublics.sn/", "http://www.marchespublics.sn/", "https://www.arcop.sn/",
              "https://www.ansd.sn/", "https://www.dgid.sn/", "https://www.impotsetdomaines.gouv.sn/", "https://www.cciad.sn/", "https://cciad.sn/", "https://adepme.sn/", "https://investinsenegal.com/", "https://data.gouv.sn/", "https://senegal.opendataforafrica.org/", "https://senegal.revenuesystems.org/", "https://portals.landfolio.com/senegal/", "https://itie.sn/", "https://artp.sn/", "https://rccm.ohada.org/", "https://www.infoproff.com/en/open-data/senegal/199/business-register-in-senegal", "https://bmn.sn/", "https://www.seco.sn/"):
        v(u)
