"""Cambodge : essais de sources officielles ou libres."""
import re, json, html as H, urllib.parse

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()


def liens(b, base):
    x = b.decode("utf-8", "replace"); return [(urllib.parse.urljoin(base, H.unescape(u).strip()), txt(t)[:80]) for u, t in re.findall(r"""(?is)<a\b[^>]*?href=["']([^"']+)["'][^>]*>(.*?)</a>""", x)]


def voir(P, R, u, n=60, mot=None):
    try:
        c, e, b = P.lire(u, timeout=40)
    except R.Refus as x:
        print("##", u, "REFUS", x); return None
    except Exception as x:
        print("##", u, type(x).__name__, str(x)[:100]); return None
    t = b.decode("utf-8", "replace"); m = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
    L = list(dict.fromkeys(liens(b, u))); L = [l for l in L if not mot or re.search(mot, l[0] + " " + l[1])]
    print("##", u, c, len(b), e.get("Content-Type"), "|", (m.group(1).strip()[:90] if m else ""), "|", len(L), "liens")
    if "html" in (e.get("Content-Type") or "") and len(L) < 8:
        print("  texte", txt(t)[:200], "scripts", re.findall(r'src="([^"]+\.js[^"]*)"', t)[:6])
    for l in L[:n]:
        print("  ", l[0][:170], "|", l[1])
    return b


def sonde(R):
    import subprocess
    P = R.Poli()
    for u in ("https://cccbic.org/directory-listing", "https://cccbic.org/business/1020/droppii-cambodia"):
        b = voir(P, R, u, 25, "business/|page=|cid=")
        if b:
            t = txt(b.decode("utf-8", "replace")); print("TXT", len(t), t[1200:3200])
    for u in ("https://www.cambodiaip.gov.kh/en/official-gazettes/", "https://www.cambodiaip.gov.kh/en/official-gazette-2026/", "https://www.cambodiaip.gov.kh/en/official-gazette-2025/", "https://www.cambodiaip.gov.kh/en/official-gazette-2022/"):
        voir(P, R, u, 70, r"(?i)gazette|\.pdf|week")
    for u in ("https://www.tax.gov.kh/en/tax-payer", "https://www.tax.gov.kh/en/public-service", "https://www.tax.gov.kh/en/e-service", "https://www.tax.gov.kh/en/notice", "https://www.tax.gov.kh/en/document-form"):
        voir(P, R, u, 60, r"(?i)list|search|check|enterprise|vat|taxpayer|stream|បញ្ជី|ស្វែង")
    b = voir(P, R, "https://cambodiatrade.com/", 5)
    x = H.unescape(b.decode("utf-8", "replace")) if b else ""; i = x.find("data-page="); print("CT", x[i:i + 800]); print(sorted(set(re.findall(r"https://cambodiatrade\.com/[a-z/-]+", x.replace("\\/", "/"))))[:80]); print(set(re.findall(r'"([a-zA-Z_]+)":', x)))
    b = voir(P, R, "https://www.taftac-cambodia.org/", 5); x = b.decode("utf-8", "replace") if b else ""
    i = x.lower().find("check out our map"); print("TAF", x[i - 500:i + 1500]); print(re.findall(r"(?i)(?:lat|longitude)[^<]{0,200}", x)[:5])
    for u in ("https://ecommercelicensing.moc.gov.kh/main.c9139b9d493daa95.js", "https://mot.gov.kh/main-RPQXMWWR.js"):
        try:
            x = P.lire(u)[2].decode("utf-8", "replace"); print("JS", u, len(x), sorted(set(re.findall(r"""["'`](https?://[^"'`\s]{5,120}|/?(?:api|v1|public|website)/[^"'`\s]{2,80})""", x)))[:80])
        except Exception as e:
            print("JS", u, e)
    try:
        b = P.lire("https://betterwork.org/wp-content/uploads/BFC-Active-factory-list-16Jul2026.pdf")[2]; open("/tmp/bfc.pdf", "wb").write(b)
        t = subprocess.run(["pdftotext", "-layout", "/tmp/bfc.pdf", "-"], capture_output=True, text=True).stdout; print("BFC", len(t), t.count("\f")); print(t[:2500])
    except Exception as x:
        print("pdftotext", x)
