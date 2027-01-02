"""Sonde du lot « agréments » : statut, taille, colonnes, licence des registres d'agrément officiels. Jamais une ligne de données."""
import concurrent.futures as cf, csv, io, json, re, sys, time, urllib.parse, urllib.request, urllib.robotparser, zipfile, collections, os
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)", "Accept": "*/*"}
RB = {}


def permis(u):
    h = urllib.parse.urlsplit(u); b = f"{h.scheme}://{h.netloc}"
    if b not in RB:
        r = urllib.robotparser.RobotFileParser()
        try:
            r.parse(urllib.request.urlopen(urllib.request.Request(b + "/robots.txt", headers=UA), timeout=20).read().decode("utf-8", "replace").splitlines())
        except Exception:
            r.parse([])
        RB[b] = r
    return RB[b].can_fetch(UA["User-Agent"], u)


def ouvrir(u, n=None, t=60):
    if not permis(u):
        raise RuntimeError("robots.txt refuse")
    r = urllib.request.urlopen(urllib.request.Request(urllib.parse.quote(u, safe=":/?&=%#+,;@$*()!~'[]"), headers=UA), timeout=t)
    return r, r.read(n) if n else r.read()


masque = lambda x: re.sub(r"\d", "9", str(x))


def cles(d, p="", s=None, prof=0):
    s = s if s is not None else collections.OrderedDict()
    if prof > 5:
        return s
    if isinstance(d, dict):
        for k, v in d.items():
            s[p + masque(k)] = type(v).__name__
            cles(v, p + masque(k) + ".", s, prof + 1)
    elif isinstance(d, list) and d:
        s[p + "[]"] = len(d); cles(d[0], p + "[].", s, prof + 1)
    return s


def xlsx(b):
    import openpyxl
    for f in openpyxl.load_workbook(io.BytesIO(b), read_only=True).worksheets[:5]:
        f.reset_dimensions(); n, t = 0, None
        for l in f.iter_rows(values_only=True):
            n += 1
            if t is None and sum(x not in (None, "") for x in l) >= 3:
                t = [masque(x)[:40].replace("\n", " ") for x in l if x is not None]
        yield f.title, n, t


def entete(b, nom=""):
    if b[:4] == b"PK\x03\x04":
        try:
            z = zipfile.ZipFile(io.BytesIO(b))
        except zipfile.BadZipFile:
            return "zip (début seulement)"
        L = z.namelist()
        if any(x.startswith("xl/") for x in L):
            return "xlsx " + str(list(xlsx(b)))
        s = f"zip {len(L)} fichiers : "
        for x in L[:12]:
            s += f"\n      {x} {z.getinfo(x).file_size} "
            if re.search(r"(?i)\.(csv|txt|json|xml|dat|xlsx)$", x):
                with z.open(x) as f:
                    s += entete(f.read() if x.endswith("xlsx") else f.read(20000), x)[:900]
        return s
    if b[:4] == b"\xd0\xcf\x11\xe0":
        import xlrd
        w = xlrd.open_workbook(file_contents=b); r = []
        for f in w.sheets()[:4]:
            l = next((f.row_values(i) for i in range(f.nrows) if sum(x != "" for x in f.row_values(i)) >= 3), [])
            r.append((f.name, f.nrows, [masque(x)[:40] for x in l]))
        return "xls " + str(r)
    for e in ("utf-16" if b[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", "latin-1"):
        try:
            t = b.decode(e); break
        except UnicodeDecodeError as x:
            if x.start > len(b) - 6:
                t = b[:x.start].decode(e); break
    d = t.lstrip()[:1]
    if d in "[{":
        try:
            return "json " + str(dict(list(cles(json.loads(t)).items())[:70]))
        except ValueError:
            return "json coupé, clés " + str(list(dict.fromkeys(re.findall(r'"([A-Za-z_][\w .-]{0,50})"\s*:', t)))[:70])
    if d == "<":
        if "<html" in t[:3000].lower() or "<!doctype html" in t[:300].lower():
            return "HTML " + " ".join(re.sub(r"<[^>]+>", " ", (re.search(r"(?is)<title.*?</title>", t) or [""])[0]).split())[:120]
        return "xml balises " + str(list(dict.fromkeys(re.findall(r"<([\w:.-]+)", t)))[:60])
    return f"texte, {t.count(chr(10))} lignes, en-tête : " + masque(t.split("\n")[0])[:900]


def un(l):
    genre, _, r = l.partition(" "); r = r.strip()
    try:
        if genre == "T":    # tête de fichier
            x, b = ouvrir(r)
            return f"{x.status} {x.headers.get('Content-Type')} {len(b)} octets, maj {x.headers.get('Last-Modified')} ; {entete(b)}"
        if genre == "D":    # début seulement (gros fichier)
            x, b = ouvrir(r, 60000)
            return f"{x.status} {x.headers.get('Content-Type')} taille {x.headers.get('Content-Length')} ; {entete(b)}"
        if genre == "L":    # liens d'une page
            u, _, m = r.partition(" "); x, b = ouvrir(u); t = b.decode("utf-8", "replace").replace("&amp;", "&")
            L = list(dict.fromkeys(h for h in re.findall(r"""(?:href|src|action|data-[\w-]+|value)=["']?([^"' >]+)""", t) if re.search(m or r"(?i)\.(csv|xlsx?|ods|zip|json|xml|txt)($|\?)", h)))
            return f"{x.status} {len(b)} octets, {len(L)} liens : " + "\n      ".join([""] + [y[:230] for y in L[:25]])
        if genre == "M":    # passages sur les conditions d'utilisation
            u, _, m = r.partition(" "); x, b = ouvrir(u); t = " ".join(re.sub(r"(?s)<(script|style).*?</\1>|<[^>]+>", " ", b.decode("utf-8", "replace")).split())
            return f"{x.status} : " + " ## ".join(t[max(0, y.start() - 150):y.end() + 250] for y in list(re.finditer(m, t))[:4])
        if genre == "C":    # catalogue CKAN
            b0, _, q = r.partition(" "); x, b = ouvrir(f"{b0}/api/3/action/package_search?rows=8&q=" + urllib.parse.quote(q)); j = json.loads(b)["result"]
            return f"{j['count']} jeux" + "".join(f"\n   - {str(p.get('title'))[:90]} | {p.get('license_id') or p.get('license_title')} | {str(p.get('metadata_modified'))[:10]}" + "".join(f"\n        {str(y.get('format'))[:8]} {y.get('url')}"[:240] for y in p.get("resources", [])[:5]) for p in j["results"])
        if genre == "S":    # catalogue Socrata : domaine, recherche
            d, _, q = r.partition(" "); x, b = ouvrir(f"https://api.us.socrata.com/api/catalog/v1?only=datasets&limit=8&domains={d}&q=" + urllib.parse.quote(q))
            return "".join(f"\n   - {p['resource']['id']} {p['resource']['name'][:80]} maj {p['resource']['data_updated_at'][:10]} | {p['metadata'].get('license')} | {p['resource']['columns_field_name'][:45]}" for p in json.loads(b)["results"])
        if genre == "F":    # data.gouv.fr
            x, b = ouvrir("https://www.data.gouv.fr/api/1/datasets/?page_size=5&q=" + urllib.parse.quote(r))
            return "".join(f"\n   - {p['title'][:90]} | {p['license']} | {p['last_modified'][:10]} | {(p.get('organization') or {}).get('name')}" + "".join(f"\n        {y.get('format')} {y['url'][:200]}" for y in p["resources"][:4]) for p in json.loads(b)["data"])
    except Exception as e:
        return f"ECHEC {type(e).__name__} {getattr(e, 'code', '')} {str(e)[:120] if not isinstance(e, ValueError) else ''}"


def bases():
    import duckdb; sys.path.insert(0, "europe")
    from comptes import RACINE, SEAU, r2
    s3, c = r2(), duckdb.connect()
    K = [(o["Key"][len(RACINE):], o["Size"]) for p in s3.get_paginator("list_objects_v2").paginate(Bucket=SEAU, Prefix=RACINE) for o in p.get("Contents", [])]
    print("## compléments :", [k for k, _ in K if "/complements/" in k and k.endswith(".parquet")])
    print("## autres :", collections.Counter(k.split("/")[-1] for k, _ in K if "/complements/" not in k).most_common(40))
    for k, n in K:
        if k.endswith("/entreprises.parquet"):
            try:
                s3.download_file(SEAU, RACINE + k, "/tmp/b.parquet"); q = "read_parquet('/tmp/b.parquet')"
                col = [x[0] for x in c.execute(f"DESCRIBE SELECT * FROM {q}").fetchall()]
                f = "regexp_replace(regexp_replace(CAST(numero AS VARCHAR), '[0-9]', '9', 'g'), '[A-Za-z]', 'A', 'g')"
                print("##", k.split("/")[0], c.execute(f"SELECT count(*), count(numero) FROM {q}").fetchone(), [a for a, _ in c.execute(f"SELECT {f}, count(*) FROM {q} GROUP BY 1 ORDER BY 2 DESC LIMIT 3").fetchall()],
                      [x for x in col if x not in ("id", "pays", "numero", "nom", "statut")], flush=True)
            except Exception as e:
                print("##", k, type(e).__name__, flush=True)


if sys.argv[1] == "bases":
    bases()
else:
    L = [l.strip() for l in open("sonde/agrements.txt", encoding="utf-8") if l.strip() and l[0] != "#"]
    G = collections.OrderedDict()
    for l in L:    # une demande à la fois par site
        p = l.split(); G.setdefault("fr" if p[0] == "F" else "soc" if p[0] == "S" else urllib.parse.urlsplit(p[1]).netloc, []).append(l)
    def suite(g):
        R = []
        for l in g:
            R.append(f"#### {l[:200]}\n   {un(l)}"); time.sleep(1.5)
        return "\n".join(R)
    with cf.ThreadPoolExecutor(12) as p:
        for x in p.map(suite, G.values()):
            print(x, flush=True)
