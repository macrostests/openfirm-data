"""Viêt Nam : listes officielles de contribuables (fisc) et portails de données ouvertes des provinces."""
import re, json, time, html as H, urllib.parse, urllib.request, urllib.error

BASE = "https://thuvienphapluat.vn/hoi-dap-phap-luat/"
PAGES = """danh-sach-150461-nnt-co-ma-so-thue-o-trang-thai-03-va-trang-thai-06-do-thue-tp-ha-noi-cong-bo-ra-sa-138098964
thue-tp-ho-chi-minh-cong-bo-danh-sach-464000-nguoi-nop-thue-trang-thai-mst-03-va-06-chi-tiet-ra-sao-138099043
thue-tp-can-tho-cong-bo-danh-sach-3596-nguoi-nop-thue-trang-thai-mst-03-va-06-chi-tiet-ra-sao-138099033
thue-tinh-ha-tinh-cong-bo-danh-sach-859-nguoi-nop-thue-trang-thai-mst-03-va-06-chi-tiet-ra-sao-138099038
thue-tinh-gia-lai-cong-bo-danh-sach-9888-nguoi-nop-thue-trang-thai-mst-03-va-06-chi-tiet-ra-sao-138099233
danh-sach-23324-nguoi-nop-thue-trang-thai-mst-03-va-06-duoc-thue-tinh-bac-ninh-cong-bo-chi-tiet-ra--138097824
danh-sach-16548-nnt-tinh-lam-dong-co-trang-thai-mst-03-va-trang-thai-mst-06-cong-khai-nhu-the-nao-138099232
lao-cai-cong-bo-danh-sach-8123-nnt-trang-thai-mst-03-06-chi-tiet-the-nao-138099239
danh-sach-31793-nnt-tinh-nghe-an-co-trang-thai-mst-03-va-trang-thai-mst-06-cong-khai-nhu-the-nao-138099242
danh-sach-25532-nnt-tinh-phu-tho-co-trang-thai-mst-03-va-trang-thai-mst-06-cong-khai-nhu-the-nao-138099172
danh-sach-3176-nnt-tinh-quang-ngai-co-trang-thai-mst-03-va-trang-thai-mst-06-cong-khai-nhu-the-nao-138099044
danh-sach-17305-nnt-tinh-quang-tri-co-trang-thai-mst-03-va-trang-thai-mst-06-cong-khai-nhu-the-nao-138098873
danh-sach-1354-nnt-tinh-lai-chau-co-trang-thai-mst-03-va-trang-thai-mst-06-cong-khai-nhu-the-nao-138098872
thai-nguyen-cong-bo-danh-sach-2644-nnt-trang-thai-mst-03-06-chi-tiet-the-nao-138099200
thanh-hoa-cong-bo-danh-sach-3558-nnt-trang-thai-mst-03-06-chi-tiet-the-nao-138099198
vinh-long-cong-bo-danh-sach-551-nnt-trang-thai-mst-03-06-chi-tiet-the-nao-138099238
cao-bang-cong-bo-danh-sach-258-nnt-trang-thai-mst-03-06-chi-tiet-the-nao-138099202
da-nang-cong-bo-danh-sach-19828-nnt-trang-thai-mst-03-06-chi-tiet-the-nao-138099132
dak-lak-cong-bo-danh-sach-448-nnt-trang-thai-mst-03-06-chi-tiet-the-nao-138099205
dien-bien-cong-bo-danh-sach-451-nnt-trang-thai-mst-03-06-chi-tiet-the-nao-138099237
dong-nai-cong-bo-danh-sach-7199-nnt-trang-thai-mst-03-06-chi-tiet-the-nao-138099137
hai-phong-cong-bo-danh-sach-39855-nnt-trang-thai-mst-03-06-chi-tiet-the-nao-138099000
tay-ninh-cong-bo-danh-sach-4475-nnt-trang-thai-mst-03-06-chi-tiet-the-nao-138099199
tong-hop-danh-sach-nnt-trang-thai-mst-03-va-06-cua-34-tinh-thanh-moi-nhat-nam-2026-chi-tiet-ra-sao-138099298""".split()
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


