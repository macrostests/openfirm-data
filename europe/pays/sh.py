import re, html as H, io, urllib.parse


def _txt(x):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x)))).strip()


def _base(R, cc):
    try:
        R.r2().download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet")
        print("BASE", cc, len(a), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict(), a["id"].head(3).tolist())
    except Exception as e:
        print("BASE", cc, type(e).__name__, str(e)[:100])


def _voir(R, P, u, motif=r".", n=40, t=500):
    try:
        c, e, b = P.lire(u, timeout=60)
    except Exception as x:
        print("##", u, type(x).__name__, str(x)[:150]); return b""
    s = b.decode("utf-8", "replace"); print("##", u, c, e.get("Content-Type"), len(b), "|", _txt(s)[:t] if b[:4] != b"%PDF" else "pdf")
    L = []
    for l, z in re.findall(r"(?s)<a[^>]*href=[\"']([^\"']+)[^>]*>(.*?)</a>", s):
        if re.search(motif, l + " " + _txt(z)) and (l, _txt(z)[:60]) not in L:
            L.append((l[:160], _txt(z)[:60]))
    print("   liens", len(L), L[:n]); return b


def sonde(R):
    P = R.Poli(); _base(R, "sh"); G = "https://www.sainthelena.gov.sh"
    for u in ("/public-services/registry", "/?p=33230", "/?p=26946", "/?p=63559", "/?p=33617"):
        _voir(R, P, G + u, r"(?i)compan|regist|gazette|business|contract|supplier|licen|pdf|xls", 60, 1500)
    for u in ("/wp-json/wp/v2/search?per_page=50&search=register", "/wp-json/wp/v2/search?per_page=50&search=companies", "/wp-json/wp/v2/search?per_page=50&search=gazette", "/wp-json/wp/v2/media?per_page=100&search=register", "/wp-json/wp/v2/media?per_page=100&search=businesses", "/wp-json/wp/v2/media?per_page=100&search=licence", "/wp-json/wp/v2/media?per_page=100&search=contract"):
        try:
            c, e, b = P.lire(G + u, timeout=60); import json; j = json.loads(b) if c == 200 else []
            print("WP", u, c, e.get("X-WP-Total"), [(z.get("source_url") or z.get("url"), str(z.get("title"))[:80] if isinstance(z.get("title"), str) else "") for z in j][:100])
        except Exception as x:
            print("WP", u, type(x).__name__, str(x)[:200])
    b = _voir(R, P, G + "/app/uploads/2025/11/SHG-Contract-Register-31-10-2025.pdf")
    if b[:4] == b"%PDF":
        import subprocess; open("/tmp/x.pdf", "wb").write(b)
        subprocess.run("which pdftotext || (sudo apt-get update -qq; sudo apt-get install -y -qq poppler-utils)", shell=True, capture_output=True)
        t = subprocess.run(["pdftotext", "-layout", "/tmp/x.pdf", "-"], capture_output=True).stdout.decode(); print(len(t), t[:3000])
    for u in ("https://sthelenatourism.com/", "https://www.ascension.gov.ac/", "https://www.investinsthelena.com/", "https://www.fsra.co.sh/", "https://www.chamberofcommerce.co.sh/", "https://www.tristandc.com/", "https://www.esh.co.sh/"):
        _voir(R, P, u, r"(?i)business|director|member|regist|licen|accommod|compan", 50, 200)
