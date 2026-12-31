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


HANOI = ("1FfSpWaUcxaFbckJITXrFbDONztKXESBM", "13R_IyX3RiiTdKjYhqtqO9Xh49HqBxujQ")   # Thuế TP Hà Nội, 03 et 06
VUES = """https://thanhnien.vn/danh-sach-58153-doanh-nghiep-tai-ha-noi-ngung-hoat-dong-nhung-chua-dong-ma-so-thue-185260725184302156.htm
https://thuehaiquan.tapchikinhtetaichinh.vn/thue-tp-ha-noi-cong-khai-tren-100-000-nguoi-nop-thue-o-trang-thai-03-06-166459.html
https://thuehaiquan.tapchikinhtetaichinh.vn/thue-tp-ha-noi-cong-khai-danh-sach-ma-so-thue-trang-thai-03-06-171300.html
https://thoibaotaichinhvietnam.vn/thue-tp-ha-noi-cong-khai-danh-sach-150-459-nguoi-nop-thue-ngung-hoat-dong-can-ra-soat-ma-so-thue-201336.html
https://hanoionline.vn/ha-noi-cong-khai-hon-150000-doanh-nghiep-vi-pham-thue-246409981.htm
https://thoibaotaichinhvietnam.vn/thue-tp-hai-phong-day-nhanh-tien-do-lam-sach-ma-so-thue-206871.html
https://markettimes.vn/co-quan-thue-cong-khai-danh-sach-317-nguoi-nop-thue-can-chu-y-thong-tin-nay-130316.html
https://doanhnhan.baophapluat.vn/thue-hai-phong-xu-ly-hang-chuc-nghin-ho-so-ton-dong-de-lam-sach-ma-so-thue.html
https://thoibaotaichinhvietnam.vn/thue-tp-da-nang-day-nhanh-tien-do-lam-sach-ma-so-thue-204316.html
https://thoibaotaichinhvietnam.vn/thue-tp-da-nang-lam-sach-ma-so-thue-xay-dung-moi-truong-kinh-doanh-minh-bach-208181.html
https://thuehaiquan.tapchikinhtetaichinh.vn/thue-tp-da-nang-xu-ly-hang-nghin-ma-so-thue-ton-dong-167694.html
https://thuehaiquan.tapchikinhtetaichinh.vn/thanh-hoa-diem-ten-hon-1-600-nguoi-nop-thue-ngung-hoat-dong-va-khong-con-tai-dia-chi-dang-ky-163879.html
https://thoibaotaichinhvietnam.vn/hon-100-nghin-ma-so-thue-tren-dia-ban-tinh-thanh-hoa-can-lam-sach-201646.html
https://cafef.vn/tat-ca-doanh-nghiep-ho-kinh-doanh-ca-nhan-co-ten-trong-danh-sach-sau-nhanh-chong-lien-he-voi-co-quan-thue-188260813163637759.chn
https://thoibaotaichinhvietnam.vn/thue-tinh-gia-lai-trien-khai-chien-dich-lam-sach-ma-so-thue-vi-moi-truong-kinh-doanh-minh-bach-198009.html
https://thuehaiquan.tapchikinhtetaichinh.vn/thue-tinh-dak-lak-tang-toc-lam-sach-ma-so-thue-167359.html
https://thuehaiquan.tapchikinhtetaichinh.vn/ca-mau-xu-ly-gan-12-000-nguoi-nop-thue-trang-thai-03-06-trong-chien-dich-lam-sach-ma-so-thue-164753.html
https://thuehaiquan.tapchikinhtetaichinh.vn/thue-tinh-an-giang-de-nghi-891-doanh-nghiep-khan-truong-hoan-tat-thu-tuc-cham-dut-hoat-dong-166968.html
https://thoibaotaichinhvietnam.vn/thue-tinh-bac-ninh-tiep-tuc-cong-khai-thong-tin-78-341-ho-kinh-doanh-can-ra-soat-lam-sach-ma-so-thue-201354.html
https://dantri.com.vn/bat-dong-san/xem-danh-sach-2893-doanh-nghiep-ca-nhan-no-thue-do-thue-tphcm-cong-bo-20260907203441636.htm
https://www.vietnamplus.vn/thanh-pho-ho-chi-minh-cong-khai-hon-4600-truong-hop-no-thue-post1109287.vnp
https://thaitrien.com/danh-sach-81-880-nguoi-doanh-nghiep-no-thue-cua-29-thue-co-so-va-thue-tp-hcm-tinh-den-thang-3-2026-cong-bo/
https://congthuong.vn/cong-khai-danh-sach-74-to-chuc-doanh-nghiep-tai-thanh-pho-hue-no-thue-459052.html
https://hanoi.baohiemxahoi.gov.vn/Pages/ds-don-vi-cham-dong-bhxh-bhyt-bhtn.aspx
https://tphcm.baohiemxahoi.gov.vn/Pages/don-vi-no-bhxh-bhyt-bhtn.aspx
https://dientuungdung.vn/ha-noi-cong-khai-danh-sach-22281-don-vi-cham-dong-tron-dong-bao-hiem-16569.html
https://doanhnghiephoinhap.vn/ha-noi-diem-ten-gan-20600-doanh-nghiep-chay-i-cham-tron-dong-bhxh-145987.html
https://doanhnghiephoinhap.vn/ha-noi-cong-khai-hon-150000-ma-so-thue-ngung-hoat-dong-canh-bao-nhieu-rui-ro-phap-ly-144504.html
https://doanhnghiephoinhap.vn/cong-khai-hon-11900-ma-so-thue-can-hoan-tat-thu-tuc-cham-dut-hieu-luc-145168.html""".split()


