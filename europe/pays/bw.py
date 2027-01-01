"""Botswana : listes officielles publiées."""
import html as H, io, json, re, subprocess, urllib.parse

MOTS = re.compile(r"(?i)licen[sc]|regist|regulat|supplier|contractor|director|operator|compan|member|list|entit|accredit|vendor|award|dealer|agent|establish|approved|download|publication|search|open.?data")


def _lie(h, u):
    S = {}
    for a, t in re.findall(r"""(?is)<a[^>]+href\s*=\s*["']([^"']+)["'][^>]*>(.*?)</a>""", h):
        t = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", t))).strip()[:70]; a = urllib.parse.urljoin(u, H.unescape(a).strip()).split("#")[0]
        if a.startswith("http") and (MOTS.search(a) or MOTS.search(t)):
            S.setdefault(a, t)
    return S


def _pdf(b, k="x"):
    subprocess.run("which pdftotext >/dev/null || (sudo apt-get update -qq && sudo apt-get install -y -qq poppler-utils)", shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    open(f"/tmp/{k}.pdf", "wb").write(b)
    return subprocess.run(["pdftotext", "-layout", f"/tmp/{k}.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")


def sonde(R):
    P = R.Poli(); f = lambda k: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", k))).strip()
    def essai(u, g):
        try:
            c, e, b = P.lire(u, timeout=150); print("==", u, c, len(b)); g(b)
        except Exception as x:
            print("==", u, type(x).__name__, str(x)[:200])
    def xl(b):
        import subprocess as s, sys; s.run([sys.executable, "-m", "pip", "install", "-q", "openpyxl"], check=True)
        for n, d in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str).items():
            print("  feuille", n, d.shape)
            for l in d.head(7).fillna("").values.tolist():
                print("     ", [str(v)[:35] for v in l[:10]])
    essai("https://www.bocra.org.bw/sites/default/files/LATEST%20BOCRA%20LICENSEE%20LIST%20AS%20%40%20END%20OF%20MARCH%202025....xlsx", xl)
    def tour(b):
        t = _pdf(b).split("\n"); q = [l for l in t if re.search(r"(?i)\(?pty|limited|\bltd", l)]; print("  pty", len(q), "mails", sum("@" in l for l in t)); print("\n".join("    " + l[:150] for l in q[:15])); k = [i for i, l in enumerate(t) if "@" in l]
        for a in (len(k) // 5, len(k) // 2, len(k) * 4 // 5):
            print("  ----"); print("\n".join("    " + l[:190] for l in t[k[a] - 14:k[a] + 14]))
    essai("https://botswanatourism.co.bw/sites/default/files/2025-08/Accomodation%20Directory%202024%20-%202025.pdf", tour)
    essai("https://www.bse.co.bw/wp-content/uploads/2026/10/141026-LIST-OF-BSE-REGISTERED-ADVISERS-1.pdf", lambda b: print("\n".join(l[:120] for l in _pdf(b).split("\n") if l.strip())[:2500]))
    def bse(b):
        h = b.decode("utf-8", "replace"); k = h.find("Listed Companies"); print(re.sub(r"\s+", " ", h[k:k + 1500])); print([f(t)[:60] for t in re.findall(r"(?is)<h[2-5][^>]*>(.*?)</h[2-5]>", h)][:90])
    essai("https://www.bse.co.bw/companies/", bse)
    def page(b):
        h = b.decode("utf-8", "replace"); x = f(re.sub(r"(?is)<(script|style|nav|header|footer)[ >].*?</\\1>", " ", h)); print("   ", len(x), x[:900]); print([(t, a[:140]) for a, t in _lie(h, U[0]).items()][:30])
    U = [""]
    for u in ("https://www.reac.co.bw/reac-content/id/6/memberships/", "https://www.baoa.org.bw/", "https://www.caab.co.bw/", "https://www.fia.gov.bw/", "https://www.bih.co.bw/", "https://www.botswanapost.co.bw/", "https://www.botswanatourism.co.bw/", "https://www.brandbotswana.co.bw/", "https://www.bhconline.co.bw/", "https://www.botswanalawsociety.org.bw/", "https://lawsociety.org.bw/", "https://www.tradebotswana.co.bw/", "https://www.bitc.co.bw/procurement/register", "https://www.botswanatradeportal.org.bw/index.php?r=site/display&id=1", "https://www.egp.gov.bw/", "https://www.bamb.co.bw/", "https://www.bpopf.co.bw/", "https://data.misa.org/en/entity/3lbgktdbpxh?page=22"):
        U[0] = u; essai(u, page)
