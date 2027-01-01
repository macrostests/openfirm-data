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
    for base in ("https://data.gov.mo/", "https://www.dsscu.gov.mo/", "https://www.dsal.gov.mo/", "https://www.iam.gov.mo/", "https://www.ipim.gov.mo/"):
        x = lis(base, 0).decode("utf-8", "replace"); print(x[:700] if len(x) < 6000 else x[:200])
        for j in [urllib.parse.urljoin(base, h) for h in re.findall(r'<script[^>]+src=["\']?([^"\' >]+)', x)][:8]:
            if urllib.parse.urlsplit(j).netloc != urllib.parse.urlsplit(base).netloc:
                print("autre site", j); continue
            y = lis(j, 0).decode("utf-8", "replace"); print(len(y), sorted(set(re.findall(r'["\'`]((?:https?://[a-z.]*gov\.mo)?/?[a-zA-Z0-9_./-]*(?:api|dataset|search|licen|list)[a-zA-Z0-9_./?=-]*)["\'`]', y)))[:60])
    for u in ("https://www.dst.gov.mo/", "https://www.dsedt.gov.mo/", "https://www.ihm.gov.mo/", "https://www.macaotourism.gov.mo/zh-hant/dining"):
        b = lis(u, 0).decode("utf-8", "replace"); L = [(urllib.parse.urljoin(u, h)[:140], re.sub(r"<[^>]+>|\s+", " ", x).strip()[:40]) for h, x in re.findall(r'(?is)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', b)]
        print(len(L), [q for q in dict.fromkeys(L) if re.search(r"(?i)名單|名录|名錄|清單|查詢|場所|旅行社|中介業務|使用條款|版權|restaur|hotel", q[1] + q[0]) and not re.search("ps-[0-9]+", q[0])][:60])
