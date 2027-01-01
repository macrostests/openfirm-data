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
    y = lis("https://data.gov.mo/index.js?v=3.31", 0).decode("utf-8", "replace"); vu = set()
    for m in re.finditer(r'.{90}/(?:datadir|api|file|document|platform|dataDir|category)/?.{130}', y):
        if m.group(0)[90:130] not in vu:
            vu.add(m.group(0)[90:130]); print("   >", m.group(0))
    print([y[max(0, m.start() - 200):m.start() + 200] for m in re.finditer("openType", y)][:6])
    T = []
    for k in (1, 2):
        q = {"page": k, "rows": 1000, "sortBy": "name", "orderBy": "asc", "file": False, "api": False, "url": False, "categoryId": "", "deptId": "", "fileType": "", "key": ""}
        T += json.loads(P.lire("https://api.data.gov.mo/datadir/search", data=json.dumps(q).encode(), entetes={"Content-Type": "application/json", "Accept": "application/json"}, timeout=90)[2])["data"]["items"]
    print(len(T), R.pd.Series([v["openType"] for v in T]).value_counts().to_dict())
    for v in T:
        n = v["name"].split("☯")[0]
        if re.search("准照|牌照|執照|名單|名錄|商號|企業|公司|場所|店|酒店|旅行社|餐|藥房|診所|銀行|保險|中介|供應商|承建|判給|採購|標", n) and not re.search("數目|統計|個案|總數|人數|指數|概況|年度|按.*劃分|20[0-9][0-9]年|http", n):
            print("|".join([v["id"][:8], n[:60], v["deptName"].split(",")[0], str(v["openType"]), f"{v['isFile']}{v['isApi']}{v['isUrl']}", v["updateTime"][:10], str(v["mainField"]).split("☯")[0][:150]]))