def sonde(R):
    for p in PAGES:
        x = lire(R, BASE + p + ".html")
        if x:
            c = x.decode("utf-8", "replace"); print(f"[vn] {p[:60]}", len(c), liens(BASE, c)[:30], flush=True)
    for u in ("https://cdn.thuvienphapluat.vn/uploads/Hoidapphapluat/2026/NVT/thang07/ngay25/03%20C%C3%B4ng%20khai.xlsx", "https://cdn.thuvienphapluat.vn/uploads/Hoidapphapluat/2026/TTTT/260725/06%20cong%20khai.xlsx"):
        h = lire(R, u, tete=True); print("[vn] fichier", u[-40:], h and {k: h.get(k) for k in ("Content-Length", "Last-Modified", "Content-Type")}, flush=True)
    for b in ("https://data.tayninh.gov.vn", "https://data.haiphong.gov.vn", "https://opendata.danang.gov.vn", "https://congdulieu.danang.gov.vn", "https://opendata.hochiminhcity.gov.vn", "https://data.hochiminhcity.gov.vn", "https://opendata.lamdong.gov.vn", "https://data.gov.vn", "https://data.hanoi.gov.vn", "https://opendata.quangninh.gov.vn", "https://data.quangninh.gov.vn", "https://opendata.dongnai.gov.vn", "https://opendata.binhduong.gov.vn", "https://data.dongthap.gov.vn", "https://opendata.cantho.gov.vn", "https://opendata.vinhphuc.gov.vn", "https://opendata.langson.gov.vn", "https://opendata.gialai.gov.vn"):
        u = b + "/dataset?q=" + urllib.parse.quote("danh sách doanh nghiệp"); x = lire(R, u)
        if x:
            c = x.decode("utf-8", "replace"); d = list(dict.fromkeys(re.findall(r'href="(?:/[a-z]{2}(?:_[A-Z]+)?)?/dataset/([\w-]+)"', c))); print(f"[vn] {b}", len(c), len(d), d[:25], "" if d else txt(c)[:200], flush=True)
    x = lire(R, "https://data.tayninh.gov.vn/dataset/danh-sach-dang-ky-doanh-nghiep")
    if x:
        c = x.decode("utf-8", "replace"); print("[vn] tn", txt(c)[:1200], liens("https://data.tayninh.gov.vn/", c)[:40], flush=True)
    for u in ("https://www.gdt.gov.vn/wps/portal", "https://hanoi.gdt.gov.vn/wps/portal", "https://hcmtax.gov.vn/", "https://tphcm.gdt.gov.vn/wps/portal", "https://gialai.gdt.gov.vn/wps/portal"):
        x = lire(R, u); c = (x or b"").decode("utf-8", "replace"); print("[vn]", u, len(c), "captcha" in c.lower(), txt(c)[:300], [l for l in liens(u, c)][:10], [t for t in re.findall(r">([^<>]*(?:CÔNG KHAI|ông khai)[^<>]*)<", c)][:12], flush=True)
    vus = set()
    for q in ("vietnam compan", "vietnamese compan", "vietnam business", "vietnam enterprise", "doanh-nghiep", "doanh nghiep", "ma-so-thue", "masothue", "mst", "cong-ty", "cong ty", "vietnam tax", "vn-company", "dkkd"):
        x = lire(R, "https://huggingface.co/api/datasets?limit=30&sort=downloads&search=" + urllib.parse.quote(q))
        r = [(d["id"], next((g[8:] for g in d.get("tags", []) if g.startswith("license:")), "?")) for d in json.loads(x or b"[]")]
        r = [k for k in r if k[0] not in vus]; vus |= {k[0] for k in r}; print("[hf]", q, r, flush=True)
    for q in ("vietnam company", "vietnam companies dataset", "masothue", "ma so thue", "danh sach doanh nghiep", "vietnam business registry", "doanh nghiep viet nam data"):
        x = lire(R, "https://api.github.com/search/repositories?per_page=20&q=" + urllib.parse.quote(q))
        print("[gh]", q, [(d["full_name"], (d.get("license") or {}).get("spdx_id"), d["size"] // 1000) for d in json.loads(x or b"{}").get("items", [])], flush=True)


def recolte(R):
    raise RuntimeError("pas encore écrit")
