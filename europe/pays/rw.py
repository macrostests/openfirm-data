"""Rwanda : listes officielles d'entreprises (essais)."""
import re, json, html, urllib.parse


def liens(u, b):
    x = b.decode("utf-8", "replace")
    return [(urllib.parse.urljoin(u, html.unescape(h).strip()), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()) for h, t in re.findall(r'(?is)<a\b[^>]*?href\s*=\s*["\']([^"\']+)["\'][^>]*>(.*?)</a>', x)]


def sonde(R):
    P = R.Poli()
    def voir(u, **k):
        try:
            c, e, b = P.lire(u, timeout=60, **k); print(f"== {c} {e.get('Content-Type')} {len(b)} {u}"); return c, b
        except Exception as x:
            print(f"== ECHEC {u} {type(x).__name__} {str(x)[:160]}"); return 0, b""
    try:
        s = R.r2_json("rw/stats.json"); print("base", json.dumps(s, ensure_ascii=False)[:900])
        R.r2().download_file("openfirm-site", "_state/europe/rw/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet"); print(len(a), a.source.value_counts().to_dict(), list(a.columns), a.numero.head(5).tolist())
    except Exception as x:
        print("base", x)
    for u in ("https://www.rca.gov.rw/publications", "https://www.rca.gov.rw/", "https://rppa.gov.rw/publications", "https://www.rppa.gov.rw/", "https://rwandafda.gov.rw/", "https://rwandafda.gov.rw/monitoring-tool/documents-management/", "https://www.rmb.gov.rw/", "https://www.rmb.gov.rw/publications",
              "https://www.rsb.gov.rw/certifications/directories/qms-certified-companies", "https://www.rura.rw/", "https://www.rura.rw/index.php?id=23", "https://www.bnr.rw/", "https://www.cma.rw/", "https://www.rgb.rw/", "https://psf.org.rw/", "https://www.psf.org.rw/", "https://rdb.rw/", "https://org.rdb.rw/", "https://osc.rdb.rw/en/", "https://data.gov.rw/", "https://www.minijust.gov.rw/official-gazette", "https://www.rra.gov.rw/en/publications", "https://www.rra.gov.rw/", "https://www.umucyo.gov.rw/", "https://data.open-contracting.org/en/publication/145", "https://www.statistics.gov.rw/", "https://www.minicom.gov.rw/", "https://www.reb.rw/"):
        c, b = voir(u); L = liens(u, b); vus = set()
        for h, t in L:
            if h in vus or h.startswith(("mailto", "tel", "javascript")):
                continue
            vus.add(h)
            if re.search(r"(?i)\.(pdf|xlsx?|csv|zip|docx?)\b|list|licen|regist|compan|cooperat|director|directory|supplier|publicat|data|operator|member|download|urutonde", h + t):
                print("   ", t[:70], "|", h[:230])
    for h in ("https://rdb.rw", "https://org.rdb.rw", "https://rwandafda.gov.rw"):
        for q in ("list", "companies", "deregist", "struck", "licensed", "removal"):
            c, b = voir(f"{h}/wp-json/wp/v2/media?per_page=100&_fields=source_url,date,mime_type&search={q}")
            try:
                j = json.loads(b); [print("   ", m["date"][:10], m["source_url"][-160:]) for m in j if "image" not in m["mime_type"]]
            except Exception as x:
                print("   pas json", str(x)[:80]); break
