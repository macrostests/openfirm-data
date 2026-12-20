"""OpenFirm Europe — sociétés ACTIVES par ville, géocodées avec des sources ouvertes (20.12.2026).

Pour chaque pays : lit _state/europe/<cc>/entreprises.parquet (R2), garde les actives, place chaque société par
  1) son code postal (GeoNames, fichiers « zip » par pays, CC BY 4.0), sinon
  2) le nom de sa ville (GeoNames cities1000, CC BY 4.0).
France : sièges actifs du stock des établissements Sirene (commune du siège) + centres des communes (geo.api.gouv.fr).
Sortie (comptes agrégés, aucune donnée personnelle) : europe/villes/<cc>.json = [[ville, lon, lat, n], ...] (600 premières)
et _state/europe/<cc>/villes.json dans R2. Le journal ne montre que des comptes.
"""
import io, json, os, re, sys, time, unicodedata, urllib.request, zipfile
import pandas as pd

UA = {"User-Agent": "OpenFirm/1.0 (+https://openfirm.ch; contact@openfirm.ch)"}
GARDER = 600


def get(url, timeout=900):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def s3():
    import boto3
    return boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
                        region_name="auto")


_villes = None
def villes_geonames():
    global _villes
    if _villes is None:
        b = get("https://download.geonames.org/export/dump/cities1000.zip")
        with zipfile.ZipFile(io.BytesIO(b)) as zf:
            _villes = pd.read_csv(zf.open("cities1000.txt"), sep="\t", header=None, dtype=str, quoting=3,
                                  usecols=[1, 2, 3, 4, 5, 7, 8, 14], names=["nom", "ascii", "autres", "lat", "lon", "code", "pays", "pop"])
        _villes = _villes[_villes["code"] != "PPLX"]   # pas les quartiers (Soho, Kallio…) : seulement les villes
        _villes["pop"] = pd.to_numeric(_villes["pop"], errors="coerce").fillna(0)
    return _villes


def postaux(cc):
    """GeoNames : code postal -> (lieu, lat, lon). Fichier complet si disponible (GB, CA, NL), sinon par pays."""
    iso = cc.split("-")[0].upper()   # « us-ny » -> US
    for nom in (f"{iso}_full.csv.zip", f"{iso}.zip"):
        try:
            b = get(f"https://download.geonames.org/export/zip/{nom}")
        except Exception:
            continue
        with zipfile.ZipFile(io.BytesIO(b)) as zf:
            f = [n for n in zf.namelist() if n.lower().endswith((".txt", ".csv")) and "readme" not in n.lower()][0]
            d = pd.read_csv(zf.open(f), sep="\t", header=None, dtype=str, quoting=3, usecols=[1, 2, 9, 10],
                            names=["cp", "lieu", "lat", "lon"])
        d["cle"] = d["cp"].str.upper().str.replace(r"\s+", "", regex=True)
        print(f"[{cc}] GeoNames {nom} : {len(d)} codes postaux", flush=True)
        return d.drop_duplicates("cle")
    return None


def agreger(cc, pts):
    """pts : DataFrame lieu, lat, lon (une ligne par société) -> [[ville, lon, lat, n]] des villes les plus remplies.
    Les quartiers et bureaux de poste (« Praha 1-Vinohrady », « Dublin 2 ») sont rattachés à la ville de plus de 15 000
    habitants la plus proche (moins de 15 km, GeoNames) ; sinon ils gardent leur nom."""
    import numpy as np
    if not len(pts):
        return [], 0
    pts = pts.dropna(subset=["lat", "lon"])
    pts = pts.assign(lat=pd.to_numeric(pts["lat"]), lon=pd.to_numeric(pts["lon"]))
    # même nom à des endroits éloignés (« Chūō » à Tokyo et à Osaka) : groupes séparés par carré d'un demi-degré
    pts = pts.assign(cle=pts["lieu"].astype(str) + "|" + (pts["lat"] * 2).round().astype(int).astype(str) + "|" + (pts["lon"] * 2).round().astype(int).astype(str))
    g = pts.groupby("cle").agg(lieu=("lieu", "first"), lat=("lat", "median"), lon=("lon", "median"), n=("lat", "size")).reset_index(drop=True)
    v = villes_geonames(); v = v[(v["pays"] == cc.split("-")[0].upper()) & (v["pop"] >= 15000)]
    if len(v):
        vl, vo = pd.to_numeric(v["lat"]).values, pd.to_numeric(v["lon"]).values
        noms = v["nom"].values
        ga, go = g["lat"].values, g["lon"].values
        dy = (ga[:, None] - vl[None, :]) * 111.0
        dx = (go[:, None] - vo[None, :]) * 111.0 * np.cos(np.radians(ga))[:, None]
        dist = np.hypot(dx, dy); j = dist.argmin(axis=1); proche = dist[np.arange(len(g)), j] < 15
        g["ville"] = np.where(proche, noms[j], g["lieu"])
        g["vlat"] = np.where(proche, vl[j], g["lat"]); g["vlon"] = np.where(proche, vo[j], g["lon"])
    else:
        g["ville"], g["vlat"], g["vlon"] = g["lieu"], g["lat"], g["lon"]
    h = g.groupby("ville").agg(lat=("vlat", "first"), lon=("vlon", "first"), n=("n", "sum")).sort_values("n", ascending=False)
    return [[str(k), round(float(r.lon), 4), round(float(r.lat), 4), int(r.n)] for k, r in h.head(GARDER).iterrows()], int(len(pts))


