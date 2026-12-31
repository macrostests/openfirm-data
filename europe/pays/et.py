"""Éthiopie : sources officielles publiques d'entreprises."""
import re, json, urllib.parse


def forme(R, u, c, e, b, liens=45):
    t = b.decode("utf-8", "replace"); ty = (e.get("Content-Type") or "")[:40]
    print(f"\n[et] {u} : HTTP {c} {ty} {len(b)} o ; captcha={'captcha' in t.lower()}", flush=True)
    if "html" in ty:
        ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t); print("   titre", ti and ti.group(1).strip()[:100], "; tableaux", t.count("<table"), "lignes", t.count("<tr"))
        L = sorted(set(re.findall(r'(?:href|src)=["\']([^"\'#]+)', t)))
        F = [x for x in L if re.search(r"(?i)\.(xlsx?|csv|zip|pdf|js)(\?|$)", x)]; print("   fichiers", [x[-110:] for x in F][:liens]); print("   liens", [x[:90] for x in L if x not in F and not re.search(r"(?i)\.(css|png|jpg|svg|ico|webp|woff2?)|fonts\.|facebook|twitter|mailto|tel:", x)][:liens])
    elif "json" in ty:
        try:
            j = json.loads(t); print("   json", type(j).__name__, list(j)[:20] if isinstance(j, dict) else (len(j), list(j[0])[:30] if j and isinstance(j[0], dict) else ""))
        except Exception as x:
            print("   json illisible", type(x).__name__)
    else:
        print("   début", R.masque(t[:60]))


def essai(R, P, U, **k):
    for u in U:
        try:
            c, e, b = P.lire(u, timeout=45, maxi=3000000); forme(R, u, c, e, b, **k)
        except Exception as x:
            print(f"[et] {u} : {type(x).__name__} {str(x)[:160]}", flush=True)


def js(R, P, base, U, motif, large=160, maxn=14):
    for u in U:
        try:
            c, e, b = P.lire(urllib.parse.urljoin(base, u), timeout=60)
        except Exception as x:
            print(f"[et] {u} : {type(x).__name__} {str(x)[:120]}", flush=True); continue
        t = b.decode("utf-8", "replace"); print(f"\n[et] JS {u[-50:]} {c} {len(t)}", flush=True)
        print("   chemins", sorted({m for m in re.findall(r'["\'`]((?:https?://[a-z.-]*(?:gov\.et|chamber\.com)|/)?[\w./{}$-]*(?:api|search|member|supplier|compan|establish|agent|business|public)[\w/.{}$?=&-]*)["\'`]', t) if len(m) < 120})[:120])
        for m in list(re.finditer(motif, t))[:maxn]:
            print("   >", re.sub(r"\s+", " ", t[max(0, m.start() - large):m.end() + large]), flush=True)


def sonde(R):
    P = R.Poli(); M = "https://members.ethiopianchamber.com"
    c, e, b = P.lire(M + "/members"); forme(R, M + "/members", c, e, b)
    js(R, P, M, sorted(set(re.findall(r'/_next/static/chunks/[\w-]+\.js', b.decode("utf-8", "replace")))), r"fetch\(|NEXT_PUBLIC|/api/")
    c, e, b = P.lire("https://eris.efda.gov.et/assets/env.js"); print(b.decode()[:1500])
    js(R, P, "https://eris.efda.gov.et/", ["main.28dda6a8f215235b63cd.js"], r"(?i)public/|/Public")
    c, e, b = P.lire("https://production.egp.gov.et/egp/bids/all")
    js(R, P, "https://production.egp.gov.et/egp/", ["main-es2015.11746c5436a9ea05d1f5.js"], r"(?i)supplier-?(?:directory|list)|debarred|blacklist|loadChildren")
    essai(R, P, ["https://www.eca.gov.et/registered-contractors/", "https://www.eca.gov.et/documents/", "https://www.eca.gov.et/wp-json/wp/v2/media?per_page=100&_fields=source_url,mime_type", "https://esx.et/equity-market/listed-companies/", "https://ecma.gov.et/licensed-service-providers/", "https://rtds.ephi.gov.et/public/showdetail/395", "https://www.ppa.gov.et/directory", "https://ras.efda.gov.et/"])
    for h in ("https://acso.gov.et", "https://ecma.gov.et", "https://nbe.gov.et", "https://investethiopia.gov.et", "https://www.efda.gov.et", "https://www.ppa.gov.et", "https://www.eca.gov.et", "https://addischamber.com", "https://esx.et"):
        F = []
        try:
            for q in ("list", "licensed", "register", "ዝርዝር", "xls"):
                c, e, b = P.lire(h + "/wp-json/wp/v2/media?per_page=100&_fields=source_url,mime_type&search=" + urllib.parse.quote(q), timeout=60)
                if c == 200 and b[:1] == b"[":
                    F += [x["source_url"] for x in json.loads(b) if "image" not in x["mime_type"]]
                else:
                    print(h, q, c, len(b)); break
        except Exception as x:
            print(h, type(x).__name__, str(x)[:120])
        F = sorted(set(F)); print(f"\n[et] fichiers {h} : {len(F)} ; {[urllib.parse.unquote(x)[len(h):][-100:] for x in F][:90]}", flush=True)
    c, e, b = P.lire("https://open.africa/api/3/action/package_search?q=ethiopia&rows=200")
    for x in json.loads(b)["result"]["results"]:
        if re.search(r"(?i)compan|business|licen|supplier|contract|ngo|regist|invest|firm|factor|mining|industr|enterprise|bank|export", x["title"]):
            print("  OA", x["title"][:90], x.get("license_id"), [r.get("format") for r in x["resources"]][:5])
    c, e, b = P.lire("https://api.github.com/search/repositories?q=ethiopia+companies&per_page=50")
    for x in json.loads(b)["items"]:
        print("  GH", x["name"], "|", (x["description"] or "")[:90], x["size"], (x["license"] or {}).get("spdx_id"))
    c, e, b = P.lire("https://huggingface.co/api/datasets?search=ethiopia&limit=100"); print("  HF", [x["id"].split("/")[-1] for x in json.loads(b)])
