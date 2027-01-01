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
            for l in d.iloc[5:16].fillna("").values.tolist():
                print("     ", [R.masque(v)[:40] if len(str(v)) > 2 and i not in (0,) and not re.search("(?i)name|company|categor|address|firm", str(v)) else str(v)[:40] for i, v in enumerate(l[:12])])
            print("   mots de société par colonne", {c: int(d[c].fillna("").str.contains(r"(?i)\bpty\b|ltd|limited|propert").sum()) for c in d.columns})
    essai("https://www.reac.co.bw/common_up/reac/files/REAL%20ESTATE%20PROFESSIONAL%20LIST%202026%2027%20(8).xlsx", xl)
    def cat(b):
        t = _pdf(b); l = [q for q in t.split("\n") if q.strip()]; print("pages", t.count("\f"), len(l)); q = [x for x in l if re.search(r"(?i)\bpty\b|\bltd\b|limited", x)]; print(len(q)); print("\n".join("   " + x[:140] for x in q[:30])); print("\n".join("   " + x[:140] for x in l[200:260]))
    essai("https://bitc.co.bw/Views/areas/main/export/home/media/catalogue.pdf", cat)
    for u in ("https://www.ub.bw/connect/tenders", "https://www.competitionauthority.co.bw/mergers-and-monopolies", "https://www.competitionauthority.co.bw/merger-decisions", "https://www.bamb.co.bw/publications", "https://www.statsbots.org.bw/latest-publications"):
        essai(u, lambda b: print([(t, a[-110:]) for a, t in _lie(b.decode("utf-8", "replace"), u).items()][:40]))
