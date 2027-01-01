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
    for w in ("searchDataList", "/datadir/downloadSingleFile", "/datadir/search", "fetchCategoryData", "\\\\u767b\\\\u5165|登入", "\\\\u6388\\\\u6b0a|授權|使用條款", "https?://[a-z.]*data[.]gov[.]mo", "isLogin|needLogin|noLogin"):
        k = list(re.finditer(w, y)); print("==", w, len(k)); [print("   ", y[max(0, m.start() - 350):m.start() + 450]) for m in k[:3]]
    print(sorted(set(re.findall(r'concat\([^()]{0,60}["\']([^"\']*/[^"\']+)["\']', y)))[:80])
    print(sorted(set(re.findall(r'["\'](/?(?:datadir|document|data|api|search|menu|user|category|resource|dictionary)/[a-zA-Z0-9_/?=&.-]+)["\']', y)))[:120])
    for u in ("https://www.ihm.gov.mo/zh/terms-of-use", "https://www.iam.gov.mo/c/copyright", "https://www.dsscu.gov.mo/zh-hant/disclaimer"):
        t = tx(lis(u, 0)); i = t.find("再發佈、複製"); print(t[i:i + 900])
