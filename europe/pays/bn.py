"""Brunei : avis de radiation du registre (ROCBN, ministère des Finances) et listes officielles."""
import re, subprocess, urllib.parse, html as H


def liens(x, base):
    r = []
    for h, t in re.findall(r'(?is)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', x):
        r.append((urllib.parse.urljoin(base, H.unescape(h)), re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", t))).strip()[:90]))
    return list(dict.fromkeys(r))


def sonde(R):
    P = R.Poli()
    def lis(u, **k):
        try:
            c, e, b = P.lire(u, **k); print(f"## {u[:130]} : {c} {e.get('Content-Type')} {len(b)} ; {e.get('Location') or ''}", flush=True); return b if c == 200 else b""
        except Exception as x:
            print(f"## {u[:130]} : {type(x).__name__} {str(x)[:120]}", flush=True); return b""
    for u in ("https://www.mofe.gov.bn/Divisions/notices.aspx", "https://www.mof.gov.bn/", "https://www.mofe.gov.bn/?p=3749", "https://www.mofe.gov.bn/?p=3368", "https://www.mofe.gov.bn/category/notice/", "https://www.mofe.gov.bn/wp-json/wp/v2/media?search=strik&per_page=100&_fields=source_url,title,date",
              "https://www.mofe.gov.bn/wp-json/wp/v2/media?search=published&per_page=100&_fields=source_url,title,date", "https://www.mofe.gov.bn/wp-json/wp/v2/pages?search=strike&per_page=50&_fields=link,title", "https://deps.mofe.gov.bn/", "https://data.gov.bn/"):
        b = lis(u).decode("utf-8", "replace")
        if "wp-json" in u:
            print(b[:3500])
        else:
            L = liens(b, u); s = [q for q in L if re.search(r"(?i)strik|gazette|radi|compan|contractor|supplier|licen|regist|publi|\.pdf|list", q[0] + q[1])]; print(len(L), s[:70])
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
    M = "https://www.mofe.gov.bn/Shared%20Documents/Registry%20of%20Companies%20and%20Business%20Names/"
    for u in ("https://www.mofe.gov.bn/wp-content/uploads/2026/04/Published-on-2nd-December-2025-1.pdf", M + "Strike/287(A)%20and%20287%20(B)/Publication%20on%2021st%20August%202024.pdf", M + "STRIKING%20OFF-2018-FIRST.pdf",
              M + "STRIKING%20OFF-287%20B(5)-2019-BIL%20NO%2026%20BTH%2015.10.19%20NOTICE.pdf", "https://www.mofe.gov.bn/Shared%20Documents/rocbn/STRIKING_OFF_157_5_2016.pdf",
              "https://deps.mofe.gov.bn/wp-content/uploads/2026/02/List-JMB-2026.pdf", "https://moh.gov.bn/wp-content/uploads/2025/12/Import-and-Wholesalers-License-holder-Database-2025.pdf"):
        b = lis(u)
        if b[:4] != b"%PDF":
            print(b[:200]); continue
        open("/tmp/a.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")
        l = [q for q in t.split("\n") if q.strip()]; print(t.count("\f"), "pages", len(l), "lignes ; RC", len(re.findall(r"R[F]?C[\s/]*\d+", t))); print("\n".join(l[:14] + ["..."] + l[len(l) // 2:len(l) // 2 + 5]))
