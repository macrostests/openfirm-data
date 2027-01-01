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
    import io, csv, collections
    c, e, b = P.lire("https://api.github.com/repos/aliounedia/bce-data/git/trees/master?recursive=1"); print([(q["path"], q.get("size")) for q in json.loads(b)["tree"]])
    for q in ("README.md", "scripts/scraper.js"):
        v("https://raw.githubusercontent.com/aliounedia/bce-data/master/" + q, 5000)
    c, e, b = P.lire("https://raw.githubusercontent.com/aliounedia/bce-data/master/datas/data.csv"); print(c, len(b), b[:900].decode("utf-8", "replace"))
    l = b.decode("utf-8", "replace").splitlines(); print(len(l), "lignes ; milieu", l[len(l) // 2:len(l) // 2 + 4], "fin", l[-3:])
    print("virgules", collections.Counter(q.count(",") for q in l).most_common(8), "points-virgules", collections.Counter(q.count(";") for q in l).most_common(5), "remplacement", b.decode("utf-8", "replace").count("\ufffd"))
    c, e, b = P.lire("https://api.github.com/repos/aliounedia/bce-data/commits?path=datas/data.csv"); print([q["commit"]["committer"]["date"] for q in json.loads(b)][:5])
    c, e, b = P.lire("https://www.data.gouv.fr/api/1/datasets/marches-publics-du-senegal-publies-par-l-armp/"); j = json.loads(b)
    for r in j["resources"]:
        print({k: r.get(k) for k in ("title", "url", "latest", "filesize", "format", "description")})
        b = v(r["url"], 2500)
        if not b: b = v(r["latest"], 2500)
        print(b.count(b"\n"), "lignes")
