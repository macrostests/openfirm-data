"""Chine continentale : portails de données ouvertes des provinces et des villes, listes officielles, bourses."""
import re, json, html as H, urllib.parse
from concurrent.futures import ThreadPoolExecutor

PORTAILS = """https://data.sh.gov.cn/ https://opendata.sz.gov.cn/ https://gddata.gd.gov.cn/ https://data.beijing.gov.cn/ https://data.zjzwfw.gov.cn/ https://data.zj.gov.cn/ https://data.sd.gov.cn/ https://data.guizhou.gov.cn/
https://data.gz.gov.cn/ https://data.hangzhou.gov.cn/ https://data.nanjing.gov.cn/ https://data.suzhou.gov.cn/ https://data.wuxi.gov.cn/ https://data.jiangsu.gov.cn/ https://data.fujian.gov.cn/ https://data.xm.gov.cn/ https://data.fuzhou.gov.cn/
https://data.wuhan.gov.cn/ https://data.hubei.gov.cn/ https://data.hunan.gov.cn/ https://data.changsha.gov.cn/ https://data.chengdu.gov.cn/ https://www.scdata.net.cn/ https://data.cq.gov.cn/ https://data.tj.gov.cn/ https://data.hebei.gov.cn/
https://data.henan.gov.cn/ https://data.shaanxi.gov.cn/ https://data.hainan.gov.cn/ https://data.gxzf.gov.cn/ https://data.jiangxi.gov.cn/ https://data.harbin.gov.cn/ https://data.hlj.gov.cn/ https://data.ln.gov.cn/ https://data.shenyang.gov.cn/ https://data.dl.gov.cn/
https://data.qingdao.gov.cn/ https://data.jinan.gov.cn/ https://data.yantai.gov.cn/ https://data.weihai.gov.cn/ https://data.nx.gov.cn/ https://data.gansu.gov.cn/ https://data.ningbo.gov.cn/ https://data.wenzhou.gov.cn/ https://data.dg.gov.cn/ https://data.foshan.gov.cn/ https://data.zhuhai.gov.cn/ https://data.ah.gov.cn/ https://data.hefei.gov.cn/ https://data.gov.cn/
http://www.innocom.gov.cn/ https://www.szse.cn/market/product/stock/list/index.html https://www.sse.com.cn/assortment/stock/list/share/ https://www.bse.cn/nq/listedcompany.html https://www.neeq.com.cn/nq/listedcompany.html https://www.samr.gov.cn/ https://www.miit.gov.cn/ http://www.customs.gov.cn/ https://www.nmpa.gov.cn/ https://www.csrc.gov.cn/ http://www.chinatax.gov.cn/ https://amr.sz.gov.cn/""".split()


def texte(b):
    return b.decode("gb18030" if re.search(rb"(?i)charset=[\"']?gb", b[:3000]) else "utf-8", "replace")


def poster(P, u, d):
    c, e, b = P.lire(u, data=json.dumps(d).encode(), entetes={"Content-Type": "application/json;"}, timeout=90)
    try:
        return c, json.loads(b)
    except Exception:
        return c, {"_taille": len(b)}


def forme(v, p="", n=0):   # clés et types, jamais les valeurs
    if isinstance(v, dict):
        return "{" + ", ".join(f"{k}:{forme(x, p, n + 1)}" for k, x in list(v.items())[:60]) + "}" if n < 4 else "{…}"
    if isinstance(v, list):
        return f"[{len(v)} × {forme(v[0], p, n + 1) if v else ''}]"
    return type(v).__name__


GD = "https://gddata.gd.gov.cn/backOpen/open/data"


OUI = r"市场主体|商事主体|工商|企业.{0,6}(?:登记|注册|名录|名单|基本信息|信息|目录|设立)|(?:登记|注册|设立|注销|吊销|变更).{0,8}(?:企业|主体|公司)|营业执照|个体|法人|统一社会信用代码|许可证|行政许可|公司"
FORT = r"市场主体|商事主体|工商登记|企业登记|企业注册|企业设立|设立登记|注销|吊销|营业执照|企业名录|企业基本|法人.{0,6}(?:基本|登记|信息)|个体工商户|一照一码|开业"


def catalogue(R, P):
    c = R.r2_json("cn-avance/catalogue.json")
    if c:
        print("[cn] catalogue gardé :", len(c), flush=True); return c
    c = {}; pg = 1; vide = 0
    while vide < 2 and pg < 800:
        k, d = poster(P, GD + "/data/openCatalog/page", {"pageSize": 200, "pageNo": pg, "sortType": "visitsDesc", "catalogResType": "1", "openType": "无条件开放"})
        x = (d.get("data") or {}).get("page") or {}; L = x.get("list") or []; av = len(c)
        for r in L:
            c[str(r["resId"])] = [r.get("resTitle"), r.get("officeName"), r.get("dataUpdateTime"), r.get("openMode")]
        if pg in (1, 2) or pg % 50 == 0:
            print("[cn] page", pg, k, "total", x.get("total"), "reçus", len(L), "cumul", len(c), flush=True)
        vide = vide + 1 if len(c) == av else 0; pg += 1
        if x.get("total") and (pg - 1) * max(len(L), 1) > x["total"] + 400:
            break
    if len(c) > 1000:
        R.r2().put_object(Bucket="openfirm-site", Key="_state/europe/cn-avance/catalogue.json", Body=json.dumps(c, ensure_ascii=False).encode())
    print("[cn] catalogue", len(c), flush=True)
    return c


