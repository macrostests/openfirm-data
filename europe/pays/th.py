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


LISTES = """kalasin/operator nakhonratchasima/2569 nakhonratchasima/dataset_19_02_2022 nonthaburi/66cost phangnga/dataset_00_010 phangnga/dataset_00_013 chiangmai/68_88 chiangmai/68_89 lopburi/50 lopburi/12_308 sakonnakhon/skn_cpd_001 sakonnakhon/snk_cpd_67_041 suratthani/dataset_21_22 nakhonsawan/dataset_31_14 uttaradit/dbd ratchaburi/mocreport udonthani/dataset-udon02 prachuapkhirikhan/legalentity saraburi/business-category pathumthani/dataset_report_579 kanchanaburi/registered-of-juristic-person sakaeo/dit-01 nakhonpathom/nt-restaurant loei/dataset_23_02""".split()


def sonde(R):
    d = _tva(R); _p(d.shape); _profil(d, "tva")
    n = d["เลขผู้เสียภาษีอากร"].fillna(""); _p("début du numéro", n.str[:1].value_counts().to_dict(), "longueurs", n.str.len().value_counts().head().to_dict(), "distincts", n.nunique(), "sociétés", n[n.str.startswith("0")].nunique(), "type", n[n.str.startswith("0")].drop_duplicates().str[3].value_counts().to_dict())
    s = d[n.str.startswith("0")]; _p("mots de forme", s["ชื่อผู้ประกอบการ"].str.contains("บริษัท|ห้างหุ้นส่วน|จำกัด").mean(), "autre", (~s["ชื่อผู้ประกอบการ"].str.contains(SOC)).sum(), "vides", (d["ชื่อผู้ประกอบการ"].fillna("") == "").sum()); del d, s
    for x in LISTES:
        v, k = x.split("/"); u = f"https://{v}.gdcatalog.go.th/dataset/{k}"; b = _voir(R, u); L = _liens(b, u, r"(?i)/download/.*[.](csv|xlsx)")
        for f in L[-1:]:
            time.sleep(8)
            try:
                R.permis(f) and R.telecharger(f, "/tmp/l.bin"); e = _csv(R, "/tmp/l.bin"); c = {c: int(e[c].fillna("").str.fullmatch(r"\d{13}").sum()) for c in e.columns}; _p("liste", x, len(L), e.shape, [c[:25] for c in e.columns][:9], {k: v for k, v in c.items() if v})
            except Exception as y:
                _p("liste", x, type(y).__name__, str(y)[:80])
    _p("robots moc", _voir(R, "https://dataapi.moc.go.th/robots.txt")[:300])
    b = _voir(R, "https://data.moc.go.th/OpenData/Juristic").decode("utf-8", "replace"); _p("moc", sorted(set(re.findall(r"dataapi[^\"'<> ]*|juristic[_?][^\"'<> ]*|api_endpoint[^\n]{0,200}", b)))[:20])
    for u in ("https://dataapi.moc.go.th/juristic?juristic_id=0107544000108",):
        t = _voir(R, u).decode("utf-8", "replace")
        try:
            j = json.loads(t); j = j[0] if isinstance(j, list) and j else j; _p("moc champs", {k: (v if k in ("status", "juristicStatus", "juristicType", "registerDate") else type(v).__name__) for k, v in j.items()} if isinstance(j, dict) else type(j).__name__)
        except Exception as x:
            _p("moc", type(x).__name__, t[:150])
