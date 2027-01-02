"""Sonde des sources d'environnement, de sécurité des produits et de certification : statuts, tailles, colonnes, licences et liens seulement, jamais une ligne de données."""
import io, json, re, sys, time, urllib.parse, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
f = lambda x: re.sub("[0-9]", "9", re.sub("[A-Za-zÀ-ÿ]", "A", str(x)))[:24]


def lire(u, n=3_000_000):
    time.sleep(1)
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r:
        return r.status, r.headers.get("Content-Type"), r.headers.get("Content-Length"), r.read(n), r.geturl()


def struct(x, p=0):
    if isinstance(x, dict):
        return {k: struct(v, p + 1) for k, v in list(x.items())[:45]} if p < 4 else "{}"
    if isinstance(x, list):
        return [struct(x[0], p + 1)] if x else []
    return type(x).__name__


def L(u, m):    # liens d'une page
    s, t, n, b, g = lire(u); h = b.decode("utf-8", "replace")
    v = list(dict.fromkeys(x for x in re.findall(r"""(?:href|src|action)=["']([^"']+)""", h) + re.findall(r'https?://[^"\'\s<>\\]+', h) if re.search(m, x)))
    print("L", u, s, len(b), v[:45])
def H(u, *_):    # en-tête d'un fichier texte
    s, t, n, b, g = lire(u, 300_000)
    if b[:2] == b"PK" or b[:4] == b"%PDF" or b[:4] == b"\xd0\xcf\x11\xe0":
        print("H", u, s, t, n, "binaire", b[:4]); return
    x = b.decode("utf-8-sig", "replace") if b[1:2] != b"\0" else b.decode("utf-16", "replace")
    print("H", u, s, t, n, "colonnes :", x.split("\n", 1)[0][:1800], "; lignes vues", x.count("\n"))
def C(u, *_):    # fiche CKAN
    d = json.loads(lire(u)[3])["result"]
    for r in (d.get("results") or [d]) if isinstance(d, dict) else d:
        print("C", r.get("name"), "|", r.get("title"), "|", r.get("license_id"), r.get("license_title"), [(x.get("name"), x.get("format"), x.get("size"), x.get("url")) for x in r.get("resources", [])][:30])
def J(u, *_):
    s, t, n, b, g = lire(u); print("J", u, s, n, json.dumps(struct(json.loads(b)), ensure_ascii=False)[:3000])
def X(u, *_):    # classeur : feuilles et premières lignes d'en-tête (cellules de texte des 25 premières lignes, seulement celle qui a le plus de cellules)
    import openpyxl
    s, t, n, b, g = lire(u, 80_000_000); w = openpyxl.load_workbook(io.BytesIO(b), read_only=True)
    print("X", u, s, len(b))
    for z in w.worksheets[:12]:
        z.reset_dimensions(); R = []
        for i, r in enumerate(z.iter_rows(values_only=True)):
            if i < 25: R.append(r)
            elif i > 300000: break
        m = max((sum(c is not None for c in r) for r in R), default=0)
        k = next((i for i, r in enumerate(R) if m and sum(c is not None for c in r) >= 0.8 * m), None)
        if k is not None: print("  feuille", z.title, "ligne", k, [str(c)[:60] for c in R[k] if c is not None][:50], "formats :", [f(c) for c in (R[k + 1] if len(R) > k + 1 else []) if c is not None][:20])
def T(u, *_):    # texte d'une page de conditions
    s, t, n, b, g = lire(u); h = re.sub(r"<(script|style).*?</\1>", "", b.decode("utf-8", "replace"), flags=re.S); h = re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", h))
    print("T", u, s, [h[max(0, m.start() - 150):m.start() + 250] for m in re.finditer(r"(?i)licen[sc]e|reuse|re-use|lizenz|copyright|commercial", h)][:6])


def main(liste):
    for l in open(liste, encoding="utf-8"):
        p = l.strip().split(" ", 2)
        if len(p) < 2 or l[0] == "#": continue
        try: globals()[p[0]](p[1], p[2] if len(p) > 2 else ".")
        except Exception as e: print(p[0], p[1], "ERREUR", type(e).__name__, getattr(e, "code", ""), str(getattr(e, "reason", ""))[:80])
        sys.stdout.flush()


def bases():
    import duckdb, sys as _
    _.path.insert(0, "europe")
    from comptes import RACINE, SEAU, r2
    s3, c = r2(), duckdb.connect(); cc = set(); autres = {}
    for p in s3.get_paginator("list_objects_v2").paginate(Bucket=SEAU, Prefix=RACINE):
        for o in p.get("Contents", []):
            k = o["Key"][len(RACINE):].split("/")
            if k[-1] == "entreprises.parquet": cc.add(k[0])
            elif k[-1].endswith(".parquet"): autres.setdefault(k[0], []).append(k[-1][:-8])
    print("autres fichiers :", {k: v for k, v in autres.items() if not k.startswith("us-")})
    for x in sorted(cc):
        s3.download_file(SEAU, f"{RACINE}{x}/entreprises.parquet", "/tmp/e.parquet")
        k = {y[0] for y in c.execute("DESCRIBE SELECT * FROM '/tmp/e.parquet'").fetchall()}
        print(x, c.execute("SELECT count(*) FROM '/tmp/e.parquet'").fetchone()[0], sorted(k), c.execute("""SELECT regexp_replace(regexp_replace(CAST(numero AS VARCHAR), '[0-9]', '9', 'g'), '[A-Za-z]', 'A', 'g') f, count(*) FROM '/tmp/e.parquet' GROUP BY 1 ORDER BY 2 DESC LIMIT 3""").fetchall(), flush=True)


if __name__ == "__main__":
    bases() if sys.argv[1] == "bases" else main(sys.argv[1])
