"""Brunei : avis de radiation du registre (ROCBN, ministère des Finances) et listes officielles."""
import re, subprocess, urllib.parse, html as H


def liens(x, base):
    r = []
    for h, t in re.findall(r'(?is)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', x):
        r.append((urllib.parse.urljoin(base, H.unescape(h)), re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", t))).strip()[:90]))
    return list(dict.fromkeys(r))


def sonde(R):
    import json
    P = R.Poli()
    def lis(u, **k):
        try:
            c, e, b = P.lire(u, **k); print(f"## {u[:150]} : {c} {e.get('Content-Type')} {len(b)} ; total {e.get('X-WP-Total')}", flush=True); return b if c == 200 else b""
        except Exception as x:
            print(f"## {u[:130]} : {type(x).__name__} {str(x)[:120]}", flush=True); return b""
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
    M = "https://www.mof.gov.bn/wp-json/wp/v2/media?per_page=100&_fields=source_url,title&"; vus = {}
    for q in ("strik", "published", "publication", "gazette", "287", "compan", "register", "contractor", "supplier", "licen", "list", "business name", "senarai"):
        b = lis(M + "search=" + urllib.parse.quote(q))
        for z in json.loads(b or b"[]"):
            vus.setdefault(z["source_url"], z["title"]["rendered"])
    for u in vus:
        print("  ", u[-110:])
    S = [u for u in vus if re.search(r"(?i)strik|publi(shed|cation)[-_ ]on", u) and not re.search(r"(?i)notice-01|guideline|faq|form", u) and u.lower().endswith(".pdf")]
    tous = set()
    for u in S:
        b = lis(urllib.parse.urljoin("https://www.mof.gov.bn/", u))
        if b[:4] != b"%PDF":
            continue
        open("/tmp/a.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")
        l = [q for q in t.split("\n") if q.strip()]; n = set(re.findall(r"(?:RF?C|BN|P)[\s/]*\d+", t)); tous |= n
        print(t.count("\f"), "pages", len(l), "lignes ; numéros", len(n), "réunis", len(tous)); print("\n".join(x[:150] for x in l[:9] + ["..."] + l[len(l) // 2:len(l) // 2 + 3]))
    for u in ("https://www.bdcb.gov.bn/regulatory/list-of-bdcb-licensees", "https://www.bdcb.gov.bn/regulatory/list-of-bdcb-licensees?page=97", "https://www.mof.gov.bn/div_revenue_listofpublicaccountants/", "https://www.aiti.gov.bn/", "https://www.mod.gov.bn/", "https://www.labour.gov.bn/", "https://www.kheu.gov.bn/", "https://www.bruneitourism.com/", "https://www.dare.gov.bn/", "https://business.mofe.gov.bn/", "https://www.agc.gov.bn/", "https://moh.gov.bn/wp-json/wp/v2/media?per_page=100&_fields=source_url&search=licen", "https://data.gov.bn/"):
        b = lis(u).decode("utf-8", "replace")
        if "wp-json" in u:
            print(b[:2500]); continue
        print(" texte", re.sub(r"\s+", " ", re.sub(r"(?s)<(script|style).*?</\1>|<[^>]+>", " ", b))[:1500 if "bdcb" in u else 250]); L = liens(b, u); print(len(L), [q for q in L if re.search(r"(?i)compan|contractor|supplier|licen|regist|director|dataset|award|terms|disclaim|operator|agenc", q[0] + q[1])][:25])
