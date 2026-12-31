"""Viêt Nam : listes officielles de contribuables (fisc) et portails de données ouvertes des provinces."""
import re, json, time, html as H, urllib.parse, urllib.request, urllib.error

REFUS = set()


def lire(R, u, n=6000000, tete=False):
    h = urllib.parse.urlsplit(u).netloc
    if h in REFUS:
        return None
    if not R.permis(u):
        print("[vn] robots interdit", u[:160], flush=True); return None
    time.sleep(1.2)
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA, method="HEAD" if tete else "GET"), timeout=90) as r:
            return dict(r.headers) if tete else r.read(n)
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            REFUS.add(h)
        print(f"[vn] HTTP {e.code}", u[:160], flush=True)
    except Exception as e:
        print("[vn] raté", type(e).__name__, str(e)[:100], u[:160], flush=True)


txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
FICH = r"(?i)\.(xlsx?|csv|pdf|zip|rar|json)(\?|$)|drive\.google|docs\.google|/download"


def liens(u, c):
    return list(dict.fromkeys(l for l in (urllib.parse.urljoin(u, H.unescape(x)) for x in re.findall(r'href=["\']([^"\']+)', c)) if re.search(FICH, l)))


TN = "https://data.tayninh.gov.vn"
GS = "https://docs.google.com/spreadsheets/d/%s/export?format=xlsx"
HCM = ("1Ek_na8ggZQBKoEcm-b8YZtK3yc6MphoP", "14FsT3WVuagWB_C3sVuWzSLCJdxgE_loj")   # Thuế TP.HCM, 684 570 contribuables (03 et 06) au 31.08.2026
DX = "https://dongxoai.dongnai.gov.vn/vi/news/thong-bao/ve-viec-cong-khai-danh-sach-nguoi-nop-thue-ngung-hoat-dong-khong-hoat-dong-tai-dia-chi-da-dang-ky-1792.html"


def robots(R, b):
    try:
        with urllib.request.urlopen(urllib.request.Request(b + "/robots.txt", headers=R.UA), timeout=60) as r:
            return f"{r.status} {r.headers.get('Content-Type')} {r.read(700).decode('utf-8', 'replace')!r}"
    except Exception as e:
        return f"{type(e).__name__} {str(e)[:120]}"


def feuilles(b):   # (nom, lignes) de chaque feuille d'un classeur xlsx
    import io, openpyxl
    w = openpyxl.load_workbook(io.BytesIO(b), read_only=True, data_only=True)
    for f in w.worksheets:
        f.reset_dimensions(); yield f.title, f.iter_rows(values_only=True)


def forme(b):
    import collections
    for t, L in feuilles(b):
        n = 0; ent = []; mst = collections.Counter()
        for l in L:
            n += 1; v = [str(x).strip() for x in l if x is not None]
            if n <= 12:
                ent.append([re.sub(r"\d", "9", x)[:30] for x in v][:12] if any(re.search("(?i)MST|mã số|tên|địa chỉ|trạng", x) and len(x) < 40 for x in v) else len(v))
            for x in v:
                if re.fullmatch(r"\d{9,14}(-\d{3})?", x):
                    mst[(re.sub(r"\d", "9", x), x[0] == "8")] += 1
        print("[vn] feuille", t[:40], n, "lignes ; en-têtes", ent, "; numéros", mst.most_common(8), flush=True)


