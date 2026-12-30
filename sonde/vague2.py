"""Troisième vague : adresses, formats et colonnes des jeux ouverts par pays. Noms de colonnes et tailles seulement, jamais une valeur."""
import concurrent.futures as cf, io, json, re, urllib.parse, urllib.request, zipfile
UA = {"User-Agent": "OpenFirm/1.0 (+https://openfirm.ch; contact@openfirm.ch)"}


def ouvrir(u, t=60):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t)


def entete(u):
    r = ouvrir(u); b = r.read(60000); h = r.headers
    base = f"{h.get('Content-Type')} {int(h.get('Content-Length') or 0) // 1000} ko"
    if b[:2] == b"PK":
        if int(h.get("Content-Length") or 0) < 150e6:
            z = zipfile.ZipFile(io.BytesIO(b + r.read())); n = z.namelist()
            m = next((x for x in n if x.lower().endswith((".csv", ".txt"))), None)
            l = z.open(m).readline() if m else b""
            return base + f" zip {n[:4]} ({len(n)}) | " + propre(l)
        return base + " archive"
    return base + " | " + propre(b.split(b"\n", 1)[0])


def propre(b):
    for e in ("utf-8-sig", "latin-1"):
        try:
            l = b.decode(e).strip(); break
        except UnicodeDecodeError:
            continue
    return l[:900] if not re.search(r"\d{6}", l) else "première ligne avec des chiffres, non montrée"


def liens(u, motif):
    b = ouvrir(u).read(3000000).decode("utf-8", "replace")
    return sorted({x for x in re.findall(r'(?:href|src)="([^"]+)"', b) if re.search(motif, x, re.I)})[:40]


def ckan(base, q):
    j = json.loads(ouvrir(f"{base}/api/3/action/package_search?rows=8&q={urllib.parse.quote(q)}").read())["result"]
    return [(p["name"], p.get("license_id"), [(r.get("format"), r.get("url")) for r in p["resources"]][-5:]) for p in j["results"]]


def datagouv(q):
    j = json.loads(ouvrir(f"https://www.data.gouv.fr/api/1/datasets/?page_size=5&q={urllib.parse.quote(q)}").read())
    return [(d["title"], d["license"], [(r["format"], r["url"]) for r in d["resources"]][:4]) for d in j["data"]]


V = "https://vardefulla-datamangder.bolagsverket.se/arsredovisningar-bulkfiler"
def membres(u, n=3):
    """Archive lue en entier : noms des fichiers et colonnes."""
    z = zipfile.ZipFile(io.BytesIO(ouvrir(u, 170).read())); r = []
    for m in z.namelist()[:n]:
        l = z.open(m).read(1500)
        r.append((m, z.getinfo(m).file_size, propre(l.split(b"\n", 1)[0]) if m.lower().endswith((".csv", ".txt")) else re.findall(rb"<([A-Za-z_][\w]*)", l)[:40]))
    return len(z.namelist()), r


UAZ = "https://data.gov.ua/dataset/6456ef0c-985c-4bb7-bf9d-16831161b416/resource/"
def ua_noms(b, prof=0):
    """Dans une archive de l'archive : noms d'éléments XML et nombre de fichiers, jamais une valeur."""
    z = zipfile.ZipFile(io.BytesIO(b)); n = z.namelist(); m = next((x for x in n if x.lower().endswith((".xml", ".csv", ".txt", ".zip"))), n[0]); t = z.read(m)
    if m.lower().endswith(".zip") and prof < 3:
        return [len(n)] + ua_noms(t, prof + 1)
    ext = m.rsplit(".", 1)[-1]
    return [len(n), ext, len(t), propre(t.split(b"\n", 1)[0])[:1500] if ext != "xml" else sorted(set(x.decode() for x in re.findall(rb"<([A-Za-z_]\w*)", t)))]


def ua_25():
    z = zipfile.ZipFile(io.BytesIO(ouvrir(UAZ + "fe3f6731-8a79-463b-b3af-03811d7a0e26/download/fin_zvit_2025_ric_2026-01-01_2026-12-15.zip", 170).read()))
    return [(m[-12:], z.getinfo(m).file_size, ua_noms(z.read(m))) for m in z.namelist()]


def ua_desc():
    z = zipfile.ZipFile(io.BytesIO(ouvrir(UAZ + "a499461d-4765-4298-8e06-8ecfbf2a2f80/download/opis_strukturi-poliv-do-form-fin_zvitnosti.zip", 170).read()))
    return [(m.encode("cp437", "replace").decode("cp866", "replace") if not m.isascii() else m, z.getinfo(m).file_size) for m in z.namelist()]


def ua_liste():
    return [(r["name"][:60], r["url"].split("/resource/")[1], r.get("size")) for r in json.loads(ouvrir("https://data.gov.ua/api/3/action/package_show?id=7436ae83-dfc1-4836-9962-8af3e831c522").read())["result"]["resources"]][11:]


def ua_22():
    return ua_noms(ouvrir(UAZ + "1e93dd50-f137-43f1-a165-6d7fd8f2c329/download/f-i_ric_2022.zip", 170).read())


S = {"ua-25": ua_25, "ua-desc": ua_desc, "ua-liste": ua_liste, "ua-22": ua_22,
     "ua-22m": lambda: ua_noms(ouvrir(UAZ + "4d214aeb-b9ae-4d80-a220-3b585bf1e90c/download/f-i-ms-ii-ms_ric_2022.zip", 170).read())
}


def un(k):
    try:
        return k, str(S[k]())[:14000]
    except Exception as e:
        return k, f"{type(e).__name__} {str(e)[:200]}"


with cf.ThreadPoolExecutor(12) as p:
    for k, v in p.map(un, S):
        print(f"@{k} | {v}", flush=True)
