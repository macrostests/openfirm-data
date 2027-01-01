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
    subprocess.run('which pdftotext || (sudo apt-get update -qq; sudo apt-get install -y -qq poppler-utils)', shell=True, capture_output=True)
    P = R.Poli()
    def pdf(u, n=2500, saut=0):
        try:
            c, e, b = P.lire(u, timeout=300)
        except Exception as x:
            print("PDF", u[-70:], type(x).__name__, x); return ""
        open("/tmp/k.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/k.pdf", "-"], capture_output=True, text=True).stdout
        print("##PDF", u[-70:], c, len(b), "pages", t.count("\f"), "texte", len(t), "LTD", len(re.findall(r"(?i)\bltd", t)), "Cambodia", len(re.findall(r"(?i)cambodia", t))); print(t[saut:saut + n]); return t
    t = pdf("https://www.cambodiaip.gov.kh/wp-content/uploads/2026/12/DIP-Weekly-Official-Gazette-Week-44-of-2026-30-Oct-2026.pdf", 9000)
    k = len(t) // 2; print("=====MILIEU"); print(t[k:k + 5000]); print("=====FIN"); print(t[-3000:])
    for m in list(re.finditer(r"(?i)cambodia", t))[40:48]:
        print("--", t[max(0, m.start() - 500):m.end() + 100])
    pdf("http://cambodiaip.gov.kh/wp-content/uploads/DocResources/33bee9a8-3846-4170-bb08-b476e4574bd6_e9e18593-8994-4a44-818e-1c9f313dbe17-kh.pdf", 3000, 20000)
    voir(P, R, "https://www.cambodiaip.gov.kh/en/official-gazettesofficial-gazettes-2015official-gazettes-2016official-gazettes-2017case-studyip-pororouseful-linklist-of-agentsworld-ip-d", 40, "(?i)pdf|gazette|distrib|agent")
    for u in ("https://www.cambodiaip.gov.kh/en/", "https://www.cambodiaip.gov.kh/en/official-gazette-2023/", "https://www.cambodiaip.gov.kh/en/official-gazette-2024/"):
        voir(P, R, u, 12, r"(?i)\.pdf|distrib|exclusive|agent|search")
    for u in ("https://www.tax.gov.kh/en/tax-payer-large", "https://www.tax.gov.kh/en/tax-payer-medium", "https://www.tax.gov.kh/en/notice"):
        b = P.lire(u)[2].decode("utf-8", "replace"); t = txt(b); i = t.find("Notice") ; print("GDT", u, len(t), t[600:3500])
    try:
        x = P.lire("https://ecommercelicensing.moc.gov.kh/main.c9139b9d493daa95.js")[2].decode("utf-8", "replace")
        for m in re.finditer(r"apiUrl|baseUrl|\.get\(|\.post\(|ec-api", x):
            print("EC", x[max(0, m.start() - 60):m.end() + 140].replace("\n", " "))
    except Exception as e:
        print("EC", e)
    b = P.lire("https://cambodiatrade.com/")[2].decode("utf-8", "replace"); m = re.search(r'data-page="([^"]+)"', b); j = json.loads(H.unescape(m.group(1)))["props"]
    for k, v in j.items():
        if isinstance(v, list) and v:
            print("CT", k, len(v), str(v[0])[:600])
    print("CT menu", str(j.get("menu"))[:1500], str(j.get("headerMenu"))[:1500])
