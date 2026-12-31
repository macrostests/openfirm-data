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


def sonde(R):
    def une(t):
        u, mots, large = t; P = R.Poli(); out = []
        try:
            c, e, b = P.lire(u, timeout=60); t = texte(b); vus = 0
            js = [urllib.parse.urljoin(u, x) for x in re.findall(r'(?:src|href)=["\']?([^"\' >]+[.]js[^"\' >]*)', t) if not re.search("(?i)jquery|bootstrap|swiper|echarts|vendors|layer", x)]
            for x, corps in [(u, t)] + [(x, None) for x in list(dict.fromkeys(js))[:12]]:
                if urllib.parse.urlsplit(x).netloc != urllib.parse.urlsplit(u).netloc:
                    continue
                if corps is None:
                    corps = texte(P.lire(x, timeout=90)[2])
                for m in re.finditer(mots, corps):
                    vus += 1
                    if vus <= 16:
                        out.append(x.split("/")[-1][:30] + " … " + re.sub(r"\s+", " ", corps[max(0, m.start() - large):m.end() + large]))
        except Exception as x:
            out.append(f"{type(x).__name__} {str(x)[:140]}")
        return u, out
    S = [("https://gddata.gd.gov.cn/", r"openCatalog/findPageBySearch|openCatalog/page|resFile/getFileListByResId|resFile/\w*[dD]own\w*|opdata/base/api|baseURL", 260),
         ("https://opendata.sz.gov.cn/data/dataSet/toDataSet", r"\$[.](?:ajax|post|getJSON)|url\s*:", 330),
         ("https://opendata.sz.gov.cn/data/dataSet/toDataDetails/29200_00903509", r"\$[.](?:ajax|post|getJSON)|(?i:download)\w*\(", 330),
         ("https://data.suzhou.gov.cn/", r"cms/open/getResourcePage|/file/download|baseURL|cms/catalog/list", 260),
         ("https://data.hangzhou.gov.cn/tpl/dataOpen/dataList.html", r"[.]action", 260)]
    with ThreadPoolExecutor(5) as ex:
        for u, o in ex.map(une, S):
            for l in o:
                print("[cn]", u[8:28], l[:850], flush=True)


def recolte(R):
    raise RuntimeError("cn : aucune source retenue")
