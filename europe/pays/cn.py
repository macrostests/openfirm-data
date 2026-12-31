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
    import socket
    U = ["http://data.jinan.gov.cn/jinan/catalog/370148671", "http://data.weihai.gov.cn/weihai/catalog/3877572c86754d758a52a7943ec2341f", "https://data.ln.gov.cn/oportal/catalog/49e4ad462dc149c8b5c75f4906a46fb3", "https://data.luan.gov.cn/oportal/catalog/f456524453874ee19d7bc874e0de5078",
         "http://jndata.sd.gov.cn/jinan/catalog/7319bca55f4f4ecfae9955bda65dff37", "http://rzdata.sd.gov.cn/rizhao/catalog/4bb7b3497a22409c9f13e1a796014f37", "https://www.scdata.net.cn/oportal/catalog/58e7e4c6cc234db28ecf707b40651fcd", "https://www.dazhoudata.cn/oportal/catalog/9b4fe94ca2e94995bbee91e432089eec"]
    U += [f"http://{x}data.sd.gov.cn/" for x in "qd zb zz dy yt wf jining ta wh ly dz lc bz hz".split()] + [f"https://data.{x}.gov.cn/oportal/index" for x in "ah hefei fy bozhou chuzhou huaibei mas xuancheng huangshan wuhu suzhou1 my deyang luzhou leshan suining yibin nanchong mianyang zigong panzhihua guangyuan ganzi baotou huhhot wlcb ordos nmg yinchuan xining urumqi xinjiang shanxi taiyuan jl jilin changchun gansu lanzhou lasa xizang yunnan km".split()]
    def une(u):
        h = urllib.parse.urlsplit(u); p = 443 if h.scheme == "https" else 80
        try:
            socket.create_connection((h.netloc, p), 12).close()
        except Exception as x:
            return f"{h.netloc} : port {p} {type(x).__name__}"
        try:
            c, e, b = R.Poli().lire(u, timeout=60); t = texte(b); v = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", " ", t))))
            q = sorted(set(re.findall(r"[\w/.?=&$-]*(?:[dD]ownload|downLoad)[\w/.?=&$({',-]{0,60}", t)))[:14]
            m = {k: len(re.findall(k, t)) for k in ("登录", "实名", "无条件开放", "验证码", "统一社会信用代码", "企业")}
            return f"{h.netloc}{h.path[:22]} : {c} {len(b)} o, {m}, téléchargement {q}, numérique {re.findall(r'(?:数据量|记录数|数据条数|条数)[^0-9]{0,12}[0-9,]+', v)[:3]}"
        except Exception as x:
            return f"{h.netloc} : port ouvert, {type(x).__name__} {str(x)[:110]}"
    with ThreadPoolExecutor(24) as ex:
        for r in ex.map(une, U):
            print("[cn]", r, flush=True)


def recolte(R):
    raise RuntimeError("cn : aucune source retenue")
