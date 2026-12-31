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


def sonde(R):
    for b in (TN, "https://data.haiphong.gov.vn", "https://congdulieu.danang.gov.vn", "https://data.gov.vn", "https://opendata.quangninh.gov.vn", "https://opendata.binhduong.gov.vn", "https://opendata.lamdong.gov.vn", "https://opendata.cantho.gov.vn", "https://hcmtax.gov.vn", "https://muasamcong.mpi.gov.vn", "https://baohiemxahoi.gov.vn"):
        print("[robots]", b, robots(R, b), flush=True); time.sleep(1)
    for k in HCM:
        b = lire(R, GS % k, 200000000); print("[vn] classeur", k, len(b or b""), (b or b"")[:4], flush=True)
        if b and b[:2] == b"PK":
            forme(b)
    x = lire(R, DX); c = (x or b"").decode("utf-8", "replace"); print("[vn] dongxoai", len(c), re.findall(r'href="([^"]*download=1[^"]*)"', c)[:6], flush=True)
    for u in ("https://www.sggp.org.vn/tphcm-cong-bo-danh-sach-lam-sach-ma-so-thue-hon-684000-truong-hop-post873816.html", "https://namhonglinh.hatinh.gov.vn/vi/bai-viet/phoi-hop-cong-khai-danh-sach-nguoi-nop-thue-thuoc-trang-thai-03-06", "https://thuevacuocsong.vn/thue-tp-ha-noi-cong-khai-danh-sach-nguoi-nop-thue-ngung-hoat-dong-nhung-chua-dong-ma-so-thue-36276", "http://www.luatnguyen.vn/van-ban-moi/chien-dich-lam-sach-ma-so-thue-tai-tp-ho-chi-minh-2418.html", "https://hanoimoi.vn/ha-noi-cong-khai-hon-150-000-ma-so-thue-can-ra-soat-xu-ly-1214111.html", "https://vtv.vn/ha-noi-cong-khai-danh-sach-can-ra-soat-ma-so-thue-100260728230046203.htm", "https://thoibaotaichinhvietnam.vn/thue-tinh-bac-ninh-cong-khai-thong-tin-23-324-nguoi-nop-thue-o-trang-thai-03-va-06-200582.html"):
        x = lire(R, u); c = (x or b"").decode("utf-8", "replace"); print("[vn] page", u[:90], len(c), liens(u, c)[:20], flush=True)
    x = lire(R, "https://drive.google.com/embeddedfolderview?id=1eQyjG_fmEjCAH4B2chVMCrjOqTAqDl0u"); c = (x or b"").decode("utf-8", "replace"); print("[vn] bac ninh", len(c), re.findall(r'href="([^"]+)".*?flip-entry-title">([^<]*)', c, re.S)[:30], flush=True)


def recolte(R):
    raise RuntimeError("pas encore écrit")