def sonde(R):
    Q = urllib.parse.quote; P = R.Poli()
    def js(u, **k):
        try:
            c, e, b = P.lire(u, **k); return c, json.loads(b)
        except Exception as x:
            print("[cn]", urllib.parse.urlsplit(u).netloc, type(x).__name__, str(x)[:120], flush=True); return 0, None
    for q in ("企业", "工商", "公司名", "企业名录", "china enterprise", "chinese company", "uscc", "unified social credit"):
        c, d = js("https://huggingface.co/api/datasets?limit=40&sort=downloads&search=" + Q(q))
        for x in d or []:
            print("[cn] hf", q, x.get("id"), [t for t in x.get("tags", []) if re.search("license|size_cat", t)], flush=True)
    for q in ('"unified social credit"', 'china "firm registration"', "chinese enterprise registration", "企业 名录", "工商 注册 企业"):
        c, d = js("https://zenodo.org/api/records?size=12&q=" + Q(q + " AND resource_type.type:dataset"))
        for x in ((d or {}).get("hits") or {}).get("hits", []):
            m = x.get("metadata", {}); print("[cn] zenodo", q, x.get("id"), (m.get("title") or "")[:110], (m.get("license") or {}).get("id"), sum(f.get("size", 0) for f in x.get("files", [])) // 1000, "ko", flush=True)
        c, d = js("https://dataverse.harvard.edu/api/search?type=dataset&per_page=12&q=" + Q(q))
        for x in ((d or {}).get("data") or {}).get("items", []):
            print("[cn] dataverse", q, x.get("global_id"), (x.get("name") or "")[:110], flush=True)
    c, d = js("https://query.wikidata.org/sparql?format=json&query=" + Q("SELECT (COUNT(DISTINCT ?i) AS ?n) WHERE { ?i wdt:P6795 ?c }"), timeout=90)
    print("[cn] wikidata P6795", c, d and d["results"]["bindings"][0]["n"]["value"], flush=True)
    c, d = js("https://query.sse.com.cn/sseQuery/commonQuery.do?isPagination=true&pageHelp.pageSize=25&pageHelp.pageNo=1&sqlId=COMMON_SSE_CP_GPJCTPZ_GPLB_GP_L&STOCK_TYPE=1&COMPANY_STATUS=2,4,5,7,8", entetes={"Referer": "https://www.sse.com.cn/"})
    print("[cn] sse", c, ((d or {}).get("pageHelp") or {}).get("total"), list(((d or {}).get("result") or [{}])[0])[:40], flush=True)
    for u in ("http://www.customs.gov.cn/", "https://www.miit.gov.cn/", "https://www.csrc.gov.cn/", "https://amr.sz.gov.cn/", "https://www.samr.gov.cn/", "https://data.hunan.gov.cn/", "https://data.hangzhou.gov.cn/"):
        try:
            c, e, b = P.lire(u, timeout=60); t = texte(b)
            L = {re.sub(r"<[^>]+>|\s+", "", x)[:30]: urllib.parse.urljoin(u, h)[:130] for h, x in re.findall(r'(?s)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', t)}
            print("[cn] liens", u, len(L), {k: v for k, v in L.items() if re.search("名单|名录|企业|数据|公司|备案|许可|查询|目录|注册|登记", k)}, flush=True)
        except Exception as x:
            print("[cn]", u, type(x).__name__, str(x)[:120], flush=True)
    for u in ("https://data.hunan.gov.cn/api/v1/portal/menus", "https://data.hunan.gov.cn/api/v1/portal/access-check/catalog-all"):
        c, d = js(u); print("[cn] hunan", c, forme(d)[:400], str(d)[:500] if d else "", flush=True)
    try:
        r = R.r2().get_object(Bucket="openfirm-site", Key="_state/europe/cn/stats.json"); print("[cn] base actuelle", r["Body"].read().decode()[:600], flush=True)
        R.r2().download_file("openfirm-site", "_state/europe/cn/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet")
        print("[cn] sources", a["source"].value_counts().head(8).to_dict(), "formes", a["numero"].map(R.masque).value_counts().head(6).to_dict(), a["numero_registre"].map(R.masque).value_counts().head(8).to_dict(), flush=True)
    except Exception as x:
        print("[cn] base", type(x).__name__, str(x)[:150], flush=True)


def recolte(R):
    raise RuntimeError("cn : aucune source retenue")
