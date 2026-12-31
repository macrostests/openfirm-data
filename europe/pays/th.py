"""Thaïlande : listes officielles ouvertes (usines du DIW, catalogues des provinces)."""
import json, re, time, urllib.parse


def _voir(R, u, n=0, maxi=3_000_000):
    import urllib.request
    try:
        if not R.permis(u):
            print(f"[th] robots interdit ou illisible : {u}", flush=True); return b""
        time.sleep(1.2)
        with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=60) as r:
            b = r.read(maxi); print(f"[th] {r.status} {len(b)} o {r.headers.get('Content-Type')} modifié {r.headers.get('Last-Modified')} {r.geturl()[:140]}", flush=True)
        if n:
            print("[th]   ", re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", b.decode("utf-8", "replace"), flags=re.S))[:n], flush=True)
        return b
    except Exception as x:
        print(f"[th] {u[:140]} : {type(x).__name__} {str(x)[:140]}", flush=True); return b""


def _liens(b, u, motif):
    t = b.decode("utf-8", "replace")
    return sorted({urllib.parse.urljoin(u, h) for h in re.findall(r"""href=["']([^"']+)""", t) if re.search(motif, h)})


import io, os, unicodedata

RD = "https://data.rd.go.th/dataset/vat_taxpayeraddress_10_01"
DIW = "https://diw-dataset.diw.go.th/dataset/"
SKN = "https://samutsakhon.gdcatalog.go.th/dataset/skn_moc3"
SPI = "https://huggingface.co/datasets/spicydog/open-public-company-info/resolve/main/data/th/dbd_public_companies.parquet"
ODC = "Open Data Common"
S_RD = "Thaïlande, Revenue Department, liste des entreprises inscrites à la TVA (data.rd.go.th)"
S_DIW = "Thaïlande, Department of Industrial Works, usines autorisées (diw-dataset.diw.go.th)"
S_DIW0 = "Thaïlande, Department of Industrial Works, usines par province, janvier 2024 (userdb.diw.go.th)"
S_SKN = "Thaïlande, office du commerce de Samut Sakhon, établissements enregistrés (samutsakhon.gdcatalog.go.th)"
S_SPI = "Thaïlande, DBD Open Data, sociétés anonymes publiques (via open-public-company-info)"
FORMES = {"2": "ห้างหุ้นส่วนสามัญนิติบุคคล", "3": "ห้างหุ้นส่วนจำกัด", "5": "บริษัทจำกัด", "7": "บริษัทมหาชนจำกัด"}
SOC = r"บริษัท|บมจ|บจก|บจ\.|หจก|ห้างหุ้นส่วน|จำกัด|มหาชน|สหกรณ์|องค์การ|องค์กร|เทศบาล|รัฐวิสาหกิจ|วิสาหกิจชุมชน|มูลนิธิ|สมาคม|กรม|กระทรวง|มหาวิทยาลัย|การไฟฟ้า|การประปา|กิจการร่วมค้า|(?i:co\b\.?,?\s*ltd|limited|company|plc)"


def _p(*a):
    print("[th]", *a, flush=True)


def _csv(R, chemin):
    b = open(chemin, "rb").read()
    if b[:2] == b"PK":
        d = R.pd.read_excel(io.BytesIO(b), dtype=str)
    else:
        try:
            t = b.decode("utf-8-sig")
        except UnicodeDecodeError:
            t = b.decode("cp874", "replace")
        n = t.count("\n"); d = R.pd.read_csv(io.StringIO(t), dtype=str, on_bad_lines="skip", keep_default_na=False, engine="c"); _p(f"{n} lignes de texte, {len(d)} lues")
    d.columns = [str(c).strip() for c in d.columns]
    for c in d.columns:
        d[c] = d[c].astype("string").str.replace(r"\s+", " ", regex=True).str.strip()
    return d


def _prendre(R, page, motif, k):
    b = _voir(R, page); L = [x for x in _liens(b, page, r"(?i)[.](csv|xlsx)") if re.search(motif, x)]
    if not L or not R.permis(L[0]):
        raise RuntimeError(f"th : fichier absent de {page}")
    time.sleep(10); f = f"/tmp/th-{k}.bin"; n = R.telecharger(L[0], f); _p(L[0][-60:], n, "o"); return _csv(R, f)


def _secret(R):
    import hashlib, hmac
    cle = R.r2().get_object(Bucket="openfirm-site", Key="_state/europe/cle-identifiants.txt")["Body"].read()
    return lambda n: "p" + hmac.new(cle, f"th:{n}".encode(), hashlib.sha256).hexdigest()[:16]


def _profil(d, n):
    m = lambda v: re.sub(r"[A-Za-zก-๙]", "x", re.sub(r"\d", "9", str(v)))[:30]
    for c in d.columns:
        s = d[c][d[c].fillna("") != ""]; _p(n, c, len(s), s.map(m).value_counts().head(5).to_dict() if len(s) < 3e6 and re.search("เลข|วัน|รหัส|ปี|date", c) else s.nunique())


def _tva(R):
    b = _voir(R, RD); L = [x for x in _liens(b, RD, r"(?i)[.]csv") if re.search(r"(?i)vat_taxpayeraddress_0\d", x)]; D = []
    if len(L) != 2:
        raise RuntimeError(f"th : {len(L)} fichiers TVA au lieu de 2")
    for i, u in enumerate(L):
        if not R.permis(u):
            raise RuntimeError("th : interdit par robots.txt")
        time.sleep(10); _p(u[-28:], R.telecharger(u, f"/tmp/th-tva{i}.csv"), "o"); D.append(_csv(R, f"/tmp/th-tva{i}.csv")); os.remove(f"/tmp/th-tva{i}.csv")
    return R.pd.concat(D, ignore_index=True)


def _date(R, s):   # dates en ère bouddhique ou chrétienne, plusieurs écritures
    def f(v):
        v = str(v or "").strip()
        m = re.match(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", v)
        if m:
            a, mo, j = map(int, m.groups())
        else:
            m = re.match(r"(\d{1,2})[-/](\d{1,2})[-/](\d{4})", v)
            if m:
                j, mo, a = map(int, m.groups())
            elif re.fullmatch(r"\d{8}", v):
                a, mo, j = int(v[:4]), int(v[4:6]), int(v[6:])
            else:
                return None
        a = a - 543 if a > 2300 else a
        return f"{a:04d}-{mo:02d}-{j:02d}" if 1850 <= a <= 2027 and 1 <= mo <= 12 and 1 <= j <= 31 else None
    u = {v: f(v) for v in s.dropna().unique()}
    return s.map(u)


def _joindre(R, d, champs):   # adresse : « préfixe valeur », sans les cases vides ni les tirets
    o = R.pd.Series("", index=d.index, dtype="string")
    for c, p in champs:
        if c in d.columns:
            v = d[c].fillna("").where(~d[c].fillna("").str.fullmatch(r"[-–. 0]*"), ""); o = o + (" " + p + v).where(v != "", "")
    o = o.str.strip()
    return o.where(o != "", None)


def _cle(s):
    return s.fillna("").str.upper().str.replace(r"\(?มหาชน\)?|บริษัท|บมจ\.?|บจก\.?|หจก\.?|ห้างหุ้นส่วน|สามัญ|นิติบุคคล|จำกัด|CO\.?,? ?LTD\.?|LIMITED|[^\w\u0E31\u0E34-\u0E3A\u0E47-\u0E4E]|_", "", regex=True)


def _usines(R):
    pd = R.pd; D = []; N = {"fid": "fid", "ชื่อโรงงาน": "nom", "ประกอบกิจการ": "act", "รหัสประเภท": "type", "เลขที่": "a1", "หมู่": "a2", "ซอย": "a3", "ถนน": "a4", "ตำบล": "a5", "อำเภอ": "ville", "จังหวัด": "prov", "รหัสไปรษณีย์": "cp", "เงินทุนรวม (ล้านบาท)": "cap", "คนงานรวม": "eff", "ปีที่อนุญาต": "an"}
    for k in ("factype3", "factype2", "factype101-105-106", "fac-eec-class3", "fac-10scurve"):
        time.sleep(10); d = _prendre(R, DIW + k, "download", "diw"); D.append(d.rename(columns=N)[list(N.values())])
    f = pd.concat(D, ignore_index=True); f = f[f["fid"].fillna("").str.fullmatch(r"\d{10,16}")].drop_duplicates("fid"); f["src"] = S_DIW; _p("usines autorisées", len(f))
    V = {"FID": "fid", "FNAME": "nom", "OBJECT": "act", "CLASS": "type", "FADDR": "a1", "FMOO": "a2", "SOI": "a3", "ROAD": "a4", "TUMNAME": "a5", "AMPNAME": "ville", "PROVNAME": "prov", "ZIPCODE": "cp", "ONAME": "titulaire", "TRADE": "trade"}; G = []
    for k in range(13, 97):
        u = f"https://userdb.diw.go.th/factory/P{k}.xls"
        if k in (28, 29, 59, 68, 69, 78, 79, 87, 88, 89):
            continue
        if not R.permis(u):
            raise RuntimeError("th : interdit par robots.txt")
        time.sleep(1.2); d = pd.read_excel(io.BytesIO(R.get(u, 120)), dtype=str)
        for c in ("CAPLAND", "CAPBUID", "CAPMACH", "CAPWORK", "MANSK", "MANNOSK", "WOMSK", "WOMNONSK", "EXPERT", "TECH"):
            d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0)
        e = d.rename(columns=V)[list(V.values())].copy(); e["cap"] = ((d["CAPLAND"] + d["CAPBUID"] + d["CAPMACH"] + d["CAPWORK"]) / 1e6).round(3).astype(str)
        e["eff"] = d[["MANSK", "MANNOSK", "WOMSK", "WOMNONSK", "EXPERT", "TECH"]].sum(axis=1).astype(int).astype(str); G.append(e)
    g = pd.concat(G, ignore_index=True); g = g[g["fid"].fillna("").str.fullmatch(r"\d{10,16}")].drop_duplicates("fid")
    for c in g.columns:
        g[c] = g[c].astype("string").str.replace(r"\s+", " ", regex=True).str.strip()
    g["trade"] = g["trade"].where(g["trade"].fillna("").str.fullmatch(r"0\d{12}")); g["src"] = S_DIW0
    f = f.merge(g[["fid", "trade", "titulaire"]], on="fid", how="left"); g = g[~g["fid"].isin(set(f["fid"]))]
    _p("usines de 2024 absentes de la liste en cours", len(g), "; avec numéro de société", int(g["trade"].notna().sum()), "; liste en cours avec numéro", int(f["trade"].notna().sum()))
    f = pd.concat([f, g], ignore_index=True)
    soc = f["titulaire"].fillna("").str.contains(SOC); f["nom"] = f["titulaire"].where(soc & f["trade"].notna(), f["nom"]).fillna(f["nom"]); f = f.drop(columns="titulaire")   # jamais le titulaire quand c'est une personne
    return f[f["nom"].fillna("").str.len() > 1]


def assembler(R):
    pd = R.pd; code = _secret(R)
    d = _tva(R); N = "เลขผู้เสียภาษีอากร"; nom = "ชื่อผู้ประกอบการ"
    d[N] = d[N].str.replace(r"\D", "", regex=True).fillna(""); d = d[(d[N].str.len() == 13) & (d[nom].fillna("").str.len() > 1)]
    d["b"] = pd.to_numeric(d["เลขที่สาขา"], errors="coerce").fillna(99999).astype(int); d["date"] = _date(R, d["วันที่ได้รับอนุมัติ"]); _p("dates lues", round(d["date"].notna().mean(), 3))
    d = d.sort_values([N, "b"], kind="stable"); nb = d.groupby(N).size(); mi = d.groupby(N)["date"].min(); d = d.drop_duplicates(N).reset_index(drop=True)
    phys = ~d[N].str.startswith("0"); _p("TVA :", len(d), "entreprises,", int(phys.sum()), "personnes physiques")
    o = pd.DataFrame({"numero": d[N].where(~phys, d[N].map(lambda n: "" if n[0] == "0" else code(n))), "nom": d[nom], "individuelle": phys, "statut": "actif", "code_postal": d["รหัสไปรษณีย์"].where(d["รหัสไปรษณีย์"].fillna("").str.fullmatch(r"\d{5}")), "ville": d["อำเภอ"]})
    o["numero_registre"] = d[N].where(~phys, None); o["x_region"] = d["จังหวัด"]; o["x_date_tva"] = d[N].map(mi); o["x_etablissements"] = d[N].map(nb).astype(str)
    e = d["ชื่อสถานประกอบการ"].fillna(""); o["x_nom_etablissement"] = e.where((e != "") & (e != d[nom]) & ~e.str.fullmatch(r"[-. ]*"), None)
    o["x_adresse"] = _joindre(R, d, [("ชื่ออาคาร", ""), ("เลขที่ห้อง", "ห้อง "), ("ชั้นที่", "ชั้น "), ("ชื่อหมู่บ้าน", ""), ("เลขที่ตั้ง", ""), ("หมู่", "หมู่ "), ("ซอย", "ซอย "), ("แยก", "แยก "), ("ถนน", "ถนน "), ("ตำบล", "ตำบล/แขวง ")])
    o["source"] = S_RD; o["licence"] = ODC; del d
    # établissements enregistrés de Samut Sakhon : numéro, forme, activité
    s = _prendre(R, SKN, "csv", "skn"); s = s[s["เลขทะเบียน"].fillna("").str.fullmatch(r"\d{12,13}")]; s["n"] = s["เลขทะเบียน"].str.zfill(13); s = s[s["n"].str.startswith("0")].drop_duplicates("n").set_index("n")
    act = {n: a for n, a in s["วัตถุประสงค์"].items() if isinstance(a, str) and a}; cod = s["รหัสวัตถุประสงค์"].to_dict()
    x = s[~s.index.isin(set(o["numero"]))]; _p("Samut Sakhon", len(s), "; hors TVA", len(x))
    o = pd.concat([o, pd.DataFrame({"numero": x.index, "numero_registre": x.index, "nom": x["ชื่อ"].values, "individuelle": False, "statut": "autre", "forme_brute": x["รูปแบบสถานประกอบการ"].values, "x_region": "สมุทรสาคร", "source": S_SKN, "licence": "licence non précisée"})], ignore_index=True)
    o["activite_brute"] = o["numero"].map(act); o["x_code_objet"] = o["numero"].map(cod)
    # sociétés anonymes publiques : état, date et capital du registre
    t = pd.read_parquet(io.BytesIO(R.get(SPI))).astype("string"); t = t[t["juristic_id"].fillna("").str.fullmatch(r"0\d{12}")].drop_duplicates("juristic_id").set_index("juristic_id"); x = t[~t.index.isin(set(o["numero"]))]; _p("sociétés publiques", len(t), "; hors TVA", len(x))
    o = pd.concat([o, pd.DataFrame({"numero": x.index, "numero_registre": x.index, "nom": x["name_th"].values, "individuelle": False, "source": S_SPI, "licence": "CC BY 4.0"})], ignore_index=True)
    ouvert = lambda v: "actif" if v in ("ยังดำเนินกิจการอยู่", "ฟื้นฟู", "คืนสู่ทะเบียน") else "radie" if re.search("เลิก|เสร็จการชำระบัญชี|ควบ|ร้าง|แปรสภาพ", v) else "autre"
    i = o["numero"].isin(t.index); o["date_debut"] = None; o["x_capital"] = None; o["x_situation"] = None; o["x_nom_en"] = None; k = o.loc[i, "numero"]
    o.loc[i, "statut"] = k.map(t["status"].fillna("").map(ouvert)); o.loc[i, "date_debut"] = k.map(_date(R, t["registered_date"])); o.loc[i, "x_capital"] = k.map(t["registered_capital"]); o.loc[i, "x_situation"] = k.map(t["status"]); o.loc[i, "x_nom_en"] = k.map(t["name_en"])
    # usines : rattachées par le numéro de société, sinon par le nom complet quand il est unique, sinon ligne à part
    f = _usines(R); C = o[~o["individuelle"].astype(bool)]; q = _cle(C["nom"]); u = q[(q.str.len() > 3) & ~q.duplicated(keep=False)]; nom2 = dict(zip(u, C.loc[u.index, "numero"])); ent = f["nom"].str.contains(SOC)
    p = _cle(f["nom"]).map(nom2).where(ent); f["num"] = f["trade"].fillna(p); _p("usines", len(f), "; par numéro", int(f["trade"].notna().sum()), "; par nom", int((f["trade"].isna() & p.notna()).sum()))
    f["ent"] = ent | f["trade"].notna(); reste = f["num"].isna(); cl = _cle(f["nom"]) + "|" + f["prov"].fillna(""); g = f[reste & f["ent"]].sort_values("fid"); prem = g.groupby(cl[g.index])["fid"].first(); f.loc[g.index, "num"] = "F" + cl[g.index].map(prem); f["num"] = f["num"].fillna("F" + f["fid"])
    f["cap"] = pd.to_numeric(f["cap"], errors="coerce"); f["eff"] = pd.to_numeric(f["eff"], errors="coerce"); f["ad"] = _joindre(R, f, [("a1", ""), ("a2", "หมู่ "), ("a3", "ซอย "), ("a4", "ถนน "), ("a5", "ตำบล/แขวง ")])
    G = f.groupby("num", sort=False); A = pd.DataFrame({"act": G["act"].first(), "type": G["type"].agg(lambda s: ", ".join(sorted(set(s.dropna()))[:8])), "eff": G["eff"].sum(), "cap": G["cap"].sum().round(3), "nb": G.size(), "nom": G["nom"].first(), "ent": G["ent"].first(), "ad": G["ad"].first(), "ville": G["ville"].first(), "cp": G["cp"].first(), "prov": G["prov"].first(), "src": G["src"].first(), "fid": G["fid"].first()})
    x = A[~A.index.isin(set(o["numero"]))]; _p("entreprises d'usine", len(A), "; nouvelles", len(x), "; dont à nom de société", int(x["ent"].sum()))
    o = pd.concat([o, pd.DataFrame({"numero": x.index, "numero_registre": [n if n[0] == "0" else None for n in x.index], "nom": x["nom"].values, "individuelle": ~x["ent"].values.astype(bool), "statut": "autre", "ville": x["ville"].values, "code_postal": x["cp"].where(x["cp"].fillna("").str.fullmatch(r"\d{5}")).values, "x_region": x["prov"].values, "x_adresse": x["ad"].values, "source": x["src"].values, "licence": [ODC if s == S_DIW else "licence non précisée" for s in x["src"]]})], ignore_index=True)
    k = o["numero"]; i = k.isin(A.index); o["activite_brute"] = o["activite_brute"].fillna(k.map(A["act"])); T = lambda c: k.map(A[c]).where(i)
    o["x_usines"] = T("nb").astype("Int64").astype("string"); o["x_type_usine"] = T("type"); o["x_effectif"] = T("eff").where(lambda s: s > 0).astype("Int64").astype("string"); o["x_capital_usine_mio_thb"] = T("cap").where(lambda s: s > 0).astype("string"); o["x_numero_usine"] = T("fid")
    # forme et année : lues dans le numéro officiel (0, province, forme, année bouddhique, rang, contrôle)
    j = k.str.match(r"0[1-9]\d[2357]\d{9}$"); o["forme_brute"] = o["forme_brute"].where(o["forme_brute"].notna(), k.str[3].map(FORMES).where(j)); a = pd.to_numeric(k.str[4:7].where(j), errors="coerce") + 1457
    o["x_annee_immatriculation"] = a.where(a.between(1900, 2026)).astype("Int64").astype("string"); o.loc[o["forme_brute"].isna() & o["individuelle"].astype(bool), "forme_brute"] = "บุคคลธรรมดา"; o["pays"] = "th"; o["id"] = "th:" + k
    return o


def recolte(R):
    pd = R.pd; o = assembler(R)
    if o["id"].duplicated().any() or int((o["source"] == S_RD).sum()) < 500000:
        raise RuntimeError(f"th : lecture anormale ({len(o)} lignes, {int(o['id'].duplicated().sum())} doublons)")
    n = len(o); o = R.avec_ancienne("th", o); a = o.iloc[n:]; c = a["numero_registre"].fillna("").astype(str).str.replace(r"\D", "", regex=True); lien = a[c.isin(set(o["numero"].iloc[:n]))]
    if "lei" in lien and len(lien):   # même société déjà lue sous son numéro officiel : on garde une ligne, avec son LEI
        m = dict(zip(c[lien.index], lien["lei"])); o.loc[o.index[:n], "lei"] = o["numero"].iloc[:n].map(m)
    o = o.drop(index=lien.index).reset_index(drop=True); _p("base d'avant :", len(a), "lignes,", len(lien), "reliées par le numéro officiel")
    _p("formes", o["forme_brute"].value_counts().head(8).to_dict(), "statuts", o["statut"].value_counts().to_dict(), "individuelles", int(o["individuelle"].fillna(False).astype(bool).sum()), "sans nom", round(o["nom"].isna().mean(), 4)); _p("remplies", {c: round(float(o[c].notna().mean()), 3) for c in o.columns})
    R.ecrire("th", o, {"source": "Revenue Department (data.rd.go.th), liste mensuelle des inscrits à la TVA ; Department of Industrial Works, usines autorisées", "licence": "Open Data Common", "lu_le": time.strftime("%Y-%m-%d"), "partiel": True, "registre": False, "note": "entreprises inscrites à la TVA et en activité, plus usines autorisées ; le registre du commerce (DBD) refuse l'accès automatique ; numéros de personnes remplacés"})


def sonde(R):   # service public du ministère du Commerce : fiche par numéro (exemple de sa propre page, puis le même service une seconde fois)
    for n in ("0105537004444", "0107537000521"):
        t = _voir(R, "https://dataapi.moc.go.th/juristic?juristic_id=" + n).decode("utf-8", "replace")
        try:
            j = json.loads(t); j = j[0] if isinstance(j, list) and j else j
            _p("moc champs", {k: (v if re.search(r"(?i)status|type|date", k) else type(v).__name__ + (str(list(v[0] if isinstance(v, list) and v and isinstance(v[0], dict) else v)[:12]) if isinstance(v, (dict, list)) else "")) for k, v in j.items()} if isinstance(j, dict) else type(j).__name__)
        except Exception as x:
            _p("moc", type(x).__name__, t[:150])
