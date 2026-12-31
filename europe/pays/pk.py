"""Pakistan : listes publiques de sociétés (SECP, autorités provinciales, chambres, données ouvertes)."""
import re, time, json, html as H, urllib.request, urllib.error, urllib.parse
from concurrent.futures import ThreadPoolExecutor

PAGES = {
    "secp": ["https://www.secp.gov.pk/data-and-statistics/corporates/", "https://www.secp.gov.pk/document/data-for-website-company-incorporation/"],
    "secp-nu": ["https://secp.gov.pk/data-and-statistics/corporates/"],
    "secp-es": ["https://eservices.secp.gov.pk/eServices/NameSearch.jsp"],
    "secp-leap": ["https://leap.secp.gov.pk/"],
    "pra": ["https://reg.pra.punjab.gov.pk/ATLSearchUtility.aspx"],
    "pra-e": ["https://e.pra.punjab.gov.pk/public/txplogin.xhtml"],
    "srb": ["https://www.srb.gos.pk/"],
    "srb-e": ["https://e.srb.gos.pk/ATLSearchUtility.aspx"],
    "kpra": ["https://kpra.gov.pk/", "https://kpra.gov.pk/?p=7219"],
    "bra": ["https://bra.gob.pk/"],
    "odp": ["https://opendata.com.pk/api/3/action/package_search?q=companies&rows=50", "https://opendata.com.pk/api/3/action/package_show?id=yellow-pages-of-pakistan"],
    "fpcci": ["https://fpcci.org.pk/members/", "https://fpcci.org.pk/"],
    "tdap": ["https://tdap.gov.pk/"],
    "ehcs": ["https://ehcs.tdap.gov.pk/exhibitors-directory/"],
    "exporters": ["https://exportersdirectory.tdap.gov.pk/"],
    "psx": ["https://dps.psx.com.pk/symbols"],
    "kcci": ["https://www.kcci.com.pk/"],
    "lcci": ["https://lcci.com.pk/"],
    "icci": ["https://icci.com.pk/"],
    "scci": ["https://scci.com.pk/"],
    "aptma": ["https://aptma.org.pk/"],
    "pec": ["https://verification.pec.org.pk/v/constructor"],
    "pseb": ["https://techdestination.com/", "https://www.pseb.org.pk/"],
    "pasha": ["https://www.pasha.org.pk/members/"],
    "ppra": ["https://epms.ppra.gov.pk/public/"],
    "pta": ["https://www.pta.gov.pk/"],
    "drap": ["https://www.dra.gov.pk/"],
    "cda": ["https://www.cda.gov.pk/Assets/pdf/class_A.pdf"],
    "fbr1": ["https://download1.fbr.gov.pk/Docs/20221519130962STGO7of2022.pdf"],
    "pbs": ["https://www.pbs.gov.pk/content/business-register"],
}
txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()


def lire(R, u, m=6000000, t=50):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=t) as r:
            return r.status, r.read(m), r.headers, r.geturl()
    except urllib.error.HTTPError as e:
        return e.code, b"", e.headers, u
    except Exception as e:
        return f"{type(e).__name__} {str(e)[:110]}", b"", {}, u


def sonde(R):
    def une(t):
        nom, us = t; out = []
        for u in us:
            if not R.permis(u):
                q = urllib.parse.urlsplit(u); s = lire(R, f"{q.scheme}://{q.netloc}/robots.txt", 3000)
                out.append(f"[{nom}] robots refuse ou illisible : {s[0]} {s[1][:150]!r}"); break
            time.sleep(1.5); s, b, h, f = lire(R, u); x = b.decode("utf-8", "replace")
            out.append(f"[{nom}] {s} {h.get('Content-Type') if h else ''} {len(b)} o {f[:110]}")
            if s in (403, 429) or not b:
                break
            if b[:4] == b"%PDF":
                continue
            if x[:1] in "[{":
                j = json.loads(x)
                if isinstance(j, dict) and "result" in j:
                    P = j["result"].get("results") or [j["result"]]
                    for p in P:
                        out.append(f"   {p.get('title')} | {p.get('license_title')} | " + " ; ".join(f"{r.get('format')} {r.get('size')} {r.get('url')}" for r in p.get("resources", [])[:4])[:500])
                else:
                    out.append(f"   {type(j).__name__} {len(j)} {list(j[0]) if isinstance(j, list) and isinstance(j[0], dict) else ''}")
                continue
            L = [(H.unescape(a), txt(c)[:90]) for a, c in re.findall(r"(?is)<a[^>]+href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", x)]
            g = [l for l in dict.fromkeys(L) if re.search(r"\.(xlsx?|csv|zip|pdf|docx?)\b|wpdmdl|member|director|list|taxpayer|licen|search|compan|registr|exporter", l[0] + l[1], re.I)]
            out.append("   titre " + txt(" ".join(re.findall(r"(?is)<title.*?</title>", x)))[:100] + f" ; tableaux {len(re.findall('<table', x))}, lignes {len(re.findall('<tr', x))} ; champs {re.findall(r'<(?:input|select)[^>]*name=.([^ >]+)', x)[:14]}")
            for a, c in g[:130 if nom.startswith("secp") else 22]:
                out.append(f"   {c} -> {a[:170]}")
        return "\n".join(out)
    with ThreadPoolExecutor(12) as ex:
        for o in ex.map(une, PAGES.items()):
            print(o, flush=True)


def recolte(R):
    raise RuntimeError("pk : pas encore de lecture")