HN = ("https://images2.thanhnien.vn/528068263637045248/2026/7/25/03-cong-khai-17849822035991631533501.xlsx", "https://images2.thanhnien.vn/528068263637045248/2026/7/25/06-cong-khai-17849825175501247753837.xlsx")   # Thuế TP Hà Nội, 07.2026
FISC = "Cục Thuế (listes publiques des contribuables en statut 03 et 06)"
LA = "Sở Tài chính Tây Ninh (données ouvertes, entreprises de l'ancienne province de Long An)"
ORG = r"(?i)c[ôo]ng ?ty|\bcty|\bc\.ty|doanh nghi[ệe]p|\bdn(tn)?\b|tnhh|c[ổo] ph[ầa]n|\bcp\b|chi nh[áa]nh|\bcn\b|v[ăa]n ph[òo]ng|\bvp|h[ợo]p t[áa]c|\bhtx|trung t[âa]m|tr[ưu][ờo]ng|vi[ệe]n|b[ệe]nh|ng[âa]n h[àa]ng|\bban\b|t[ậa]p [đd]o[àa]n|t[ổo]ng|qu[ỹy]|h[ộo]i|li[êe]n|nh[àa] th[ầa]u|x[íi] nghi[ệe]p|nh[àa] m[áa]y|ph[òo]ng|[đd][ạa]i di[ệe]n|\bltd|company|corp|\binc\b|limited|co\.|jsc"
FORMES = ((r"(?i)chi nh[áa]nh|\bcn\b", "Chi nhánh"), (r"(?i)v[ăa]n ph[òo]ng [đd][ạa]i di[ệe]n|\bvp[đd]d", "Văn phòng đại diện"), (r"(?i)[đd][ịi]a [đd]i[ểe]m kinh doanh", "Địa điểm kinh doanh"), (r"(?i)h[ợo]p t[áa]c x[ãa]|\bhtx", "Hợp tác xã"),
          (r"(?i)(tr[áa]ch nhi[ệe]m h[ữu]u h[ạa]n|tnhh).*(m[ộo]t th[àa]nh vi[êe]n|\bmtv\b)", "Công ty trách nhiệm hữu hạn một thành viên"), (r"(?i)tr[áa]ch nhi[ệe]m h[ữu]u h[ạa]n|tnhh", "Công ty trách nhiệm hữu hạn"), (r"(?i)c[ổo] ph[ầa]n|\bctcp|c[ôo]ng ty cp|cty cp", "Công ty cổ phần"),
          (r"(?i)doanh nghi[ệe]p t[ưu] nh[âa]n|\bdntn", "Doanh nghiệp tư nhân"), (r"(?i)h[ợo]p danh", "Công ty hợp danh"))


def plat(t):
    import unicodedata
    t = unicodedata.normalize("NFD", str(t or "").replace("đ", "d").replace("Đ", "D")); return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in t if not unicodedata.combining(c)).lower()).strip()


def cle_ok(n):   # clé du numéro fiscal à 10 chiffres
    return (10 - sum(int(a) * p for a, p in zip(n, (31, 29, 23, 19, 17, 13, 7, 5, 3))) % 11) % 11 == int(n[9])


def colonnes(l):   # position du numéro, du nom, de l'adresse, du statut, de la date dans une ligne d'en-têtes
    P = [plat(v).replace(" ", "") for v in l]; f = lambda *m: next((k for w in m for k, p in enumerate(P) if p.startswith(w)), None)
    return {"n": f("masothue", "masodoanhnghiep", "mst", "msdn", "maso"), "nom": f("tennguoinopthue", "tennnt", "tendoanhngh", "tencongty", "tendn", "tentochuc"), "adr": f("diachikinhdoanh", "diachi", "truso", "sonha"), "a2": f("tenphuong"), "a3": f("tenquan"), "a4": f("tentinh"), "act": f("nganhnghe", "nganh", "linhvuc"), "deb": f("ngaythanhlap", "ngaycap", "ngaydangky", "ngaydk"), "cap": f("vondieule", "von")}


