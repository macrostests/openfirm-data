"""Seychelles : listes officielles de sociétés (avis du Journal officiel, entités agréées). La recherche du registre répond par une erreur 500."""
import html as H, re, subprocess, urllib.parse


def textes(b, n="/tmp/sc_s.pdf"):
    subprocess.run("which pdftotext >/dev/null || (sudo apt-get update -qq && sudo apt-get install -y -qq poppler-utils)", shell=True, check=True, stdout=subprocess.DEVNULL)
    open(n, "wb").write(b)
    return subprocess.run(["pdftotext", "-layout", n, "-"], capture_output=True).stdout.decode("utf-8", "replace")


def net(x):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"(?s)<[^>]+>", " ", x))).strip()


def voir(P, R, u, n=14, mots=None, liens=25):
    try:
        c, e, b = P.lire(u, timeout=120)
    except Exception as x:
        print("==", u[:110], type(x).__name__, str(x)[:120], flush=True); return None
    print(f"== {u[:150]} : {c}, {len(b)} o, {e.get('Content-Type')}", flush=True)
    if b[:4] == b"%PDF":
        t = textes(b); L = [l for l in t.splitlines() if l.strip()]
        print(f"   {t.count(chr(12))} p, {len(L)} lignes, Ltd {len(re.findall(r'(?i)ltd|limited', t))}", flush=True)
        for l in L[:n]:
            print("   >", l[:190], flush=True)
        return t
    t = b.decode("utf-8", "replace"); s = re.sub(r"(?is)<(script|style).*?</\1>", " ", t)
    print("   texte", net(s)[:n * 60], flush=True); L = {}
    for h, x in re.findall(r"(?is)<a\b[^>]*href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", s):
        if re.search(mots or r"(?i)list|regist|licen[cs]|compan|download|supplier|operator|pdf|xls|csv|page", h + net(x)):
            L[urllib.parse.urljoin(u, h)] = net(x)
    for h, x in list(L.items())[:liens]:
        print("   -", h[:170], "|", x[:70], flush=True)
    return t


def base(R, cc):
    try:
        R.r2().download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/b.parquet"); a = R.pd.read_parquet("/tmp/b.parquet")
        print(f"BASE {cc} {len(a)}", a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict(), list(a.columns), flush=True)
    except Exception as x:
        print("BASE", cc, type(x).__name__, x, flush=True)


def sonde(R):
    base(R, "sc"); P = R.Poli()
    for u in ("https://egov.sc/documents/Suppliers.pdf", "https://www.gazette.sc/", "https://www.gazette.sc/gazettes", "https://www.gazette.sc/sites/default/files/2025-12/Gazette%20No%2089%20-%2029th%20December%202025.pdf",
              "https://www.gazette.sc/sites/default/files/2026-04/Gazette%20No%2028%20-%2013th%20April%202026.pdf", "https://fsaseychelles.sc/regulated-entities", "https://fsaseychelles.sc/", "https://www.sla.gov.sc/", "https://www.gov.sc/Business/Licenses.aspx",
              "https://tourism.gov.sc/", "https://www.cbs.sc/", "https://www.scci.sc/", "https://www.investinseychelles.com/", "https://www.registrargeneral.gov.sc/", "https://www.pou.gov.sc/", "https://src.gov.sc/",
              "https://src.gov.sc/wp-json/wp/v2/media?search=list&per_page=50&_fields=source_url,date", "https://tourism.gov.sc/wp-json/wp/v2/media?search=list&per_page=50&_fields=source_url,date"):
        t = voir(P, R, u)
        if t and "Gazette%20No" in u:
            for m in list(re.finditer(r"(?i)struck off|strike off|companies act|dissol", t))[:8]:
                print("   @", re.sub(r"[ \t]+", " ", t[max(0, m.start() - 200):m.start() + 500]), flush=True)
