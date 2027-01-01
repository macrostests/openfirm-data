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
    print(sorted(set(re.findall(r'[.]api,["\']([^"\']+)["\']|[.]api[)]?[.]?(?:concat)?[(]["\']([^"\']+)["\']', y)))[:120])
    for m in list(re.finditer(r'platform/clause|/datadir/search|/datadir/list|/datadir/detail', y))[:6]:
        print("   ", y[max(0, m.start() - 300):m.start() + 300])
    print("permis api", R.permis("https://api.data.gov.mo/datadir/search"))
    for u in ("https://api.data.gov.mo/datadir/search/download?api=false&categoryId=&deptId=&file=false&fileType=&key=&orderBy=asc&page=0&rows=10&sortBy=name&url=false&lang=TC", "https://api.data.gov.mo/datadir/search?page=1&rows=10&sortBy=hot&orderBy=&file=false&api=false&url=false&categoryId=&deptId=&fileType=&key=&lang=TC"):
        try:
            c, e, b = P.lire(u); print(u[:70], c, e.get("Content-Type"), e.get("Content-Disposition"), len(b), b[:600] if b[:2] != b"PK" else "xlsx")
            if c == 200 and b[:2] == b"PK":
                open("/tmp/c.xlsx", "wb").write(b)
                for n, d in R.pd.read_excel("/tmp/c.xlsx", sheet_name=None, header=None, dtype=str).items():
                    print(n, d.shape); m = d.apply(lambda r: bool(re.search("准照|牌照|執照|名單|名錄|商號|企業|公司|場所|restaur", " ".join(map(str, r)))), axis=1); print(d.head(3).to_string(max_colwidth=60)[:1500]); print(d[m].to_string(max_colwidth=38, header=False)[:14000])
        except Exception as x:
            print(u[:70], type(x).__name__, str(x)[:200])
