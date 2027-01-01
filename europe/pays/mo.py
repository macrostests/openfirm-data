"""Macao : la base des listes mensuelles du registre (jusqu'à octobre 2024) est gardée entière, puis complétée par les sociétés des jeux « entièrement ouverts » (完全開放)
du portail de données du gouvernement (data.gov.mo, téléchargement sans compte) : une licence en cours confirme la société connue, une société inconnue est ajoutée. Aucune personne, aucune enseigne."""
import re, io, json, zipfile, hashlib, difflib, time, html as H
from collections import Counter, defaultdict

API = "https://api.data.gov.mo"
JEUX = {"090c30c9-86f8-4456-bb9f-faecb476af08": "administration de copropriétés", "8faddb1e": "agence immobilière", "a9b52a2a-f878-40cb-8d47-7afd4f16bb5b": "agence de voyages", "b81695f0": "location de véhicules",
        "c0e0f84f-d909-4a37-a0d4-1b44aedfdd91": "entreprise technologique certifiée", "3f15ebc8-8117-481a-9887-be97e3e8094c": "entreprise à capital public"}
SRC = "Portail de données ouvertes du gouvernement de Macao (data.gov.mo), titulaires de licences"
SOC_ZH = re.compile("公司$|公司[（(].{1,12}[）)]$")
SOC_PT = re.compile(r"(?i)\b(?:limitada|lda|limited|ltd|s\.? ?a\.?(?:r\.?l\.?)?|unipessoal|sociedade|companhia)(?:\b|$)")
norme = lambda s: re.sub(r"\W+", "", str(s or "")).upper()


def propre(v):
    v = re.sub(r"\s+", " ", H.unescape(str(v or ""))).strip(" .;-"); return "" if v.upper() in ("NULL", "NAN", "NONE") else v


def lire(R, P, montre=False):
    """Liste de {zh, pt, genre, fin}."""
    import pandas as pd
    T = []
    for k in (1, 2):
        T += json.loads(P.lire(API + "/datadir/search", data=json.dumps({"page": k, "rows": 1000, "sortBy": "name", "orderBy": "asc", "file": False, "api": False, "url": False, "categoryId": "", "deptId": "", "fileType": "", "key": ""}).encode(),
                               entetes={"Content-Type": "application/json", "Accept": "application/json"}, timeout=120)[2])["data"]["items"]
    L = []
    for cle, genre in JEUX.items():
        v = next((v for v in T if v["id"].startswith(cle)), None)
        if not v or v["openType"] != 0:
            raise RuntimeError(f"mo : jeu {cle} absent ou plus entièrement ouvert")
        c, e, b = P.lire(f"{API}/document/download/{v['id']}?token=&isNeedFile=1&lang=TC", timeout=240)
        if c != 200 or b[:2] != b"PK":
            raise RuntimeError(f"mo : {genre}, HTTP {c}, {len(b)} octets")
        z = zipfile.ZipFile(io.BytesIO(b)); n0 = len(L); lus = 0
        for f in z.namelist():
            if f.endswith("/") or f == "readme.json":
                continue
            o = z.read(f); r = []
            if f.endswith(".json"):
                j = json.loads(o.decode("utf-8-sig")); pile = list(j if isinstance(j, list) else next(x for x in j.values() if isinstance(x, list)))
                while pile:
                    x = pile.pop(0); lus += 1
                    if "subsidiaryList" in x:
                        pile += x["subsidiaryList"]; r.append((x.get("nameTc"), x.get("namePt"), None, False))
                    else:
                        a, p, fin = propre(x.get("ChineseName")), propre(x.get("PortugueseName")), str(x.get("ExpiredDate") or "")[:10] if x.get("Status") in ("生效", "有效") else "0"; soc = SOC_ZH.search(a) or SOC_PT.search(p)   # titulaire : une société, ou une personne (écartée)
                        r.append((a, p, fin, False) if soc else (x.get("CommericalNameChinese"), x.get("CommericalNamePortuguese"), fin, bool(a or p)))
                if montre:
                    print(genre, "états", Counter((str(x.get("Status")), str(x.get("ExpiredDate"))[:4]) for x in (j if isinstance(j, list) else [])).most_common(30)); print(genre, "champs", dict(Counter(k for x in (j if isinstance(j, list) else []) for k in x)))
            elif f.endswith(".xml"):
                t = o.decode("utf-8-sig", "replace"); g = lambda x, k: next(iter(re.findall(rf"(?s)<{k}>(.*?)</{k}>", x)), None)
                if montre:
                    print(genre, "balises", dict(Counter(re.findall(r"<([a-z_A-Z]+)>", t)).most_common(14)))
                for x in re.split(r"(?=<com_name_cn>)", t)[1:]:
                    lus += 1; r.append((g(x, "com_name_cn"), g(x, "com_name_pt") or g(x, "com_name_en"), None, False))
            elif f.endswith(".xlsx"):
                open("/tmp/mo.xlsx", "wb").write(o)
                for s in pd.read_excel("/tmp/mo.xlsx", sheet_name=None, header=None, dtype=str).values():
                    q = s.index[s.apply(lambda w: any(re.fullmatch("(?i)nome|企業名稱|公司名稱|名稱", str(x).strip()) for x in w), axis=1)]
                    if len(q):
                        k = next(i for i, x in enumerate(s.loc[q[0]]) if re.fullmatch("(?i)nome|企業名稱|公司名稱|名稱", str(x).strip())); w = s.loc[q[0] + 1:, s.columns[k]].dropna(); lus += len(w)
                        r += [(x, None, None, False) if re.search("[一-鿿]", x) else (None, x, None, False) for x in w]
            elif montre:
                print(genre, "fichier", f, len(o), o[:300])
            for a, p, fin, pers in r:
                a, p = propre(a), propre(p)
                if not pers and (SOC_ZH.search(a) or SOC_PT.search(p)) and not re.match("廣東|珠海|橫琴|香港|深圳|北京", a) and not re.search("(?i)hengqin|zhuhai", p):
                    L.append({"zh": a, "pt": p, "genre": genre, "fin": fin})
        print(f"[mo] {genre} : {lus} lignes, {len(L) - n0} sociétés", flush=True)
    return L


