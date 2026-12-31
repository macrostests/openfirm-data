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
        u, G = t; P = R.Poli(); out = []; nb = {k: 0 for k in G}; vus = set()
        try:
            c, e, b = P.lire(u, timeout=60); t = texte(b)
            js = [urllib.parse.urljoin(u, x) for x in re.findall(r'(?:src|href)=["\']?([^"\' >]+[.]js[^"\' >]*)', t) if not re.search("(?i)jquery|bootstrap|swiper|echarts|vendors|layer|elementUI|libs", x)]
            h = {c: a for a, c in ()}
            app = "".join([texte(P.lire(x, timeout=90)[2]) if re.search("(?i)app|main|index", x) else "" for x in js])
            for bloc in re.findall(r"\{(?:[\"']?[\w-]+[\"']?:[\"'][0-9a-f]{8}[\"'],?){8,}\}", t + app)[:2]:   # morceaux chargés à la demande
                js += [urllib.parse.urljoin(js[-1], f"{k}.{v}.js") if 0 else urllib.parse.urljoin([z for z in js if re.search("(?i)app|main|index", z)][0], f"{k}.{v}.js") for k, v in re.findall(r"[\"']?([\w-]+)[\"']?:[\"']([0-9a-f]{8})[\"']", bloc)]
            js = list(dict.fromkeys(js)); out.append(f"{len(js)} scripts")
            for x in js[:170]:
                if urllib.parse.urlsplit(x).netloc != urllib.parse.urlsplit(u).netloc:
                    continue
                try:
                    c, e, b = P.lire(x, timeout=90)
                except R.Refus:
                    raise
                except Exception as z:
                    continue
                corps = texte(b)
                if "config" in x:
                    out.append("CONFIG " + re.sub(r"\s+", " ", corps)[:800])
                for k, (mot, large) in G.items():
                    for m in re.finditer(mot, corps):
                        z = re.sub(r"\s+", " ", corps[max(0, m.start() - large):m.end() + large])
                        if nb[k] < 5 and z not in vus:
                            nb[k] += 1; vus.add(z); out.append(f"<{k}> {z}")
        except Exception as x:
            out.append(f"{type(x).__name__} {str(x)[:140]}")
        return u, out
    G = {"base": (r"baseURL\s*[:=]|[.]create\(\{", 150), "fichier": (r"getFileListByResId|resFile/|download-file|/file/download|downloadFile", 200), "connexion": (r"请先登录|请登录|实名认证|未登录", 200), "recherche": (r"openCatalog/page|cms/open/getResourcePage|resource/page|pageNo\s*:\s*1|pageNum\s*:\s*1", 220)}
    with ThreadPoolExecutor(5) as ex:
        for u, o in ex.map(une, [(u, G) for u in ("https://gddata.gd.gov.cn/", "https://data.suzhou.gov.cn/", "https://data.hubei.gov.cn/")]):
            for l in o:
                print("[cn]", u[8:28], l[:820], flush=True)
    P = R.Poli()
    for u in ("https://data.hangzhou.gov.cn/", "http://data.hangzhou.gov.cn/", "http://data.jiangsu.gov.cn/"):
        try:
            c, e, b = P.lire(u, timeout=60); print("[cn]", u, c, len(b), flush=True)
        except Exception as x:
            print("[cn]", u, type(x).__name__, str(x)[:120], flush=True)


def recolte(R):
    raise RuntimeError("cn : aucune source retenue")
