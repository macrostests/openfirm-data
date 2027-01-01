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
    for m in re.finditer(r'(?<![a-zA-Z])api[,+)][^;]{0,110}', y):
        if m.group(0)[:45] not in vu and "/" in m.group(0):
            vu.add(m.group(0)[:45]); print("   >", m.group(0)[:125])
    for u in ("https://api.data.gov.mo/platform/clause/user",):
        try:
            c, e, b = P.lire(u); print(c, len(b), re.sub(r"<[^>]+>|\\s+", " ", b.decode("utf-8", "replace"))[:5000])
        except Exception as x:
            print(type(x).__name__, x)
    T = []
    for k in (1, 2):
        q = {"page": k, "rows": 1000, "sortBy": "name", "orderBy": "asc", "file": False, "api": False, "url": False, "categoryId": "", "deptId": "", "fileType": "", "key": ""}
        T += json.loads(P.lire("https://api.data.gov.mo/datadir/search", data=json.dumps(q).encode(), entetes={"Content-Type": "application/json", "Accept": "application/json"}, timeout=90)[2])["data"]["items"]
    for v in T:
        if v["id"][:8] in ("a031f588", "9725f212", "8b759bf6", "090c30c9"):
            print(v["id"], json.dumps({a: str(w)[:700] for a, w in v.items() if a not in ("telePhone", "email")}, ensure_ascii=False))
