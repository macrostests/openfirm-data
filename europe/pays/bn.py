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
    tx = lambda b: re.sub(r"\s+", " ", H.unescape(re.sub(r"(?s)<(script|style|nav|header|footer).*?</\1>|<[^>]+>", " ", b.decode("utf-8", "replace") if isinstance(b, bytes) else b)))
    b = tx(lis("https://www.mof.gov.bn/footer_termsandcondition/")); i = max(0, b.lower().rfind("terms")); print(b[-3500:])
    for u in ("https://www.data.gov.bn/data-policy-terms-of-use/", "https://business.mofe.gov.bn/term-of-use/", "https://www.bruneitourism.com/travel-agents-list/", "https://www.aiti.gov.bn/licences/operating-licence/", "https://www.aiti.gov.bn/equipment-importation/dealer-telecommunications-licence/"):
        b = tx(lis(u)); print(len(b), b[-3000:])
    x = lis("https://www.bdcb.gov.bn/regulatory/list-of-bdcb-licensees").decode("utf-8", "replace"); i = x.find("pagination"); k = [m.start() for m in re.finditer("(?i)Sdn Bhd|Berhad", x)]
    print("pages", re.findall(r"licensees[?]page=(\d+)", x)[-3:], "positions", k[:8]); print(x[k[0] - 2500:k[0] + 1500] if k else ""); print(tx(x)[-2500:])
    print([q for q in liens(x, "https://www.bdcb.gov.bn/") if re.search("(?i)terms|disclaim|copyright", q[0] + q[1])])
    for h in ("https://www.mod.gov.bn", "https://business.mofe.gov.bn", "https://www.data.gov.bn", "https://www.agc.gov.bn", "https://www.kheu.gov.bn"):
        for q in ("list", "compan", "contractor", "senarai", "licen", "syarikat"):
            z = lis(f"{h}/wp-json/wp/v2/media?per_page=100&_fields=source_url&search={q}")
            try:
                print("  ", [v["source_url"].split("uploads/")[-1][:100] for v in json.loads(z)][:60])
            except Exception as e:
                print("  ", type(e).__name__); break
