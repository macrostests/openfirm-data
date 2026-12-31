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


def sonde(R):
    P = R.Poli()
    essai(R, P, ["https://members.ethiopianchamber.com/", "https://members.ethiopianchamber.com/robots.txt", "https://members.ethiopianchamber.com/sitemap.xml",
        "https://ethiopianchamber.com/", "https://addischamber.com/", "https://etrade.gov.et/", "https://data.gov.et/", "https://www.mor.gov.et/", "https://production.egp.gov.et/egp/bids/all", "https://egp.gov.et/", "https://www.ppa.gov.et/", "https://ppa.gov.et/", "https://www.fppa.gov.et/",
        "https://investethiopia.gov.et/", "https://www.efda.gov.et/", "https://eris.efda.gov.et/", "https://eca.gov.et/", "https://nbe.gov.et/", "https://esx.et/", "https://ecma.gov.et/", "https://mom.gov.et/", "https://ethiopian-mining-cadastre.portal.miningcadastre.org/", "https://portals.landfolio.com/ethiopia/", "https://acso.gov.et/", "https://acso.gov.et/en/organizations",
        "https://www.mui.gov.et/", "https://ecx.com.et/", "https://ethiopianexporters.com/", "https://www.motri.gov.et/", "https://customs.gov.et/", "https://www.eservices.gov.et/", "https://ecaa.gov.et/", "https://eservice.eca.et/", "https://www.moh.gov.et/", "https://open.africa/api/3/action/package_search?q=ethiopia&rows=200",
        "https://api.github.com/search/repositories?q=ethiopia+companies&per_page=50", "https://huggingface.co/api/datasets?search=ethiopia&limit=100", "https://zenodo.org/api/records?q=ethiopia+companies+list&size=25"])
