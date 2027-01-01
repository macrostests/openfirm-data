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
    P = R.Poli(); import sys; subprocess.run([sys.executable, "-m", "pip", "install", "-q", "openpyxl"], check=True)
    def essai(u, g):
        try:
            c, e, b = P.lire(u, timeout=150); print("==", u, c, len(b)); g(b)
        except Exception as x:
            print("==", u, type(x).__name__, str(x)[:200])
    def xl(b):
        for n, d in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str).items():
            print("  feuille", n, d.shape)
            for l in d.head(5).fillna("").values.tolist():
                print("     ", [R.masque(v)[:25] if re.search(r"\d{5}|@", str(v)) else str(v)[:28] for v in l[:12]])
    essai("https://www.reac.co.bw/common_up/reac/files/REAL%20ESTATE%20PROFESSIONAL%20LIST%202026%2027%20(8).xlsx", xl)
    def tour(b):
        t = _pdf(b); G = t.split("\f"); print("pages", len(G))
        for g in G[20:190:6]:
            l = [q.strip() for q in g.split("\n") if q.strip()]; print("   ", [q[:45] for q in l[:5]])
        k = t.find("Liquid Giraffe"); print(t[k - 3500:k + 2500])
    essai("https://botswanatourism.co.bw/sites/default/files/2025-08/Accomodation%20Directory%202024%20-%202025.pdf", tour)
    def adv(b):
        for l in _pdf(b).split("\n"):
            l.strip() and re.match(r"\s{0,3}\S|.*CATEGORY", l) and print("   ", l[:60])
    essai("https://www.bse.co.bw/wp-content/uploads/2026/10/141026-LIST-OF-BSE-REGISTERED-ADVISERS-1.pdf", adv)
