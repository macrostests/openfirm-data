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
    q = {"page": 1, "rows": 1000, "sortBy": "name", "orderBy": "asc", "file": False, "api": False, "url": False, "categoryId": "", "deptId": "", "fileType": "", "key": ""}
    for h, d in (({"Content-Type": "application/json", "Accept": "application/json"}, json.dumps(q).encode()), ({"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"}, urllib.parse.urlencode(q).encode())):
        try:
            c, e, b = P.lire("https://api.data.gov.mo/datadir/search", data=d, entetes=h, timeout=90); print(c, e.get("Content-Type"), len(b), b[:900].decode("utf-8", "replace"))
            j = json.loads(b); L = []
            def va(o):
                if isinstance(o, list):
                    [va(v) for v in o] if not (o and isinstance(o[0], dict) and len(o) > 5) else L.append(o)
                elif isinstance(o, dict):
                    [va(v) for v in o.values()]
            va(j); G = max(L, key=len) if L else []; print(len(G), list(G[0]) if G else "")
            for v in G:
                t = json.dumps(v, ensure_ascii=False)
                if re.search("准照|牌照|執照|名單|名錄|商號|企業|公司|場所|登記", t):
                    print("  ", t[:420])
            if G:
                break
        except Exception as x:
            print(type(x).__name__, str(x)[:200])
