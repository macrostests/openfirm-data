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


def fichiers(R, P):   # bulletins « Noms commerciaux » de l'OAPI
    import json
    M = {}
    for q in ("NC", "BOPI"):
        for p in range(1, 9):
            c, e, b = P.lire("https://oapi.int/wp-json/wp/v2/media?per_page=100&media_type=application&_fields=source_url,date&search=" + q + f"&page={p}")
            if c != 200:
                break
            j = json.loads(b); M.update({d["source_url"]: d["date"][:10] for d in j})
            if len(j) < 100:
                break
    return {u: d for u, d in M.items() if re.search(r"(?i)NC", u.rsplit("/", 1)[1]) and re.search(r"(?i)bopi|\d+_?NC", u.rsplit("/", 1)[1])}


def sonde(R):
    import collections
    P = R.Poli(); F = fichiers(R, P); print(len(F), sorted(u.split("uploads/")[1] for u in F)); T = collections.Counter()
    for u in sorted(F):
        try:
            c, e, b = P.lire(u, timeout=300); t = R._pdf_texte(b) if b[:4] == b"%PDF" else ""
        except R.Refus as x:
            print(x); break
        except Exception as x:
            print("ERR", u, str(x)[:100]); continue
        k = collections.Counter(re.findall(r"\((TD|CF|BJ|BF|CM|CG|CI|GA|GN|GW|GQ|ML|MR|NE|SN|TG|KM)\)", t)); T.update(k); n = len(re.findall(r"(?i)N. d.enregistrement", t))
        print(u.split("uploads/")[1], len(b), "car", len(t), "enr", n, "lieu Tchad", len(re.findall(r"activités\s*:\s*Tchad", t)), "lieu RCA", len(re.findall(r"activités\s*:\s*(?:République\s+)?centrafri", t, re.I)), dict(k.most_common(4)), [re.sub(r"\s+", " ", q) for q in re.findall(r"De\s+\d+\s+à\s+\d+", t)][:1])
    print(T)
