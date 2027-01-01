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
    import json, collections
    P = R.Poli(); M = {}
    print("ROBOTS", voir(R, P, "https://oapi.int/robots.txt", 600)[:600])
    for q in ("NC", "BOPI", "noms commerciaux", "nom commercial"):
        for p in range(1, 9):
            try:
                c, e, b = P.lire("https://oapi.int/wp-json/wp/v2/media?per_page=100&media_type=application&_fields=source_url,date&search=" + urllib.parse.quote(q) + f"&page={p}")
            except Exception as x:
                print("MEDIA", q, p, str(x)[:150]); break
            if c != 200:
                print("MEDIA", q, p, c); break
            j = json.loads(b); M.update({d["source_url"]: d["date"][:10] for d in j}); print("MEDIA", q, p, len(j), e.get("X-WP-Total"))
            if len(j) < 100:
                break
    print(len(M), [(u.split("uploads/")[1], M[u]) for u in M if re.search(r"NC|nom", u.rsplit("/", 1)[1], re.I)])
    print("AUTRES", [u.split("uploads/")[1] for u in M if not re.search(r"NC|nom|MQ|BR|DM", u.rsplit("/", 1)[1])][:80])
    voir(R, P, "https://oapi.int/media/publications/", 800, 80, r"NC|nom|archiv|publication|pdf")
    for a in range(2016, 2025):
        voir(R, P, f"https://oapi.int/{a}/12/", 100, 20, r"nc-|nom|bopi")
    voir(R, P, "https://www.inseed.td/index.php", 200, 40)
    for u in ("https://anie.td/guichet-unique", "https://anie.td/documentheque", "https://anie-guce.td/"):
        voir(R, P, u, 1200, 60)
