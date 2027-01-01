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


def pdf(b):
    import subprocess
    subprocess.run("which pdftotext >/dev/null || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    open("/tmp/kh.pdf", "wb").write(b); return subprocess.run(["pdftotext", "-layout", "/tmp/kh.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")


def sonde(R):
    import io
    P = R.Poli()
    O = "https://data.opendevelopmentcambodia.net/api/3/action/package_show?id="
    for k in ("company-registration", "economiclandconcessions", "environmental-impacts-assessments-", "local-business-services", "mining-license-in-cambodia-1995-2014-type-dataset", "operators-operating-telecommunication-services", "sez-data-profile", "sme-dataset", "tracking-public-revenues-from-mining-in-cambodia"):
        try:
            j = json.loads(P.lire(O + k)[2])["result"]; print("##ODC", k, j.get("license_id"), str(j.get("notes"))[:200])
            for r in j["resources"]:
                if re.search(r"(?i)csv|xls", r["format"]):
                    b = P.lire(r["url"])[2]; d = R.pd.read_excel(io.BytesIO(b), dtype=str, header=None) if b[:2] == b"PK" else R.pd.read_csv(io.BytesIO(b), dtype=str, encoding_errors="replace", header=None)
                    print("  res", r["url"], d.shape)
                    for l in d.head(3).values.tolist():
                        print("    ", [str(c)[:45] for c in l])
        except Exception as x:
            print("ODC", k, type(x).__name__, str(x)[:200])
    t = pdf(P.lire("https://betterwork.org/wp-content/uploads/BFC-Active-factory-list-16Jul2026.pdf")[2]); print("##BFC", len(t), t.count("\f"), "LTD", len(re.findall(r"(?i)\bltd", t))); print(t[:2500]); print(t[60000:61500])
    x = P.lire("https://ecommercelicensing.moc.gov.kh/main.c9139b9d493daa95.js")[2].decode("utf-8", "replace"); i = x.find("window.__"); print("##EC", sorted(set(re.findall(r"\$\{[a-zA-Z]+\}/[a-zA-Z0-9/_?=-]+|path:\"[^\"]*\"|\.api_url[^,;]{0,80}|slug==?\"[^\"]*\"", x)))[:80])
    b = P.lire("https://cambodiatrade.com/")[2].decode("utf-8", "replace"); j = json.loads(H.unescape(re.search(r'data-page="([^"]+)"', b).group(1)))["props"]
    print("##CT", {k: (type(v).__name__, len(v) if hasattr(v, "__len__") else v) for k, v in j.items()}); print(str(j.get("listSupplier"))[:1500]); print([m for m in re.findall(r"'path': '([^']+)'|'url': '([^']+)'", str(j))][:60])
    x = P.lire("https://cambodiatrade.com/build/assets/app-16d495ab.js")[2].decode("utf-8", "replace"); print("##CTJS", len(x), sorted(set(re.findall(r"Pages/[A-Za-z/]+|\"/?[a-z-]*supplier[a-z/-]*\"", x)))[:120])
    for u in ("https://www.cambodiaip.gov.kh/en/exclusive-goods-for-2024/", "https://www.cambodiaip.gov.kh/en/list-of-agents/"):
        voir(P, R, u, 25, r"(?i)DocResources|uploads/20")
    t = pdf(P.lire("http://cambodiaip.gov.kh/wp-content/uploads/DocResources/727e7d51-9ff1-44cb-8625-e0cd6b905cfa_e9e18593-8994-4a44-818e-1c9f313dbe17-kh.pdf")[2]); print("##EXCL", len(t), t[:800])
    n = 0
    for p in range(1, 4):
        b = P.lire(f"https://cccbic.org/directory-listing?page={p}")[2]; k = {l[0] for l in liens(b, "https://cccbic.org/") if "/business/" in l[0]}; print("##CCCBIC", p, len(k), re.findall(r"(?i)page=(\d+)", b.decode("utf-8", "replace"))[-3:], re.findall(r"(?i)[^<>]{0,40}(?:results|showing|total)[^<>]{0,40}", b.decode("utf-8", "replace"))[:5])
