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


def norm_brut(s):
    """Noms en écriture non latine : sans accents, en majuscules (« Λευκωσία » = « ΛΕΥΚΩΣΙΑ »)."""
    s = unicodedata.normalize("NFKD", str(s or "").strip())
    return "".join(ch for ch in s if not unicodedata.combining(ch)).upper().replace("ک", "ك").replace("ی", "ي").replace("ى", "ي")   # 31.12 : lettres persanes et arabes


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
                                  usecols=[1, 2, 3, 4, 5, 7, 8, 10, 14], names=["nom", "ascii", "autres", "lat", "lon", "code", "pays", "adm1", "pop"])
        global _quartiers; _quartiers = _villes[_villes["code"] == "PPLX"]
        _villes = _villes[_villes["code"] != "PPLX"]   # pas les quartiers (Soho, Kallio…) : seulement les villes
        _villes["pop"] = pd.to_numeric(_villes["pop"], errors="coerce").fillna(0)
    return _villes


def ubigeo_pe():
    """Pérou : code UBIGEO (INEI, 6 chiffres) -> chef-lieu de la province, avec ses coordonnées. Table ouverte
    jmcastagnetto/ubigeo-peru-aumentado (codes INEI, coordonnées des chefs-lieux)."""
    b = get("https://raw.githubusercontent.com/jmcastagnetto/ubigeo-peru-aumentado/main/ubigeo_distrito.csv")
    t = pd.read_csv(io.BytesIO(b), dtype=str)
    t["prov"] = t["inei"].str[:4]
    chef = t[t["distrito"] == t["provincia"]].drop_duplicates("prov").set_index("prov")
    t["lieu"] = t["provincia"].str.title()
    t["lat"] = t["prov"].map(chef["latitude"]).fillna(t["latitude"])
    t["lon"] = t["prov"].map(chef["longitude"]).fillna(t["longitude"])
    t["cle"] = t["inei"]
    print(f"[pe] UBIGEO : {len(t)} districts", flush=True)
    return t[["cle", "lieu", "lat", "lon"]].drop_duplicates("cle")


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
            d = pd.read_csv(zf.open(f), sep="\t", header=None, dtype=str, quoting=3, usecols=[1, 2, 4, 9, 10],
                            names=["cp", "lieu", "etat", "lat", "lon"])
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
    if cc in ("pe", "gu"):   # Guam : villages proches les uns des autres ; Pérou : déjà les chefs-lieux de province : pas de rattachement (Cusco serait pris pour « Santiago »)
        v = v.iloc[0:0]
    us = cc.startswith("us-")
    if us:   # 1.01.2027 : rattachement aux villes de l'État seulement (Jersey City et Hoboken partaient à New York)
        grandes = set(v["nom"][(v["adm1"] == cc[3:].upper()) | (v["pop"] >= 100000)]); v = v[v["adm1"] == cc[3:].upper()]
    if len(v):
        vl, vo = pd.to_numeric(v["lat"]).values, pd.to_numeric(v["lon"]).values
        noms = v["nom"].values
        ga, go = g["lat"].values, g["lon"].values
        dy = (ga[:, None] - vl[None, :]) * 111.0
        dx = (go[:, None] - vo[None, :]) * 111.0 * np.cos(np.radians(ga))[:, None]
        dist = np.hypot(dx, dy); j = dist.argmin(axis=1); proche = dist[np.arange(len(g)), j] < 15
        # 20.12 : une ville au moins 10 fois plus peuplée à moins de 10 km l'emporte sur la plus proche
        # (les codes postaux de Chișinău tombaient sur Durlești ou Codru, deux communes de sa banlieue).
        pop = v["pop"].values.astype(float)
        score = np.where(dist < 10, pop[None, :], 0.0); k = score.argmax(axis=1)
        plus_grande = (score[np.arange(len(g)), k] >= 10 * pop[j])
        if us:
            plus_grande &= ~g["lieu"].isin(grandes).values; proche &= ~g["lieu"].isin(grandes).values
        j = np.where(plus_grande, k, j)
        if us:   # un code postal de Houston porte déjà le nom de la ville : ramené au centre de la ville, même à 50 km
            rang = {}
            for q, n_ in enumerate(noms):
                rang.setdefault(n_, q)
            meme = np.array([rang.get(x, -1) for x in g["lieu"]]); ok_ = (meme >= 0) & (dist[np.arange(len(g)), np.maximum(meme, 0)] < 60); j = np.where(ok_, meme, j); proche = proche | ok_
        g["ville"] = np.where(proche, noms[j], g["lieu"])
        g["vlat"] = np.where(proche, vl[j], g["lat"]); g["vlon"] = np.where(proche, vo[j], g["lon"])
    else:
        g["ville"], g["vlat"], g["vlon"] = g["lieu"], g["lat"], g["lon"]
    if cc.startswith("us-"):   # 1.01.2027 : deux villes de même nom dans deux États ne sont plus réunies
        h = g.assign(a=g["vlat"].round(), o=g["vlon"].round()).groupby(["ville", "a", "o"]).agg(lat=("vlat", "first"), lon=("vlon", "first"), n=("n", "sum")).sort_values("n", ascending=False).reset_index().set_index("ville")
    else:
        h = g.groupby("ville").agg(lat=("vlat", "first"), lon=("vlon", "first"), n=("n", "sum")).sort_values("n", ascending=False)
    return [[str(k), round(float(r.lon), 4), round(float(r.lat), 4), int(r.n)] for k, r in h.head(GARDER).iterrows()], int(len(pts))