def base(R, P, montre=False):
    pd = R.pd; cl = R.r2(); cl.download_file("openfirm-site", "_state/europe/mo/entreprises.parquet", "/tmp/mo_anc.parquet"); d = pd.read_parquet("/tmp/mo_anc.parquet"); av = len(d)
    if montre:
        print(d["source"].value_counts().to_dict(), d["statut"].value_counts().to_dict()); print([o["Key"] + " " + str(o["Size"]) for o in cl.list_objects_v2(Bucket="openfirm-site", Prefix="_state/europe/mo/").get("Contents", [])])
    num = {n: i for i, n in enumerate(d["numero"])}; nom, zh = defaultdict(set), defaultdict(set)
    for i, n in enumerate(d["nom"]):
        nom[norme(n)].add(i)
    for a in range(1999, 2025):
        for r in R.r2_json(f"mo-avance/{a}.json") or []:
            i = num.get(f"{r['type']}-{int(r['num'])}")
            if i is not None and norme(r.get("zh")):
                zh[norme(r["zh"])].add(i)
            for c in ("pt", "en"):
                if i is not None and len(norme(r.get(c))) > 5:
                    nom[norme(r[c])].add(i)
    tri = defaultdict(list); cles = list(nom)
    for k, n in enumerate(cles):
        for t in {n[q:q + 4] for q in range(len(n) - 3)}:
            tri[t].append(k)
    def proche(n):   # erreurs de reconnaissance de texte : même nom à quelques signes près
        c = Counter(k for t in {n[q:q + 4] for q in range(len(n) - 3)} if len(tri[t]) < 4000 for k in tri[t])
        return next((nom[cles[k]] for k, _ in c.most_common(8) if difflib.SequenceMatcher(None, n, cles[k]).ratio() >= 0.92), set())
    jour = time.strftime("%Y-%m-%d"); bil = Counter(); act = set(); neuf = {}
    for r in lire(R, P, montre):
        I = nom.get(norme(r["pt"]), set()) if len(norme(r["pt"])) > 5 else set(); I = I or zh.get(norme(r["zh"]), set()) or nom.get(norme(r["zh"]), set()) if r["zh"] else I; m = "même nom"
        if not I and len(norme(r["pt"])) > 9:
            I = proche(norme(r["pt"])); m = "nom très proche"
        encours = r["fin"] is None or r["fin"] >= jour; V = [i for i in I if d["statut"].iat[i] != "radie"]
        if I:
            bil[m if V else "connue comme radiée, laissée"] += 1
            if len(V) == 1 and encours:
                act.add(V[0])
            continue
        k = norme(r["zh"]) or norme(r["pt"]); x = neuf.setdefault(k, {**r, "genres": []}); x["genres"].append(r["genre"]); x["ok"] = x.get("ok") or encours; bil["inconnue"] += 1
    d.loc[d.index[sorted(act)], "statut"] = "actif"; L = []
    for k, x in neuf.items():
        n = "L-" + hashlib.sha1(k.encode()).hexdigest()[:10]; t = x["zh"] + " " + x["pt"]
        fo = "Sociedade anónima (股份有限公司)" if re.search(r"股份有限公司|(?i:\bS\.? ?A\.?$)", t) else "Sociedade unipessoal por quotas (一人有限公司)" if re.search("一人有限公司|(?i:unipessoal)", t) else "Sociedade por quotas (有限公司)" if re.search(r"有限公司|(?i:limitada|\blda\b)", t) else None
        L.append({"id": "mo:" + n, "pays": "mo", "numero": n, "nom": x["pt"] if len(x["pt"]) > 2 else x["zh"], "forme_brute": fo, "statut": "actif" if x["ok"] else "autre", "activite_brute": ", ".join(dict.fromkeys(x["genres"])), "source": SRC, "licence": "données entièrement ouvertes (完全開放) selon le portail, texte de licence non précisé", "individuelle": False})
    o = pd.concat([d, pd.DataFrame(L).reindex(columns=d.columns)], ignore_index=True) if L else d
    print(f"[mo] base d'avant {av} ; {dict(bil)} ; {len(act)} sociétés confirmées actives ; {len(L)} ajoutées ; total {len(o)}, {o['id'].duplicated().sum()} identifiants en double", flush=True)
    return o, L


def sonde(R):
    o, L = base(R, R.Poli(), True); print(R.pd.DataFrame(L)[["numero", "nom", "forme_brute", "statut", "activite_brute"]].sample(min(14, len(L)), random_state=2).to_string(max_colwidth=60) if L else ""); print(o["statut"].value_counts().to_dict(), R.masque(o["numero"].iat[0]))


def recolte(R):
    o, L = base(R, R.Poli())
    R.ecrire("mo", o, {"annees": list(range(1999, 2025)), "source": "Boletim Oficial da RAEM, listes mensuelles du registo comercial (1999 à 2024) ; " + SRC, "licence": "publication officielle, aucune licence écrite ; données ouvertes du portail, texte de licence non précisé", "lu_le": "2027-01-01", "partiel": True,
                       "note": "listes mensuelles du registre jusqu'à octobre 2024, situation actuelle connue seulement pour les sociétés dont une licence est en cours ; ensuite plateforme fermée aux robots ; années numérisées lues par reconnaissance de texte"})