def sonde(R):
    G = set(HCM)
    for u in VUES:
        x = lire(R, u); c = (x or b"").decode("utf-8", "replace"); l = [k for k in liens(u, c) if "opensearch" not in k][:15]
        print("[vn] page", u.split("/")[2], u.split("/")[-1][:60], len(c), [k[:170] for k in l], flush=True)
        for k in re.findall(r"spreadsheets/d/([\w-]{20,})", " ".join(l)):
            if k not in G and k not in HANOI:
                G.add(k); print("[vn] nouveau classeur", k, flush=True); b = lire(R, GS % k, 200000000)
                if b and b[:2] == b"PK":
                    forme(b)
    for k in HANOI:
        b = lire(R, GS % k, 200000000); print("[vn] Hanoï", k, len(b or b""), (b or b"")[:4], flush=True)
        if b and b[:2] == b"PK":
            forme(b)
    for i in (1, 2):
        b = lire(R, DX + f"?download=1&id={i}", 60000000); print("[vn] dongxoai", i, len(b or b""), (b or b"")[:4], flush=True)
        if b and b[:2] == b"PK":
            forme(b)
    R.permis.__defaults__[0].pop(TN, None); u = TN + "/dataset/danh-sach-dang-ky-doanh-nghiep"
    for _ in range(3):
        if R.permis(u):
            break
        R.permis.__defaults__[0].pop(TN, None); time.sleep(20)
    x = lire(R, u); c = (x or b"").decode("utf-8", "replace"); print("[tn]", len(c), sorted(set(re.findall(r"/resource/[0-9a-f-]{36}[^\"]*", c)))[:60], re.findall(r'href="(http[^"]*(?:licen|creative|opendef)[^"]*)', c)[:4], flush=True)
    for r in sorted(set(re.findall(r"/resource/([0-9a-f-]{36})", c)))[:3]:
        time.sleep(9); y = lire(R, f"{u}/resource/{r}"); p = (y or b"").decode("utf-8", "replace"); print("[tn]", r, txt(p)[600:1500], [l for l in liens(TN + "/", p)][:5], flush=True)


def recolte(R):
    raise RuntimeError("pas encore écrit")
