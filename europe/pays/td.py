"""Tchad : noms commerciaux publiés par l'OAPI (bulletin officiel), base d'avant."""
import re, io, html, urllib.parse


def voir(R, P, u, n=300, l=30, motif="."):
    try:
        c, e, b = P.lire(u, timeout=60, maxi=6000000)
    except R.Refus as x:
        print("REFUS", u, x); return b""
    except Exception as x:
        print("ERR", u, type(x).__name__, str(x)[:120]); return b""
    print("==", c, u, len(b), e.get("Content-Type"))
    if b[:4] == b"%PDF":
        try:
            t = R._pdf_texte(b); print("  PDF", t.count("\f"), "pages", len(t), "car"); print(t[:n])
        except Exception as x:
            print("  PDF ERR", str(x)[:100])
    else:
        x = b.decode("utf-8", "replace"); t = re.sub(r"(?s)<(script|style)\b.*?</\1>", " ", x)
        print("  T:", re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))[:n])
        L = list(dict.fromkeys(re.findall(r'(?:href|src|data)=["\']([^"\']+)["\']', x)))
        print("  L:", len(L), [q[:150] for q in L if re.search(motif, q, re.I) and not re.search(r"\.(css|js|png|jpe?g|svg|ico|woff2?)|wp-json|xmlrpc", q)][:l])
    return b


def base(R, cc):
    try:
        R.r2().download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet")
        print("BASE", cc, len(a), a.source.value_counts().to_dict(), a.statut.value_counts().to_dict(), a.individuelle.value_counts(dropna=False).to_dict())
    except Exception as x:
        print("BASE", cc, str(x)[:120])


def sonde(R):
    P = R.Poli()
    for cc in ("td", "cf", "sd", "ss"):
        base(R, cc)
    for p in ("", "page/2/", "page/3/"):
        b = voir(R, P, "https://oapi.int/category/bopi/noms-commerciaux/" + p, 400, 60, r"publication|BOPI|page/|\.pdf")
    x = b.decode("utf-8", "replace")
    voir(R, P, "https://oapi.int/category/bopi/", 200, 60, r"publication|\.pdf|archive|20\d\d")
    voir(R, P, "https://oapi.int/mentions-legales/", 2500, 5)
    voir(R, P, "https://oapi.int/", 200, 120, r"mention|condition|legal|bopi|recherche|base|search")
    b = voir(R, P, "https://oapi.int/wp-content/uploads/2026/08/BOPI_08NC2026.pdf", 100)
    if b:
        t = R._pdf_texte(b); i = t.find("183376"); print(t[i - 1500:i + 3500])
        print({k: len(re.findall(r"\(" + k + r"\)", t)) for k in ("TD", "CF", "BJ", "ML", "CI", "CM")})
    for u, m in (("https://anie.td/", "."), ("https://armp.td/", "."), ("https://www.armp.td/", "."), ("https://ocmp.td/", "."), ("https://finances.gouv.td/", "march|liste|entrep"), ("https://www.inseed.td/", "repert|entrep|rge"), ("https://cciama.td/", "."), ("https://ccima.td/", "."), ("https://itietchad.org/", "."), ("https://www.itie-tchad.org/", "."), ("https://dgi.td/", "."), ("https://impots.gouv.td/", ".")):
        voir(R, P, u, 250, 40, m)
