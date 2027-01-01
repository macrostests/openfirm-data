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
    for m in re.finditer(r'abrupt\("return",(.{0,230})', y):
        t = re.split(r";case|\)\);", m.group(1))[0]
        if "default)(" in t and re.search(r'"[^"]*/', t) and t not in vu:
            vu.add(t); print("   >", t[:210])
    c, e, b = P.lire("https://api.data.gov.mo/platform/clause/user"); t = re.sub(r"<[^>]+>|\\s+|&nbsp;", " ", json.loads(b)["data"]["content"])
    for w in ("下載", "授權", "登入", "商業", "引用", "複製"):
        print(w, [t[max(0, m.start() - 120):m.start() + 180] for m in list(re.finditer(w, t))[:2]])
    for x in ("a031f588-692e-4067-9db2-c218e98f2eb7",):
        try:
            c, e, b = P.lire(f"https://api.data.gov.mo/document/download/{x}?token=&isNeedFile=0&lang=TC"); print(c, e.get("Content-Type"), len(b), b[:3000].decode("utf-8", "replace"))
        except Exception as z:
            print(type(z).__name__, z)
