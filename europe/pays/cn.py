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


def ouvrir(P, k, a=None):   # un jeu : détail, fichiers, lien. Seulement les jeux déclarés « ouverts sans condition »
    r, d = poster(P, GD + "/data/openCatalog/selectDataCatalogByResId", {"resId": k}); d = d.get("data") or {}
    if (d.get("openMode") or "") != "无条件开放":
        return d, []
    r, f = poster(P, GD + "/resFile/getFileListByResId", {"resId": k}); f = f.get("data") or []
    return d, f


def sonde(R):
    P = R.Poli()
    try:
        c = R.r2_json("cn-avance/catalogue.json"); T = {}
        for k, v in c.items():
            T.setdefault((v[0] or "").strip(), k)
        import collections
        V = collections.Counter(v[1] for v in c.values()); print("[cn] organismes", len(V), V.most_common(30), flush=True)
        for n in ("市场主体基本信息", "广东省企业营业执照信息", "广东省个体工商户信息", "珠海市市场监督管理局市场主体信息", "佛山市南海区市场主体基本信息", "江门市企业基本信息", "肇庆市市场主体登记信息", "商事主体年度报告信息（封存）"):
            k = T.get(n)
            if not k:
                print("[cn] absent", n, flush=True); continue
            d, F = ouvrir(P, k)
            print("[cn] ==", n, {x: str(y)[:120] for x, y in d.items() if y not in (None, "", []) and re.search("(?i)openMode|openLevel|openCondition|record|update|cycle|licen|isGov|sourceType|fieldCount", x)}, "champs", [str(z.get("fieldName") or z.get("name") or z.get("columnName"))[:16] for z in (d.get("fieldList") or d.get("fields") or [])][:40], len(F), "fichiers", [(str(x["fileName"]).rsplit(".", 1)[-1], x["fileSize"]) for x in F], flush=True)
            F = sorted(F, key=lambda x: ({"csv": 0, "xlsx": 1, "xls": 2}.get(str(x["fileName"]).rsplit(".", 1)[-1], 9), -x["fileSize"]))
            if not F:
                continue
            r, g = poster(P, GD + "/resFile/download/check", {"id": str(F[0]["id"])})
            print("[cn] lien", r, g.get("status"), str(g.get("msg"))[:80], R.masque(g.get("data"))[:60], flush=True)
            if not isinstance(g.get("data"), str) or not g["data"].startswith("/"):
                continue
            r, e, b = P.lire(GD + g["data"], maxi=400000, timeout=180)
            print("[cn] fichier", r, len(b), e.get("Content-Type"), e.get("Content-Length"), "zip" if b[:2] == b"PK" else "", flush=True)
            if b[:2] != b"PK" and b[:4] != b"\xd0\xcf\x11\xe0":
                t = b.decode("utf-8-sig", "replace") if b"\xef\xbf\xbd" not in b and b[:300].decode("utf-8", "ignore").encode() [:200] == b[:200] else b.decode("gb18030", "replace"); L = t.splitlines()
                print("[cn] en-tête", L[0][:700], "| lignes lues", len(L), "| forme", [R.masque(x)[:24] for x in L[1].split(",")][:30] if len(L) > 1 else "", flush=True)
    except Exception as x:
        print("[cn] gd", type(x).__name__, str(x)[:200], flush=True)


def recolte(R):
    raise RuntimeError("cn : aucune source retenue")
