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
    y = lis("https://data.gov.mo/index.js?v=3.31", 0).decode("utf-8", "replace")
    if not y:   # règles du portail illisibles ou refus : ni le portail ni son interface
        print("arrêt data.gov.mo"); return
    A = "https://api.data.gov.mo"; T = []; G = {"Content-Type": "application/json", "Accept": "application/json"}
    for k in (1, 2):
        T += json.loads(P.lire(A + "/datadir/search", data=json.dumps({"page": k, "rows": 1000, "sortBy": "name", "orderBy": "asc", "file": False, "api": False, "url": False, "categoryId": "", "deptId": "", "fileType": "", "key": ""}).encode(), entetes=G, timeout=90)[2])["data"]["items"]
    for v in T:
        n = v["name"].split("☯")[0]
        if v["openType"] == 0 and v["isFile"] and re.search("^餐廳資料|分層建築物管理商業業務准照|^旅行社資料|^公共資本企業—企業|外賣食品活動場所的登記|零售鮮活食品場所的登記|科技企業認證計劃|^酒店/經濟型", n):
            c, e, b = P.lire(f"{A}/document/download/{v['id']}?token=&isNeedFile=1&lang=TC", timeout=180); print("##", n, c, e.get("Content-Type"), e.get("Content-Disposition"), len(b), b[:4])
            if b[:2] != b"PK":
                print(b[:500].decode("utf-8", "replace")); continue
            import io, zipfile
            z = zipfile.ZipFile(io.BytesIO(b))
            for f in z.namelist()[:4]:
                try:
                    t = z.read(f); print("  >>", f, len(t), t[:1].hex(), re.sub(r"\\s+", " ", t[:1500].decode("utf-8-sig", "replace")) if not f.endswith(("xlsx", "xls")) else "", flush=True)
                    if f.endswith("xlsx"):
                        open("/tmp/x.xlsx", "wb").write(t); d = R.pd.read_excel("/tmp/x.xlsx", header=None, dtype=str); print(d.shape, d.head(4).to_string(max_colwidth=40))
                except Exception as x:
                    print("  >>", f, type(x).__name__, x)