def pays(cli, cc):
    tmp = f"/tmp/{cc}.parquet"
    cli.download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", tmp)
    d = pd.read_parquet(tmp, columns=["statut", "code_postal", "ville"]); os.remove(tmp)
    if (d["statut"] == "actif").mean() > 0.1:   # 22.12 : Togo, statut connu seulement pour les quelques sociétés ajoutées par GLEIF
        d = d[d["statut"] == "actif"]
    actives = len(d)   # registre sans statut (Argentine) : toutes les sociétés inscrites
    pc = ubigeo_pe() if cc == "pe" else postaux(cc)
    if cc == "tc":   # un seul code postal pour tout le territoire : le nom de la ville est plus précis
        d = d.assign(code_postal=None)
    if cc == "tw":   # adresse complète en chinois : la ville ou le comté est au début (« 臺北市大安區… »)
        d = d.assign(ville=d["ville"].fillna("").astype(str).str.extract(r"^(.{2}[市縣])", expand=False).str.replace("台", "臺"))
    if cc == "ba":   # « Sarajevo Dio » (partie de Sarajevo) -> Sarajevo, pour la carte seulement
        d = d.assign(ville=d["ville"].fillna("").astype(str).str.replace(r"\s+(Dio|dio|Grad)$", "", regex=True))
    if cc == "uz":   # « Buxoro shahri », « Andijon viloyati » -> nom seul ; région sans district -> chef-lieu, pour la carte seulement
        d = d.assign(ville=d["ville"].fillna("").astype(str).str.replace(r"\s+(shahri|shahar|tumani|tuman|viloyati|sh\.?|t\.?)$", "", regex=True).str.strip().replace({"Qashqadaryo": "Qarshi", "Buxoro": "Bukhara", "Andijon": "Andijon", "Jizzax": "Jizzax", "Navoiy": "Navoiy"}))
    if cc == "sb":   # quartiers d'Honiara
        d = d.assign(ville=d["ville"].replace({"East Honiara": "Honiara", "Central Honiara": "Honiara", "West Honiara": "Honiara", "Point Cruz": "Honiara", "Burns Creek": "Honiara", "Ranadi": "Honiara", "Henderson": "Honiara"}))
    if cc == "so":   # quartiers de la capitale -> Mogadiscio, pour la carte seulement
        MQ = {"Hodan", "Wadajir", "Waberi", "H/Wadaag", "Hawl Wadaag", "Howlwadaag", "Wardigley", "Warta Nabada", "Hamar Weyne", "Xamar Weyne", "Hamar Jajab", "Xamar Jajab", "Karaan", "Yaqshid", "Shangani", "Shibis", "Bondhere", "Abdiaziz", "Heliwa", "Kaxda", "Dharkenley", "Dayniile", "Daynile", "Banaadir", "H/Weyne", "Bondere", "hodan", "Karan", "H/Jajab"}
        d = d.assign(ville=d["ville"].map(lambda v: "Mogadishu" if str(v or "").strip() in MQ else v))
    if cc == "cl":   # communes de l'agglomération absentes de la liste des lieux -> Santiago, pour la carte seulement
        GS = {"Las Condes", "Nunoa", "Ñuñoa", "Est Central", "Vitacura", "Lo Barnechea", "San Miguel", "Recoleta", "Pudahuel", "La Reina", "Estacion Central", "Independencia", "La Cisterna", "Cerro Navia", "Conchali", "El Bosque",
              "Huechuraba", "La Granja", "La Pintana", "Lo Espejo", "Lo Prado", "Macul", "Pedro Aguirre Cerda", "Penalolen", "Peñalolen", "Providencia", "Quilicura", "Quinta Normal", "Renca", "San Joaquin", "San Ramon", "Cerrillos", "La Florida"}
        d = d.assign(ville=d["ville"].map(lambda v: "Santiago" if str(v or "").strip() in GS else v))
    if cc == "la":   # province -> son chef-lieu, pour la carte seulement
        LA = {"Vientiane Capital": "Vientiane", "Luangprabang": "Luang Prabang", "Vientiane": "Phonhong", "Xayabury": "Xayabury", "Champasack": "Pakse", "Xiengkhuang": "Phonsavan", "Savannakhet": "Savannakhet", "Bokeo": "Ban Houayxay", "Luangnamtha": "Luang Namtha", "Borikhamxay": "Pakxan", "Khammuane": "Thakhek",
              "Oudomxay": "Muang Xay", "Huaphanh": "Xam Neua", "Saravane": "Salavan", "Phongsaly": "Phongsali", "Xaysomboun": "Anouvong", "Attapeu": "Attapeu", "Sekong": "Lamam"}
        d = d.assign(ville=d["ville"].map(lambda v: LA.get(str(v or "").strip(), v)))
    if cc == "iq":   # gouvernorat -> son chef-lieu, pour la carte seulement
        IQ = {"بغداد": "Baghdad", "البصرة": "Al Basrah", "بصرة": "Al Basrah", "نينوى": "Mosul", "الموصل": "Mosul", "موصل": "Mosul", "اربيل": "Erbil", "أربيل": "Erbil", "كركوك": "Kirkuk", "التاميم": "Kirkuk", "النجف": "Najaf", "نجف": "Najaf", "النجف الاشرف": "Najaf", "كربلاء": "Karbala", "كربلاء المقدسة": "Karbala",
              "بابل": "Al Hillah", "الحلة": "Al Hillah", "الانبار": "Ramadi", "الأنبار": "Ramadi", "الرمادي": "Ramadi", "الفلوجة": "Al Fallujah", "ديالى": "Baqubah", "بعقوبة": "Baqubah", "واسط": "Al Kut", "الكوت": "Al Kut", "ذي قار": "Nasiriyah", "الناصرية": "Nasiriyah", "ميسان": "Al 'Amarah", "العمارة": "Al 'Amarah",
              "المثنى": "As Samawah", "السماوة": "As Samawah", "القادسية": "Ad Diwaniyah", "الديوانية": "Ad Diwaniyah", "صلاح الدين": "Tikrit", "تكريت": "Tikrit", "سامراء": "Samarra'", "السليمانية": "Sulaymaniyah", "سليمانية": "Sulaymaniyah", "دهوك": "Dihok"}
        d = d.assign(ville=d["ville"].map(lambda v: IQ.get(str(v or "").strip(), v)))
    if cc == "bs":   # la liste donne l'île -> lieu principal de l'île, pour la carte seulement
        d = d.assign(ville=d["ville"].replace({"New Providence": "Nassau", "Grand Bahama": "Freeport", "Abaco": "Marsh Harbour", "Eleuthera": "Governor's Harbour", "Exuma": "George Town", "Harbour Island": "Dunmore Town", "Bimini": "Alice Town", "Long Island": "Clarence Town", "San Salvador": "Cockburn Town", "Andros": "Andros Town", "Inagua": "Matthew Town"}))
    if cc == "my":   # district -> sa ville principale, pour la carte seulement
        d = d.assign(ville=d["ville"].replace({"Petaling": "Petaling Jaya", "Kinta": "Ipoh", "Melaka Tengah": "Malacca", "Seberang Perai Tengah": "Bukit Mertajam", "Seberang Perai Utara": "Butterworth", "Seberang Perai Selatan": "Nibong Tebal", "Kuala Langat": "Banting", "Manjung": "Sitiawan", "Barat Daya": "Balik Pulau", "Timur Laut": "George Town", "Gombak": "Batu Caves", "Larut, Matang Dan Selama": "Taiping", "Timor Laut": "George Town", "Kemaman": "Chukai", "Kubang Pasu": "Jitra", "Perak Tengah": "Seri Iskandar", "Kulaijaya": "Kulai", "Kerian": "Parit Buntar", "Jempol": "Bandar Seri Jempol", "Hulu Perak": "Gerik", "Hilir Perak": "Teluk Intan", "Hulu Terengganu": "Kuala Berang", "Setiu": "Bandar Permaisuri", "Lipis": "Kuala Lipis", "Hulu Selangor": "Kuala Kubu Bharu", "Batang Padang": "Tapah", "Padang Terap": "Kuala Nerang", "Penampang": "Donggongon", "Samarahan": "Kota Samarahan"}))
    if cc == "tl":   # quartiers de la capitale -> Dili, pour la carte seulement
        d = d.assign(ville=d["ville"].replace({q: "Dili" for q in ("Comoro", "Bairro Pite", "Fatuhada", "Becora", "Santa Cruz", "Colmera", "Vila Verde", "Motael")}))
    if cc == "vc":   # île ou quartier -> lieu principal, pour la carte seulement
        d = d.assign(ville=d["ville"].replace({"Bequia": "Port Elizabeth", "Union Island": "Clifton", "Arnos Vale": "Kingstown", "Beachmont Kingstown": "Kingstown", "Kingston": "Kingstown"}))
    if cc == "al":   # district de Dibër -> son chef-lieu, pour la carte seulement
        d = d.assign(ville=d["ville"].replace({"Diber": "Peshkopi"}))
    if cc == "aw":   # secteur de recensement -> sa localité, pour la carte seulement ; « Buitenland » = à l'étranger
        d = d.assign(ville=d["ville"].map(lambda v: {"Noord/Tanki Leendert": "Noord", "Buitenland": None}.get(v, re.sub(r" (Oost|West|Zuid|Noord)$", "", v)) if isinstance(v, str) else v))
    if cc == "li":   # Schaanwald est un village de la commune de Mauren
        d = d.assign(ville=d["ville"].replace({"Schaanwald": "Mauren"}))
    if cc == "ph":   # « City of Makati » -> Makati
        d = d.assign(ville=d["ville"].map(lambda v: re.sub(r"^City of ", "", v, flags=re.I) if isinstance(v, str) else v))
    if cc == "ec":   # canton -> son chef-lieu, pour la carte seulement
        EC = {"rumi ahui": "Sangolquí", "ruminahui": "Sangolquí", "orellana": "Puerto Francisco de Orellana", "mejia": "Machachi", "pastaza": "Puyo", "san pedro de pelileo": "Pelileo", "antonio ante": "Atuntaqui", "morona": "Macas", "pedro moncayo": "Tabacundo"}
        d = d.assign(ville=d["ville"].map(lambda v: EC.get(norm(v), v)))
    if cc == "ls":   # district de Berea -> son chef-lieu ; « Maseru 100 » = ville et code postal
        d = d.assign(ville=d["ville"].map(lambda v: "Teyateyaneng" if str(v).strip().lower() == "berea" else re.sub(r"\s+\d+$", "", v) if isinstance(v, str) else v))
    if cc == "hk":   # région sans quartier -> lieu central, pour la carte seulement
        d = d.assign(ville=d["ville"].replace({"NEW TERRITORIES": "SHA TIN", "SHEUNG WAN": "HONG KONG", "ADMIRALTY": "HONG KONG", "NORTH POINT": "HONG KONG", "TAIKOO": "HONG KONG", "CHAI WAN": "HONG KONG", "LAI CHI KOK": "KOWLOON", "NGAU TAU KOK": "KOWLOON", "KWAI FONG": "KWAI CHUNG"}))
    if cc == "mn":   # province (aimag) -> son chef-lieu, pour la carte seulement
        CHEF = {"Архангай": "Цэцэрлэг", "Баян-Өлгий": "Өлгий", "Говь-Алтай": "Алтай", "Говьсүмбэр": "Чойр", "Дархан-Уул": "Дархан", "Дорноговь": "Сайншанд",
                "Дорнод": "Чойбалсан", "Дундговь": "Мандалговь", "Завхан": "Улиастай", "Орхон": "Эрдэнэт", "Өвөрхангай": "Арвайхээр", "Өмнөговь": "Даланзадгад",
                "Сүхбаатар": "Баруун-Урт", "Сэлэнгэ": "Сүхбаатар", "Төв": "Зуунмод", "Увс": "Улаангом", "Хөвсгөл": "Мөрөн", "Хэнтий": "Өндөрхаан"}
        d = d.assign(ville=d["ville"].map(lambda v: CHEF.get(str(v or "").strip(), v)))
    # 31.12, première vague : la ville est un arrondissement, une province ou porte un préfixe ; ramenée au lieu, pour la carte seulement
    LIEU = {
        # 1.01.2027, troisième et quatrième vagues
        "ag": [(r"(?i)^(st\.? ?john['’]?s?( antigua)?|mckinnons)$", "Saint John’s")], "jm": [(r"(?i)^st\.? ann['’]?s bay$", "Saint Ann's Bay"), (r"(?i)^saint andrew$", "Kingston")],
        "kz": [(r"(?i)^.*[ ,](г|с|п|а)\.\s*([^,.]+)$", r"\2")],
        "vg": [(r"(?i)^.*(road ?town|tortola).*$|^(罗德镇|路镇|托托拉.*)$", "Road Town")],
        "ky": [(r"(?i)^.*(ge(o|r)(r|o)ge ?town|grand cayman|camana bay|seven mile).*$|^大开曼.*$", "George Town")],
        "tc": [(r"(?i)^grand turk$", "Cockburn Town"), (r"(?i)^(prov[ie]den?ciale?s?|provenciales|grace bay|leeward.*)$", "Providenciales")],
        "kn": [(r"(?i)^(.*nevis|ch\w*l\w*st\w+|gingerland|jessups.*)$", "Charlestown"), (r"(?i)^(st\.? kitts|frigate bay)$", "Basseterre")],
        "sc": [(r"(?i)^.*(victoria|eden island|providence|mont fleuri|ile du port).*$", "Victoria")],
        "je": [(r"(?i)^(st\.? hel?l?[ie]+l?[ie]?[rl]*|helier|esplanade|castle street|grenville street)$", "Saint Helier")],
        "ck": [(r"(?i)^(.*ra[rt][ao]\w*(tong|ron)\w*.*|nikao|avaura)$", "Avarua")], "lr": [(r"(?i)^(city of )?m\w+(via|vla)( .*)?$", "Monrovia")],
        "bz": [(r"(?i)^(.*belizi?e cit.*|(new )?belize( district)?|coney drive.*|newtown barracks)$", "Belize City"), (r"(?i)^city of belmopan$", "Belmopan")],
        "gd": [(r"(?i)^st\.? george.*$", "Saint George's")], "cg": [(r"(?i)^pointe?[- ]?noire$", "Pointe-Noire"), (r"(?i)^(braz+aville|kintele)$", "Brazzaville")],
        "km": [(r"(?i)^(iconi|grande? comore)$", "Moroni"), (r"(?i)^(mwali|.*moheli)$", "Fomboni"), (r"(?i)^(anjouan|.*mutsamudu|mustamudu)$", "Moutsamoudou")],
        "bq": [(r"(?i)^(bonaire|kralendjk)$", "Kralendijk"), (r"(?i)^saba$", "The Bottom")], "ps": [(r"(?i)^al-bireh$", "Al Birah"), (r"(?i)^deir al[- ]balah$", "Dayr al Balah"), (r"(?i)^rammallah$", "Ramallah")],
        "sr": [(r"(?i)^(paramaribo .*|blauwgrond|rainville|flora|munder|beekhuizen|tammenga|weg naar zee|latour|livorno|pontbuiten|welgelegen)$", "Paramaribo"), (r"(?i)^(de nieuwe grond|houttuin|kwatta|koewarasan|domburg|saramacca polder)$", "Lelydorp"), (r"(?i)^(westelijke|oostelijke) polders$", "Nieuw Nickerie")],
        "bn": [(r"(?i)^(gadong|berakas|kilanas|kiulap|brunei muara|bandar seri begawna|darussalam)$", "Bandar Seri Begawan")], "mw": [(r"^Limbe$", "Blantyre")],
        "zw": [(r"(?i)^mt darwin$", "Mount Darwin"), (r"(?i)^gokwe (south|north)$", "Gokwe"), (r"(?i)^seke$", "Chitungwiza"), (r"(?i)^esgodini$", "Esigodini")],
        "uy": [(r"(?i)^brio\.?\s+", ""), (r"(?i)^minas\s+lavalleja$", "Minas"), (r"(?i)^montevideo\b.*$|^(parque miramar|aeropuerto de carrasco)$", "Montevideo"), (r"(?i)^(solymar|lomas de solymar|el pinar|san jose de carrasco|lagomar|shangrila|paso carrasco)$", "Ciudad de la Costa"), (r"(?i)^parque del plata$", "Atlántida")],
        "kh": [(r"(?i)^.*(phnom penh|chamkar ?mon).*$|^.*(ភ្នំពេញ|ដូនពេញ|ចំការមន|ទួលគោក|មានជ័យ).*$", "Phnom Penh"), (r"(?i)^.*sihanouk.*$", "Sihanoukville")],
        "hn": [(r"(?i)^(comayag[uü]ela|tegucigalpa.*)$", "Tegucigalpa"), (r"(?i)^roat[aá]n$", "Coxen Hole")],
        "kg": [(r"(?i)^бишкен?к\b.*$", "Бишкек"), (r"(?i)^карабалта$", "Кара-Балта"), (r"(?i)^таш-?кум?о?м?[уы]р$", "Таш-Кумыр"), (r"(?i)^ош(ская)?$", "Ош"), (r"(?i)^джалал-абадская$", "Джалал-Абад"), (r"(?i)^с[юу]л[юу]кт[ау]$", "Сулюкта"), (r"(?i)^кызылкия$", "Кызыл-Кия"), (r"(?i)^кочкор ?ата$", "Кочкор-Ата")],
        "gh": [(r"(?i)^(ablekuma|ayawaso|okaikwei|osu|adentan|accra|mallam|wejia)\b.*$", "Accra"), (r"(?i)^(tema west)$", "Tema"), (r"(?i) (metropolitan|municipal)( district)?$", ""), (r"(?i)^asokwa$", "Kumasi")],
        "cd": [(r"(?i)^territoire d(e |')", "")], "lk": [(r"(?i)^(nugegoda|dehiwala|rajagiriya|pannipitiya|piliyandala|boralesgamuwa|malabe|kadawatha|kaduwela|ragama|thalawathugoda|athurugiriya|wellampitiya|kiribathgoda|kottawa|biyagama)$", "Colombo"), (r"(?i)^seeduwa$", "Negombo")],
        "dz": [(r"(?i)^(kouba|draria|dely ibrahim|bir mourad ra[iï]s|djasr kasentina|hydra|el achour|ouled fayet|bouzareah|baba hassen|khra[iï]ssia|staoueli)$", "Algiers"), (r"(?i)^el bouni$", "Annaba"), (r"(?i)^boumerdes$", "Boumerdas"), (r"(?i)^ouled ya[iï]ch$", "Blida"), (r"(?i)^(el kerma|sidi chahmi)$", "Oran")],
        "np": [(r"(?i)^(budhanilkhantha|tokha|tarakeshwor|gokarneshwor|nagarjun|chandragiri|kageshwori manahara|dakshinkali)$", "Kathmandu"), (r"(?i)^(pokhara.*|kaski)$", "Pokhara"), (r"(?i)^(suryabinayak|changunarayan)$", "Bhaktapur"), (r"(?i)^(mahalaxmi|godawari)$", "Patan")],
        "lb": [(r"^زحلة .*$", "زحلة"), (r"^ال", ""), (r"^(بوشرية|برج حمود|مكلس|دكوانة|شويفات|شياح|فنار|حدث|حارة حريك|برج البراجنة|روميه|سن الفيل|فرن الشباك|بشامون)$", "Beirut"), (r"^(تعلبايا|تعنايل|سعدنايل|جديتا|قب الياس|بر الياس)$", "Zahlé"), (r"^زوق (مصبح|مكايل)$", "Jounieh")], "jo": [(r"^البلقاء$", "السلط"), (r"^الطفيله$", "الطفيلة"), (r"(?i)^(abdoun.*|khalda|تلاع العلي|.*, amman)$", "Amman")], "mz": [(r"(?i)^cidade de maputo$", "Maputo")],
        "om": [(r"(?i)^.*(ruwi|bou?sher|khuwair|qurm|rusayl|azaiba|ghoubra|muscat|wadi adi).*$|^مطرح$", "Muscat"), (r"(?i)^al[- ]seeb$", "Seeb")], "kw": [(r"(?i)^(al[- ]?|as)?(safat( kuwait)?|shar[eq]+q?|qi?e?bla?h?|asimah|kuwayit)$", "Kuwait City"), (r"(?i)^(as )?sal[im]+i?ya[h]?$", "As Salimiyah"), (r"(?i)^(central|east) ahmadi$", "Al Ahmadi")],
        "rw": [(r"(?i)^(gasabo|kicukiro|nyarugenge|umujyi wa kigali)$", "Kigali"), (r"(?i)^gicumbi$", "Byumba"), (r"(?i)^bugesera$", "Nyamata"), (r"(?i)^huye$", "Butare"), (r"(?i)^karongi$", "Kibuye"), (r"(?i)^rubavu$", "Gisenyi"), (r"(?i)^ngoma$", "Kibungo"), (r"(?i)^nyamagabe$", "Gikongoro"), (r"(?i)^muhanga$", "Gitarama"), (r"(?i)^musanze$", "Ruhengeri"), (r"(?i)^rusizi$", "Cyangugu")],
        "tj": [(r"^Б\. Гафуров$", "Ghafurov"), (r"^Канибадом$", "Konibodom"), (r"^Бахтар$", "Бохтар"), (r"^Хамадони$", "Moskovskiy"), (r"^Дж\. Расулов$", "Proletar")],
        "bt": [(r"^Bumthang$", "Jakar"), (r"^Dagana$", "Daga"), (r"^Lhuntse$", "Lhuentse"), (r"^Trashiyangtse$", "Trashi Yangtse")], "sm": [(r"^FALCIANO$", "Falciano"), (r"^MARINO$", "San Marino")],
        "ma": [(r"^La[âa]youne$", "Laayoune"), (r"^Biougra$", "Biougra"), (r"(?i)^(anfa casablanca)$", "Casablanca"), (r"(?i)^(souissi|hay ryad)$", "Rabat"), (r"(?i)^tanger\W.*$", "Tanger")],
        "pa": [(r"(?i)^(rep(ublica|ublic)?\.? (de|of) panama|(city|c[iu]+dad) (of|de) panama|panam[ay] (city|\d+)|marbella.*|.*marbella|punta pac[ií]fica|obarrio.*|costa del este|el dorado|santa maria business.*)$", "Panamá"), (r"(?i)^colon city$", "Colón")],
        "gt": [(r"(?i)^(la )?antigua guatemala$", "Antigua Guatemala"), (r"(?i)^gu(a?temal?a?|atemla|temala)$", "Ciudad de Guatemala"), (r"(?i)^ciudad flores$", "Flores"), (r"(?i)^santa luc.a cotz.*$", "Santa Lucía Cotzumalguapa"), (r"(?i)^san felipe reu$", "San Felipe"), (r"(?i)^tec[uú]n um[aá]n$", "Ciudad Tecún Umán")],
        "ae": [(r"^.*[أا]بو ?ظبي$", "Abu Dhabi"), (r"(?i)^(al )?(maryah|reem) island$|^جزيرة الماريه$", "Abu Dhabi"), (r"(?i)^(dubai |down ?town dubai|deira|nad al sheba|jumeirah|jebel ali|al muntazah).*$|^(ديرة|بردبي|ند الشبا|واحة دبي.*)$", "Dubai"), (r"(?i)^rak$", "Ras Al Khaimah"), (r"(?i)^ajman .*$", "Ajman"), (r"(?i)^hamriyah.*$", "Sharjah")],
        "az": [(r"(?i)^ab[şs]eron$", "Xırdalan"), (r"(?i)^(qaradağ|yasamal|binəqədi|nəsimi|səbail|xətai|nərimanov|nizami|suraxanı|sabunçu|xəzər|pirallahı)$", "Bakı"), (r"(?i)^kəpəz$", "Gəncə"), (r"(?i)\s+şəhəri$", "")],
        "by": [(r"(?i)^(г\.|город|гор\.|г\.п\.|аг\.|агрогородок|д\.)\s*", ""), (r"^Минск(ая область|ий район)$", "Минск"), (r"^Брестская область$", "Брест"), (r"^Гомельская область$", "Гомель"), (r"^Гродненская область$", "Гродно"), (r"^Витебская область$", "Витебск"), (r"^Могилевская область$", "Могилев")],
        "ve": [(r"(?i)^(puerto ordaz|san f[eé]lix)$", "Ciudad Guayana"), (r"(?i)^maracaibo zulia$", "Maracaibo"), (r"(?i)^(caracas.*|.*caracas\.?)$", "Caracas")],
        "ir": [(r"^شاهین ?شهر.*$", "شاهین شهر"), (r"^آران و ?بیدگل$", "آران و بیدگل"), (r"^رباط ?کریم$", "رباط كريم"), (r"^تیران و کرون$", "تیران"), (r"^بویراحمد$", "یاسوج"), (r"^برخوار$", "دولت آباد"), (r"^ساوجبلاغ$", "هشتگرد"), (r"^زرندیه$", "مامونیه"), (r"^(بینالود)$", "طرقبه")],
        "bd": [(r"^Cumilla$", "Comilla")], "et": [(r"(?i)^adiss abe?ab?e?a$", "Addis Ababa"), (r"(?i)^sheger( city)?$", "Addis Ababa"), (r"(?i) (city|town)$", ""), (r"(?i)^bahirdar$", "Bahir Dar"), (r"(?i)^arbaminch$", "Arba Minch")],
        "sa": [(r"(?i)^a[tdsn]h? taif$", "Taif"), (r"(?i)^al ahssa$", "Al Hufuf"), (r"(?i)^adh dhahran$", "Dhahran"), (r"(?i)^(huwaylan)$", "Buraydah")],
        "mm": [(r"^(Bagan)$", "Nyaung-U"), (r"^(Datkhinathiri|Naypyi Taw)$", "Nay Pyi Taw"), (r"^Thandwe.*$", "Thandwe"), (r"^Hpaan$", "Hpa-An"), (r"^Meikhtila$", "Meiktila"), (r"^Pakhoku$", "Pakokku"), (r"^Bamaw$", "Bhamo"), (r"^(Ngwe Saung|Chaungtha)$", "Pathein"), (r"^Thahton$", "Thaton"), (r"^Kyaukphyu$", "Kyaukpyu")],
        "qa": [(r"(?i)^(doha|الدوحة|state of qatar|qatar|قطر)\b.*$", "Doha")], "bo": [(r"(?i)^chuquisaca$", "Sucre"), (r"(?i)^beni$", "Trinidad")],
        "nl": [(r"(?i)^['’]?s[- ]gravenhage$", "Den Haag"), (r"(?i)^['’]?s[- ]hertogenbosch$", "Den Bosch"), (r"(?i) (OV|GLD|NB|ZH|NH|LB|UT|GN|FR|DR|ZE)$", "")],
        "th": [(r"^(อำเภอ|อ\.\s*)?เมือง(?=.)", "")],
        "rs": [(r"(?i)^(Београд|Beograd|Novi Sad|Нови Сад|Niš|Ниш)\s*[-(].*$", r"\1"), (r"^.*, Ниш$", "Ниш"), (r"\s*\(варош\)$", "")],
        "vn": [(r"^Long An$", "Tân An"), (r"^B[ìi]nh D[ưu][ơo]ng$", "Thủ Dầu Một"), (r"^(Bà Rịa.*|VUNG TAU CITY)$", "Vũng Tàu"), (r"^Thành phố ", ""), (r"^HOCHIMINH CITY$", "Ho Chi Minh City")],
        "id": [(r"(?i)^(kab\.\s*|(kabupaten|kota( adm(inistrasi)?\.?)?)\s+)", ""), (r"(?i)^grobogan$", "Purwodadi"), (r"(?i)^banyumas$", "Purwokerto"), (r"(?i)^bandung barat$", "Padalarang"), (r"(?i)^(jakarta|adm\. jakarta).*$", "Jakarta")],
        "eg": [(r"^الشرقية$", "الزقازيق"), (r"^القليوبية$", "بنها"), (r"^المنوفية$", "شبين الكوم"), (r"^البحيرة$", "دمنهور"), (r"^بن[ىي] سويف$", "Bani Suwayf"), (r"^الاسماع[ي]?لية$", "Ismailia"), (r"^الغربية$", "طنطا"), (r"^الدقهلية$", "المنصورة")],
        "ng": [(r"(?i)^(victoria island|gbagada|ikoyi|ikeja|lekki)\b.*$", "Lagos"), (r"(?i)^(maitama|fct abuja|wuse.*|garki.*)$", "Abuja")],
        "bg": [(r"^(Столична.*|гр\. София|София .*|р-н (Триадица|Младост).*)$", "София"), (r"^гр\. ", "")],
        "za": [(r"(?i)^sandton$", "Johannesburg"), (r"(?i)^pretoria north$", "Pretoria"), (r"(?i)^pine town$", "Pinetown")],
        "tr": [(r"(?i)^.*(/|-)\s*([^/-]+)$", r"\2"), (r"^(SARIYER|Sarıyer|BAĞCILAR)$", "Istanbul")],
    }
    if cc in LIEU:
        def lieu(v):
            if isinstance(v, str):
                v = v.strip()
                for m_, r_ in LIEU[cc]:
                    v = re.sub(m_, r_, v)
            return v
        d = d.assign(ville=d["ville"].map(lieu))
    if cc in ("bl", "mf"):   # une seule commune par île -> son chef-lieu, pour la carte seulement
        d = d.assign(ville=d["ville"].map(lambda v: {"bl": "Gustavia", "mf": "Marigot"}[cc] if re.match(r"(saint|st) (barthelemy|martin)", norm(v)) else v))
    if cc in ("gp", "mq", "gf", "re", "pm", "yt") and pc is not None:
        # 23.12 : un même code postal couvre plusieurs communes (97500 : Saint-Pierre et Miquelon ; 97600 : Mamoudzou et Koungou).
        # Quand la commune est connue, on la place par son nom ; le code postal ne sert que pour les autres.
        t = villes_geonames(); t = t[t["pays"] == cc.upper()].sort_values("pop", ascending=False)
        connus = {norm(x) for x in t["nom"]} | {norm(x) for x in t["ascii"]}
        lieux = {norm(r.lieu): (r.lieu, r.lat, r.lon) for r in pc.itertuples()}
        nv = d["ville"].map(lambda v: re.sub(r" cedex.*$", "", norm(v)))
        d = d.assign(ville=[lieux[n][0] if n in lieux and n not in connus else v for n, v in zip(nv, d["ville"])],
                     code_postal=[None if n in connus else c for n, c in zip(nv, d["code_postal"])])
    places = pd.DataFrame(columns=["lieu", "lat", "lon"])
    reste = d
    if pc is not None and d["code_postal"].notna().any():
        cle = d["code_postal"].fillna("").astype(str).str.upper().str.replace(r"\s+", "", regex=True)
        if cc.startswith("us-"):   # ZIP+4 -> 5 premiers chiffres
            cle = cle.str.replace(r"\D", "", regex=True).str[:5]
        elif cc.split("-")[0] not in ("gb", "ca", "ie", "sg", "nl"):   # codes numériques : « LV-1050 », « 110 00 » -> chiffres seulement
            cle = cle.str.replace(r"\D", "", regex=True)
            pc = pc.assign(cle=pc["cle"].str.replace(r"\D", "", regex=True)).drop_duplicates("cle")
        if cc == "pe":
            cle = cle.where(cle == "", cle.str.zfill(6))
        if cc == "ie":
            cle = cle.str[:3]
            pc = pc.assign(cle=pc["cle"].str[:3]).drop_duplicates("cle")
        m = cle.map(pc.set_index("cle")[["lieu", "lat", "lon"]].to_dict("index"))
        ok = m.notna()
        print(f"[{cc}] codes non trouvés (les plus fréquents) : {cle[~ok.values].value_counts().head(8).to_dict()}", flush=True)
        places = pd.DataFrame(list(m[ok]), columns=["lieu", "lat", "lon"])
        reste = d[~ok.values]
    reste = reste[reste["ville"].notna() & ~reste["ville"].astype(str).str.strip().str.lower().isin(["", "nan", "none"])]   # 23.12 : ville absente lue « nan », le code d'aéroport de Nadi (Fidji)
    if len(reste):
        v = villes_geonames(); v = v[v["pays"] == cc.split("-")[0].upper()].sort_values("pop", ascending=False)
        idx, brut = {}, {}
        for r in v.itertuples():
            idx.setdefault(norm(r.ascii), (r.nom, r.lat, r.lon))
            for a in str(r.autres or "").split(","):   # autres noms (hébreu, chinois…)
                if a and a != "nan":
                    a = a.strip().replace("台", "臺")
                    brut.setdefault(a, (r.nom, r.lat, r.lon))
                    brut.setdefault(norm_brut(a), (r.nom, r.lat, r.lon))
                    if a[-1:] in ("市", "縣"):
                        brut.setdefault(a[:-1], (r.nom, r.lat, r.lon))
        nu = lambda x: re.sub(r"(^|\s)ال(?=\S{3})", r"\1", norm_brut(x)).replace("ة", "ه").replace("-", " ")   # 1.01.2027 : noms arabes avec ou sans article
        for k, w in list(brut.items()):
            if re.search(r"[\u0600-\u06ff]", k):
                brut.setdefault("nu:" + nu(k), w)
        q = _quartiers[_quartiers["pays"] == cc.split("-")[0].upper()]; q = q.assign(k=q["ascii"].map(norm)); q = q[~q["k"].duplicated(keep=False)]
        for r in q.itertuples():   # 1.01.2027 : quartier au nom unique dans le pays, seulement si aucune ville ne porte ce nom ; agreger() le rattache à sa ville
            idx.setdefault(r.k, (r.nom, r.lat, r.lon))
        if cc.startswith("us-"):   # 1.01.2027 : un nom de ville est d'abord cherché dans l'État (« Newark » partait au Delaware, « Lakewood » dans l'État de Washington) ; ailleurs, seulement une ville de plus de 100 000 habitants
            e = cc[3:].upper(); idx, brut = {}, {}; z = v[v["adm1"] == e]; A = {"twp": "township", "mt": "mount", "st": "saint", "ft": "fort", "n": "north", "s": "south", "e": "east", "w": "west", "so": "south", "no": "north", "hts": "heights", "spgs": "springs", "bch": "beach", "pk": "park", "jct": "junction", "ctr": "center", "vlg": "village", "boro": "borough"}
            plein = lambda x: re.sub(r" (township|borough|" + e.lower() + r")$", "", " ".join(A.get(w, w) for w in norm(x).split()))
            for w in z.itertuples():
                for k in (norm(w.ascii), plein(w.ascii)):
                    idx.setdefault(k, (w.nom, w.lat, w.lon))
            q = postaux(cc); q = q[q["etat"] == e].dropna(subset=["lat", "lon", "lieu"])
            for w in q.itertuples():
                for k in (norm(w.lieu), plein(w.lieu)):
                    idx.setdefault(k, (w.lieu, w.lat, w.lon))
            if e == "NJ":   # communes sans bureau de poste à leur nom -> localité située dans la commune ou juste à côté
                for k, w in {"branchburg": "neshanic station", "hamilton": "hamilton square", "manalapan": "englishtown", "east windsor": "hightstown", "west windsor": "princeton junction", "ocean": "oakhurst", "wall": "belmar", "galloway": "absecon", "delran": "riverside", "west trenton": "trenton", "green brook": "dunellen", "little egg harbor": "tuckerton", "ventnor": "ventnor city", "margate": "margate city", "west deptford": "woodbury", "westampton": "mount holly", "aberdeen": "matawan", "southampton": "vincentown"}.items():
                    if k not in idx and w in idx:
                        idx[k] = idx[w]
            hors = {}
            for w in v[v["pop"] >= 100000].itertuples():
                hors.setdefault(norm(w.ascii), (w.nom, w.lat, w.lon))
            hors["new york"] = hors.get("new york city"); dedans = reste["ville"].map(lambda x: (norm(x) in idx) or (plein(x) in idx))
            print(f"[{cc}] villes trouvées dans l'État {int(dedans.sum())}, ailleurs {int((~dedans & reste['ville'].map(lambda x: norm(x) in hors)).sum())}", flush=True)
            idx = {**hors, **idx}; AB = plein
        else:
            AB = norm
        m = reste["ville"].map(lambda x: idx.get(norm(x)) or idx.get(AB(x)) or brut.get(str(x).strip()) or brut.get(str(x).strip()[:-1])
                               or brut.get(norm_brut(x)) or brut.get("nu:" + nu(x)))
        print(f"[{cc}] villes non trouvées (les plus fréquentes) : {reste['ville'][~m.notna().values].value_counts().head(25).to_dict()}", flush=True)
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
    try:
        resume = json.load(open("europe/villes/resume.json"))
    except Exception:
        resume = {}
    for cc in sys.argv[1].split(","):
        try:
            out, st = france(cli) if cc == "fr" else pays(cli, cc)
            json.dump(out, open(f"europe/villes/{cc}.json", "w"), ensure_ascii=False, separators=(",", ":"))
            cli.put_object(Bucket="openfirm-site", Key=f"_state/europe/{cc}/villes.json", Body=json.dumps(out, ensure_ascii=False).encode())
            print(f"[{cc}] {json.dumps(st)} ; {len(out)} lieux gardés ; 1er : {out[0][0] if out else '-'} {out[0][3] if out else 0}", flush=True)
            resume[cc] = st
            json.dump(resume, open("europe/villes/resume.json", "w"), ensure_ascii=False, indent=1, sort_keys=True)
        except Exception as e:
            print(f"[{cc}] ÉCHEC : {type(e).__name__}: {str(e)[:200]}", flush=True)
