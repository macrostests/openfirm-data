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


def sonde(R):
    import socket
    for h in ("gddata.gd.gov.cn", "www.sse.com.cn"):
        try:
            socket.create_connection((h, 443), 20).close(); print("[cn] tcp", h, "ouvert", flush=True)
        except Exception as x:
            print("[cn] tcp", h, type(x).__name__, str(x)[:80], flush=True)
    P = R.Poli(); vus = {}
    try:
        for q in ("市场主体", "工商", "企业登记", "企业基本信息", "营业执照", "企业名录", "注册登记", "法人", "商事主体", "统一社会信用代码", "个体工商户", "企业信息"):
            for k in ("keyword", "resTitle", "searchValue"):
                c, d = poster(P, GD + "/data/openCatalog/page", {"pageSize": 50, "pageNo": 1, "sortType": "visitsDesc", "catalogResType": "1", k: q})
                x = (d.get("data") or {}).get("page") or {}; L = x.get("list") or []
                if k == "keyword" and q == "市场主体" and L:
                    print("[cn] champs", forme(L[0])[:1800], flush=True)
                print("[cn] mot", q, k, c, x.get("total"), len(L), sum(q in json.dumps(r, ensure_ascii=False) for r in L), flush=True)
                if (x.get("total") or 0) < 90000:
                    for r in L:
                        vus[str(r.get("resId") or r.get("id"))] = r
                    break
        N = sorted({k for r in vus.values() for k in r if re.search("(?i)total|count|num|record", k)})
        nb = lambda r: max([int(r[k]) for k in N if str(r.get(k) or "").isdigit()] + [0])
        for k, r in sorted(vus.items(), key=lambda z: -nb(z[1]))[:45]:
            print("[cn] jeu", {a: str(v)[:44] for a, v in r.items() if re.search("(?i)^resId$|title|resName|office|openMode|openLevel|record|dataUpdate|total", a) and v not in (None, "")}, flush=True)
        for k, r in list(vus.items())[:3]:
            for u, a in (("/resFile/getFileListByResId", {"resId": k}), ("/data/openCatalog/selectDataCatalogByResId", {"resId": k})):
                c, d = poster(P, GD + u, a); print("[cn]", u, c, "msg", str(d.get("msg"))[:60], forme(d)[:1500], flush=True)
    except Exception as x:
        print("[cn] gd", type(x).__name__, str(x)[:200], flush=True)
    try:
        t = texte(P.lire("https://gddata.gd.gov.cn/")[2]); n = 0
        for f in dict.fromkeys(re.findall(r'(?:src|href)=["\']?([^"\' >]+[.]js)', t)):
            if "vendors" in f:
                continue
            a = texte(P.lire(urllib.parse.urljoin("https://gddata.gd.gov.cn/", f))[2])
            for mot in (r"fileSize|fileName\)|fileType\)", r"openMode[\"']?\s*:", r"openModeChange\(\)?\{?"):
                m = [z for z in re.finditer(mot, a) if "06a79e4a" in f or re.search("dataset|openMode", a)]
                for z in m[:2]:
                    n += 1
                    if n <= 26:
                        print("[cn] code", f[-28:], re.sub(r"\s+", " ", a[max(0, z.start() - 350):z.end() + 450]), flush=True)
    except Exception as x:
        print("[cn] gd code", type(x).__name__, str(x)[:200], flush=True)


def recolte(R):
    raise RuntimeError("cn : aucune source retenue")