def lignes(grille, src, lic, statut, detail, region, menage, bilan):
    C = None; vu = 0
    for l in grille:
        l = list(l)
        if C is None:
            k = colonnes(l)
            if k["n"] is not None and k["nom"] is not None:
                C = k; bilan["colonnes"] = [str(v)[:35] for v in l if v is not None][:20]
            else:
                vu += 1
                if vu > 30:
                    bilan["sans en-tête"] += 1; return
            continue
        v = lambda q: (re.sub(r"\s+", " ", str(l[C[q]])).strip() or None) if C[q] is not None and C[q] < len(l) and l[C[q]] is not None and str(l[C[q]]) != "nan" else None
        n = re.sub(r"[^\d-]", "", re.sub(r"\.0$", "", v("n") or "")); nom = v("nom"); m = re.fullmatch(r"(\d{8,10})(?:-?(\d{3}))?", n if len(n) != 12 else "")
        if not m or not nom:
            bilan["écartées " + ("sans nom" if not nom else re.sub(r"[^\\W\\d_]", "x", re.sub(r"\\d", "9", v("n") or "vide"))[:24])] += 1; continue
        b = m[1].zfill(10)
        if not cle_ok(b):
            bilan["clé fausse"] += 1; continue
        org = bool(re.search(ORG, nom)); ind = menage if menage is not None else (b[0] == "8" or not org)
        a = ", ".join(w for w in (v("adr"), v("a2"), v("a3"), v("a4")) if w) or None; num = b + (f"-{m[2]}" if m[2] else ""); ville = region; pa = plat(a)
        if region == "Hồ Chí Minh":
            ville = "Bình Dương" if "binh duong" in pa else "Bà Rịa - Vũng Tàu" if "vung tau" in pa else region
        d = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", v("deb") or ""); di = re.match(r"(\d{4})-(\d\d)-(\d\d)", v("deb") or ""); deb = f"{d[3]}-{int(d[2]):02d}-{int(d[1]):02d}" if d and int(d[2]) < 13 else di[0] if di else None
        yield {"id": f"vn:{num}", "pays": "vn", "numero": num, "nom": nom, "forme_brute": "Hộ kinh doanh" if ind else next((f for r, f in FORMES if re.search(r, nom)), None), "statut": statut, "date_debut": deb, "ville": ville, "activite_brute": v("act"), "source": src, "licence": lic, "individuelle": ind,
               "x_adresse": None if ind else a, "x_region": region, "x_statut_detail": detail, "x_capital": v("cap"), "x_numero_siege": b if m[2] else None}


def table(R, b, chemin):
    import io
    if b[:2] == b"PK":
        yield from feuilles(b); return
    if b[:4] == b"\xd0\xcf\x11\xe0":
        for t, g in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str).items():
            yield t, g.itertuples(index=False)
        return
    import csv
    c = next(x for x in (b.decode(e, "replace") for e in ("utf-8-sig", "utf-16", "cp1258")) if x.count("\ufffd") < 50); p = c[:3000]
    yield chemin, csv.reader(io.StringIO(c), delimiter=max(",;\t|", key=p.count))


def sources(R):   # (octets, nom, source, licence, statut, détail, région)
    D = {"03": "Ngừng hoạt động nhưng chưa hoàn thành thủ tục chấm dứt hiệu lực mã số thuế", "06": "Không hoạt động tại địa chỉ đã đăng ký"}
    u = TN + "/dataset/danh-sach-dang-ky-doanh-nghiep"
    for _ in range(4):   # le robots.txt du portail répond une fois sur deux
        if R.permis(u):
            break
        R.permis.__defaults__[0].pop(TN, None); time.sleep(20)
    c = (lire(R, u) or b"").decode("utf-8", "replace"); F = sorted(set(re.findall(r"/dataset/[\w-]+/resource/[0-9a-f-]{36}/download/[^\"?]+", c)), key=lambda f: (0 if "giaithe" in f else 1 if "tamngung" in f else 2, f))
    print("[vn] Long An :", len(F), "fichiers", flush=True)
    for f in F:
        time.sleep(10); b = lire(R, TN + f, 100000000); n = f.split("/")[-1]
        if b:
            yield b, n, LA, "Giấy phép bản quyền mở (licence ouverte du portail)", *(("radie", "Đã giải thể") if "giaithe" in n else ("autre", "Tạm ngừng hoạt động") if "tamngung" in n else ("actif", "Đang hoạt động") if "danghoatdong" in n else ("autre", None)), "Long An"
    for k in HCM:
        yield lire(R, GS % k, 200000000), "hcm " + k[:4], FISC, "non précisée", "autre", D, "Hồ Chí Minh"
    for x in HN:
        yield lire(R, x, 200000000), "hanoi " + x.split("/")[-1][:2], FISC, "non précisée", "autre", D["03" if "/03-" in x else "06"], "Hà Nội"
    for i in (1, 2):
        yield lire(R, DX + f"?download=1&id={i}", 60000000), f"đồng xoài {i}", FISC, "non précisée", "autre", D["03" if i == 1 else "06"], "Đồng Nai"


