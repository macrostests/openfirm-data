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


DZ = "https://www.dazhoudata.cn/oportal"


def noter():   # la cause exacte d'un échec de lecture (code HTTP ou panne réseau), sans rien changer à la demande
    import urllib.request
    o = urllib.request.urlopen
    def f(r, *a, **k):
        try:
            return o(r, *a, **k)
        except Exception as x:
            print("[cn] cause", getattr(r, "full_url", r)[:80], type(x).__name__, str(x)[:90], flush=True); raise
    urllib.request.urlopen = f


def port(h, essais=12):
    import socket, time
    for n in range(essais):
        try:
            socket.create_connection((h, 443), 10).close(); return True
        except Exception:
            time.sleep(30)
    print("[cn]", h, "injoignable", flush=True); return False


def sonde(R):
    if not port("www.dazhoudata.cn"):
        return
    noter(); P = R.Poli(); u = DZ + "/catalog/9b4fe94ca2e94995bbee91e432089eec"; vu = set()
    try:
        t = texte(P.lire(u)[2]); S = [urllib.parse.urljoin(u, x) for x in re.findall(r'src=["\']([^"\']+[.]js[^"\']*)', t)]
        I = re.findall(r"System[.]import\([^)]{0,200}\)", t); print("[cn] import", I[:6], flush=True)
        cf = texte(P.lire([x for x in S if "config-" in x][0])[2]); noms = list(dict.fromkeys(re.findall(r"[\"']([^\"']*(?:catalog|download|login|common|index)[^\"']*)[\"']", cf, flags=re.I)))
        print("[cn] config", len(cf), noms[:60], re.sub(r"\s+", " ", cf)[:900], flush=True)
        base = urllib.parse.urljoin(u, "/oportal/"); mots = {z for x in I for z in re.findall(r"[\"']([^\"']+)[\"']", x)}
        C = [n for n in noms if any(m.split("/")[-1].split(".")[0] in n for m in mots)] or [n for n in noms if re.search("(?i)catalog.*(detail|view|info)|download", n)]
        for n in C[:8]:
            x = urllib.parse.urljoin([z for z in S if "config-" in z][0], n if n.endswith(".js") or ".js" in n else n + ".js")
            try:
                k, e, b = P.lire(x); c = texte(b)
            except R.Refus:
                raise
            except Exception:
                continue
            print("[cn] module", n[-70:], k, len(b), flush=True)
            for m in re.finditer(r"downloadFileLink|download_check|file/download|登录|page=|keywords?", c) if k == 200 else []:
                z = re.sub(r"\s+", " ", c[max(0, m.start() - 150):m.end() + 650])
                if z[100:200] not in vu and len(vu) < 14:
                    vu.add(z[100:200]); print("[cn] code", z, flush=True)
    except Exception as x:
        print("[cn] dz", type(x).__name__, str(x)[:200], flush=True)


def recolte(R):
    raise RuntimeError("cn : aucune source retenue")
