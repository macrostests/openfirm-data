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


def texte(P, u, **k):
    try:
        c, e, b = P.lire(u, timeout=90, **k); return c, b.decode("utf-8", "replace")
    except Exception as x:
        print(f"[et] {u} : {type(x).__name__} {str(x)[:120]}", flush=True); return 0, ""


def sonde(R):
    P = R.Poli()
    try:
        R.r2().download_file("openfirm-site", "_state/europe/et/entreprises.parquet", "/tmp/o.parquet"); o = R.pd.read_parquet("/tmp/o.parquet"); print("[et] base existante", len(o), o["source"].value_counts().to_dict())
    except Exception as x:
        print("[et] base existante :", str(x)[:100])
    B = "https://mfrpublic.moh.gov.et"; vus = set()
    for u in ("/robots.txt", "/search", "/developers", "/data-request"):
        c, t = texte(P, B + u); print(f"\n[et] {u} {c} {len(t)}", re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", t))[:900] if u != "/search" else "")
        for s in re.findall(r'src="([^"]+\.js[^"]*)"', t):
            vus.add(s)
    for s in sorted(vus):
        c, y = texte(P, urllib.parse.urljoin(B + "/", s)); print("[et] js", s[-50:], c, len(y), sorted({m for m in re.findall(r'["\'`]((?:https?://[\w.-]*moh\.gov\.et)?/?[\w/${}.-]*(?:api|facilit)[\w/${}.?=&-]*)["\'`]', y) if len(m) < 100})[:50], flush=True)
    for u in ("https://mfr.moh.gov.et/swagger/public/index.html", "https://mfr.moh.gov.et/swagger/public/doc.json"):
        c, t = texte(P, u); print(u, c, len(t))
        if t[:1] == "{":
            j = json.loads(t); print({k: [list(v), [p.get("name") for p in list(v.values())[0].get("parameters", [])], list(v.values())[0].get("security")] for k, v in list(j.get("paths", {}).items())[:40]}, j.get("securityDefinitions"))
    for q in ("pdf", "contractor", "supplier", "award", "debar"):
        c, t = texte(P, "https://www.ppa.gov.et/wp-json/wp/v2/media?per_page=100&_fields=source_url,mime_type&search=" + q); print("[et] ppa", q, c, [urllib.parse.unquote(x["source_url"]).split("/")[-1][:70] for x in json.loads(t) if "image" not in x["mime_type"]][:60] if t[:1] == "[" else t[:100])
    for h, q in (("https://nbe.gov.et", "bank"), ("https://nbe.gov.et", "insurance"), ("https://nbe.gov.et", "microfinance"), ("https://nbe.gov.et", "financial")):
        c, t = texte(P, h + "/wp-json/wp/v2/pages?per_page=50&_fields=link,title&search=" + q); print("[et] nbe", q, c, [x["link"][18:90] for x in json.loads(t)] if t[:1] == "[" else "")
    for f in ("2026/01/Lists-of-Non-Profit-Organizations-NPOs.pdf", "2024/03/Lists-of-CSOs-for-verification-of-existance.pdf"):
        c, t = texte(P, "https://acso.gov.et/wp-content/uploads/" + f, maxi=50000); print("[et] acso", f, c, len(t))
