"""Macao : listes officielles de titulaires de licences."""
import re, json, subprocess, urllib.parse, html as H


def sonde(R):
    P = R.Poli()
    def lis(u, n=1200, **k):
        try:
            c, e, b = P.lire(u, **k); t = b.decode("utf-8", "replace"); print(f"\n## {u[:150]} : {c} {e.get('Content-Type')} {len(b)}", flush=True)
        except Exception as x:
            print(f"\n## {u[:150]} : {type(x).__name__} {str(x)[:120]}", flush=True); return b""
        if b[:4] != b"%PDF" and n:
            print("titre", re.findall(r"(?is)<title>(.*?)</title>", t)[:1], re.sub(r"\s+", " ", re.sub(r"(?s)<(script|style).*?</\1>|<[^>]+>", " ", t))[:n])
            L = [(urllib.parse.urljoin(u, h)[:130], re.sub(r"<[^>]+>|\s+", " ", x).strip()[:50]) for h, x in re.findall(r'(?is)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', t)]
            print("liens", len(L), [q for q in dict.fromkeys(L) if re.search(r"(?i)list|dataset|licen|名單|牌照|准照|商號|企業|公司|empres|xlsx|csv|cat/", q[0] + q[1])][:45])
        return b
    tx = lambda b: re.sub(r"\s+", " ", H.unescape(re.sub(r"(?s)<(script|style).*?</\1>|<[^>]+>", " ", b.decode("utf-8", "replace"))))
    L = lambda b, u: list(dict.fromkeys((urllib.parse.urljoin(u, h)[:170], re.sub(r"<[^>]+>|\s+", " ", x).strip()[:40]) for h, x in re.findall(r'(?is)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', b.decode("utf-8", "replace"))))
    x = lis("https://data.gov.mo/", 0).decode("utf-8", "replace"); print(x[1800:])
    for j in re.findall(r'src=["\']?([^"\' >]+[.]js[^"\' >]*)', x):
        j = urllib.parse.urljoin("https://data.gov.mo/", j)
        if "webmap" not in j:
            y = lis(j, 0).decode("utf-8", "replace"); print(sorted(set(re.findall(r'["\'`]((?:https?://[a-zA-Z.]*gov\.mo[^"\'`]{0,80})|/?[a-zA-Z0-9_./-]*(?:api|dataset|Dataset|search|download)[a-zA-Z0-9_./?=-]*)["\'`]', y)))[:150])
            print([y[max(0, m.start() - 150):m.start() + 200] for m in re.finditer("登入|授權|使用條款", y)][:6])
    for u in ("https://www.macaotourism.gov.mo/zh-hant/terms-and-conditions", "https://www.ihm.gov.mo/zh/terms-of-use", "https://www.ihm.gov.mo/zh/copyright"):
        print(tx(lis(u, 0))[-2500:])
    for u in ("https://www.macaotourism.gov.mo/zh-hant/dining/restaurant", "https://www.ihm.gov.mo/zh/node-207", "https://www.dsal.gov.mo/zh_tw/standard/index.html", "https://www.ipim.gov.mo/en", "https://www.dsedt.gov.mo/zh_MO/web/public/pg_lct_qe?_refresh=true", "https://www.dsedt.gov.mo/zh_MO/web/public/pg_ead_e?_refresh=true"):
        b = lis(u, 0); print(tx(b)[-700:]); print([q for q in L(b, u) if re.search(r"(?i)名單|名錄|清單|查詢|准照|牌照|職業介紹|中介|page=|director|member|list|xls|pdf|/restaurant/", q[1] + q[0])][:45])
