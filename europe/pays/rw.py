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
    def montre(b, n=1500):
        x = b.decode("utf-8", "replace"); x = re.sub(r"(?is)<(script|style|nav|header|footer)\b.*?</\1>", " ", x); print("   TXT", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x))[:n])
    fich = []; file = [("rca", "https://www.rca.gov.rw/publications"), ("rppa", "https://www.rppa.gov.rw/publications")]; vus = set()
    while file and len(vus) < 60:
        q, u = file.pop(0)
        if u in vus:
            continue
        vus.add(u); c, b = voir(u)
        for h, t in liens(u, b):
            if re.search(r"LIST_OF_REG|Categoris|STATISTICS", h) and "tx_filelist" in h and "sort" not in h:
                file.append((q, h))
            elif re.search(r"(?i)\.(pdf|xlsx?|csv|zip|docx?)$", h) and h not in fich:
                fich.append(h); print("   F", h)
    for u in ("https://www.rppa.gov.rw/all-registered-companies", "https://www.rppa.gov.rw/company-categorizations", "https://cmis.rca.gov.rw/", "https://rwandafda.gov.rw/registers/premises-lisences", "https://www.cma.rw/licensing/licensees", "https://data.gov.rw/", "https://www.rsb.gov.rw/index.php?id=133", "https://www.rsb.gov.rw/index.php?id=135", "https://licensing.rura.rw/", "https://www.umucyo.gov.rw/", "https://psf.org.rw/membership", "https://www.gmo.gov.rw/", "https://www.rmb.gov.rw/home", "https://www.rba.co.rw/"):
        c, b = voir(u); montre(b); x = b.decode("utf-8", "replace")
        print("   tables", x.count("<table"), "tr", x.count("<tr"), "iframes", re.findall(r'<iframe[^>]+src="([^"]+)', x)[:5], "scripts", re.findall(r'<script[^>]+src="([^"]+)', x)[:12], "forms", re.findall(r'<form[^>]+>', x)[:3])
        if "rppa" in u or "licens" in u or "lisenc" in u or "rsb" in u or "cmis" in u:
            for h, t in liens(u, b)[:400]:
                if re.search(r"(?i)\.(pdf|xlsx?|csv)|page|categor|licen|cooperat|fileadmin", h):
                    print("   ", t[:70], "|", h[:260])