VUES = """https://vinhphu.nghean.gov.vn/thong-bao/cong-khai-danh-sach-nguoi-nop-thue-co-ma-so-thue-o-trang-thai-03-va-trang-thai-06-1036473
https://yenthanh.nghean.gov.vn/tuyen-truyen/thu-ngo-vv-cong-khai-thong-tin-nnt-va-cong-khai-dau-moi-cong-chuc-ho-tro-chien-dich-lam-sach-ma--1035326
https://opendata.thanhhoa.gov.vn/dataset?q=doanh+nghi%E1%BB%87p
https://opendata.thanhhoa.gov.vn/dataset?q=danh+s%C3%A1ch+doanh+nghi%E1%BB%87p
https://opendata.nghean.gov.vn/dataset?q=doanh+nghi%E1%BB%87p
https://data.haiphong.gov.vn/dataset?q=doanh+nghi%E1%BB%87p""".split()


def sonde(R):   # essai à blanc : comptes et colonnes, rien n'est écrit
    class E:
        pd = R.pd; UA = R.UA; permis = staticmethod(R.permis); avec_ancienne = staticmethod(R.avec_ancienne)
        ecrire = staticmethod(lambda cc, d, x: print(f"[{cc}] à blanc : {len(d)} lignes, noms vides {d['nom'].isna().mean():.4f}, doublons {int(d['id'].duplicated().sum())}, adresses {int(d['x_adresse'].notna().sum())}, activités {int(d['activite_brute'].notna().sum())}, dates {int(d['date_debut'].notna().sum())}", flush=True))
    recolte(E)
    for u in VUES:
        x = lire(R, u); c = (x or b"").decode("utf-8", "replace"); print("[vn] page", u.split("/")[2], u.split("/")[-1][:60], len(c), [k[:170] for k in liens(u, c) if "opensearch" not in k][:20], sorted(set(re.findall(r'href="/dataset/([\w-]+)"', c)))[:40], flush=True)


def recolte(R):
    import collections
    T = []
    for b, nom, src, lic, st, det, reg in sources(R):
        if not b:
            if src == FISC and reg != "Đồng Nai":
                raise RuntimeError(f"vn : {nom} illisible, rien n'est écrit")
            continue
        for t, g in table(R, b, nom):
            B = collections.Counter(); d = det if not isinstance(det, dict) else det["03" if "03" in t else "06"]; n0 = len(T)
            T.extend(lignes(g, src, lic, st, d, reg, None if reg != "Hồ Chí Minh" else "HKD" in t, B)); print(f"[vn] {nom} / {t[:40]} : {len(T) - n0} lignes gardées ; {dict(B)}", flush=True)
    d = R.pd.DataFrame(T); del T
    p = d["source"].eq(LA) & d["statut"].eq("autre") & d["x_statut_detail"].isna(); d["_o"] = p.astype(int) * 2 + d["x_capital"].isna().astype(int)
    n = len(d); d = d.sort_values("_o", kind="stable").drop_duplicates("id").drop(columns="_o").reset_index(drop=True); print(f"[vn] {n} lignes, {len(d)} numéros ; statuts {d['statut'].value_counts().to_dict()} ; sources {d['source'].value_counts().to_dict()} ; régions {d['ville'].value_counts().to_dict()} ; individuelles {int(d['individuelle'].sum())} ; formes {d['forme_brute'].value_counts(dropna=False).to_dict()} ; établissements {int(d['x_numero_siege'].notna().sum())}", flush=True)
    d = R.avec_ancienne("vn", d)
    R.ecrire("vn", d, {"source": FISC + " ; " + LA, "licence": "non précisée (listes du fisc) ; licence ouverte du portail (Long An)", "lu_le": "2026-12-31", "partiel": True, "note": "Hô Chi Minh-Ville (31.08.2026), Hanoï (07.2026), Đồng Xoài : contribuables sans activité ou introuvables à leur adresse ; Long An : liste des entreprises (2025). Pas le registre complet."})