def pays(cli, cc):
    tmp = f"/tmp/{cc}.parquet"
    cli.download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", tmp)
    d = pd.read_parquet(tmp, columns=["statut", "code_postal", "ville"]); os.remove(tmp)
    if (d["statut"] == "actif").any():
        d = d[d["statut"] == "actif"]
    actives = len(d)   # registre sans statut (Argentine) : toutes les sociétés inscrites
    pc = postaux(cc)
    places = pd.DataFrame(columns=["lieu", "lat", "lon"])
    reste = d
    if pc is not None and d["code_postal"].notna().any():
        cle = d["code_postal"].fillna("").astype(str).str.upper().str.replace(r"\s+", "", regex=True)
        if cc.startswith("us-"):   # ZIP+4 -> 5 premiers chiffres
            cle = cle.str.replace(r"\D", "", regex=True).str[:5]
        elif cc not in ("gb", "ca", "ie", "sg", "nl"):   # codes numériques : « LV-1050 », « 110 00 » -> chiffres seulement
            cle = cle.str.replace(r"\D", "", regex=True)
            pc = pc.assign(cle=pc["cle"].str.replace(r"\D", "", regex=True)).drop_duplicates("cle")
        if cc == "ie":
            cle = cle.str[:3]
            pc = pc.assign(cle=pc["cle"].str[:3]).drop_duplicates("cle")
        m = cle.map(pc.set_index("cle")[["lieu", "lat", "lon"]].to_dict("index"))
        ok = m.notna()
        places = pd.DataFrame(list(m[ok]), columns=["lieu", "lat", "lon"])
        reste = d[~ok.values]
    if len(reste) and reste["ville"].notna().any():
        v = villes_geonames(); v = v[v["pays"] == cc.split("-")[0].upper()].sort_values("pop", ascending=False)
        idx, brut = {}, {}
        for r in v.itertuples():
            idx.setdefault(norm(r.ascii), (r.nom, r.lat, r.lon))
            for a in str(r.autres or "").split(","):   # autres noms (hébreu, chinois…)
                if a and a != "nan":
                    brut.setdefault(a.strip(), (r.nom, r.lat, r.lon))
        m = reste["ville"].map(lambda x: idx.get(norm(x)) or brut.get(str(x).strip()))
        ok = m.notna()
        places = pd.concat([places, pd.DataFrame([{"lieu": a, "lat": b, "lon": c} for a, b, c in m[ok]])], ignore_index=True)
    out, places_n = agreger(cc, places)
    return out, {"actives": actives, "placees": places_n}


def france(cli):
    meta = json.loads(get("https://www.data.gouv.fr/api/1/datasets/5b7ffc618b4c4169d30727e0/"))
    res = [r for r in meta["resources"] if "etablissement" in (r.get("title", "") + r.get("url", "")).lower().replace(" ", "")
           and "histori" not in (r.get("title", "") + r.get("url", "")).lower() and r.get("url", "").lower().endswith(".parquet")
           and "lien" not in r.get("url", "").lower()]
    u = lambda r: (r.get("url", "") + " " + r.get("title", "")).lower().replace(" ", "")
    res = [r for r in meta["resources"] if r.get("url", "").lower().endswith(".parquet") and "stocketablissement" in u(r)
           and not any(x in u(r) for x in ("liens", "histori", "doublons"))]
    url = res[0]["url"]; z = "/tmp/fr_etab.parquet"
    print(f"[fr] fichier : {url.rsplit('/', 1)[-1]}", flush=True)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=3600) as r, open(z, "wb") as f:
        while True:
            b = r.read(1 << 22)
            if not b:
                break
            f.write(b)
    import pyarrow.parquet as pq
    pf = pq.ParquetFile(z); n = {}
    print(f"[fr] colonnes : {[c for c in pf.schema.names if 'iege' in c or 'tat' in c or 'ommune' in c]}", flush=True)
    for i in range(pf.num_row_groups):
        t = pf.read_row_group(i, columns=["etablissementSiege", "etatAdministratifEtablissement", "codeCommuneEtablissement"]).to_pandas()
        t = t[(t["etablissementSiege"].astype(str).str.lower().isin(["true", "1"])) & (t["etatAdministratifEtablissement"] == "A")]
        for k, v in t["codeCommuneEtablissement"].value_counts().items():
            n[k] = n.get(k, 0) + int(v)
    os.remove(z)
    com = json.loads(get("https://geo.api.gouv.fr/communes?fields=code,nom,centre&format=json&type=commune-actuelle,arrondissement-municipal"))
    c = {x["code"]: x for x in com if x.get("centre")}
    pts = []
    for k, v in n.items():
        if k in c:
            lon, lat = c[k]["centre"]["coordinates"]
            pts.append([c[k]["nom"], round(lon, 4), round(lat, 4), v])
    pts.sort(key=lambda x: -x[3])
    return pts[:GARDER], {"sieges_actifs": int(sum(n.values())), "places": int(sum(p[3] for p in pts))}


if __name__ == "__main__":
    cli = s3(); os.makedirs("europe/villes", exist_ok=True)
    for cc in sys.argv[1].split(","):
        try:
            out, st = france(cli) if cc == "fr" else pays(cli, cc)
            json.dump(out, open(f"europe/villes/{cc}.json", "w"), ensure_ascii=False, separators=(",", ":"))
            cli.put_object(Bucket="openfirm-site", Key=f"_state/europe/{cc}/villes.json", Body=json.dumps(out, ensure_ascii=False).encode())
            print(f"[{cc}] {json.dumps(st)} ; {len(out)} lieux gardés ; 1er : {out[0][0] if out else '-'} {out[0][3] if out else 0}", flush=True)
        except Exception as e:
            print(f"[{cc}] ÉCHEC : {type(e).__name__}: {str(e)[:200]}", flush=True)
