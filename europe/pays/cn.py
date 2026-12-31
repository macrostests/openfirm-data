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
    import socket, collections
    def tcp(u):
        h = urllib.parse.urlsplit(u).netloc; r = []
        for p in (443, 80):
            try:
                socket.create_connection((h, p), 10).close(); r.append(f"{p} ouvert")
            except Exception as x:
                r.append(f"{p} {type(x).__name__}")
        return h + " : " + ", ".join(r)
    with ThreadPoolExecutor(20) as ex:
        print("[cn] tcp", " | ".join(ex.map(tcp, PORTAILS)), flush=True)
    def une(u):
        P = R.Poli(); out = []
        try:
            c, e, b = P.lire(u, timeout=60); t = texte(b)
            js = [urllib.parse.urljoin(u, x) for x in re.findall(r'(?:src|href)=["\']?([^"\' >]+[.]js[^"\' >]*)', t) if "jquery" not in x.lower() and "bootstrap" not in x.lower()]
            out.append(f"liens {sorted(set(re.findall(r'(?:href|action)=.([^ >]{3,90}?)[\x22\x27]', t)))[:45]}")
            ap = collections.Counter(re.findall(r'[\x22\x27`](/?[a-zA-Z][\w./-]*/[\w./-]*)[\x22\x27`?]', t))
            for x in list(dict.fromkeys(js))[:14]:
                if urllib.parse.urlsplit(x).netloc != urllib.parse.urlsplit(u).netloc:
                    continue
                try:
                    c, e, b = P.lire(x, timeout=90); ap.update(re.findall(r'[\x22\x27`](/?[a-zA-Z][\w./-]*/[\w./-]*)[\x22\x27`?]', texte(b)))
                    if "config" in x:
                        out.append("config " + re.sub(r"\s+", " ", texte(b))[:700])
                except R.Refus:
                    raise
                except Exception as z:
                    out.append(f"{x} {type(z).__name__}")
            K = [k for k in ap if re.search(r"(?i)catalog|dataset|resource|download|search|list|login|open|file|api", k) and not re.search(r"(?i)[.](vue|png|svg|js|css|jpg|gif)$|^[.]|node_modules|^text/|^image/|^application/", k)]
            out.append(f"chemins {len(K)} : {K[:110]}")
        except Exception as x:
            out.append(f"{type(x).__name__} {str(x)[:140]}")
        return u, out
    with ThreadPoolExecutor(8) as ex:
        for u, o in ex.map(une, ["https://opendata.sz.gov.cn/", "https://gddata.gd.gov.cn/", "https://data.zjzwfw.gov.cn/", "https://data.hangzhou.gov.cn/", "https://data.suzhou.gov.cn/", "https://data.hubei.gov.cn/", "https://data.hunan.gov.cn/"]):
            for l in o:
                for k in range(0, min(len(l), 5600), 800):
                    print("[cn]", u[8:30], l[k:k + 800], flush=True)


def recolte(R):
    raise RuntimeError("cn : aucune source retenue")
