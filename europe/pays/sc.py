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
    P = R.Poli()
    for u in ("https://fsaseychelles.sc/terms-conditions", "https://fsaseychelles.sc/disclaimer"):
        try:
            t = P.lire(u)[2].decode("utf-8", "replace"); t = net(re.sub(r"(?is)<(script|style).*?</\1>", " ", t)); i = t.rfind("Report Suspected"); print("COND", u, t[i:i + 6000], flush=True)
        except Exception as z:
            print(z)
    t = voir(P, R, "https://ibcsearch.fsaseychelles.sc/", n=40, mots=".", liens=40) or ""
    print("IBC", re.findall(r"(?is)<form.*?</form>", t)[:3], re.findall(r"(?is)<script[^>]*>", t)[:20], t[-3500:], flush=True)
    for h in ("capital-markets", "fiduciary", "international-trade-zone"):
        t = P.lire("https://fsaseychelles.sc/regulated-entities/" + h)[2].decode("utf-8", "replace"); i = t.find("fsa-dt-select"); print("FSA", h, t[i - 1500:i + 5000], flush=True)
    t = P.lire("https://www.pou.gov.sc/tenders/awarded")[2].decode("utf-8", "replace"); t2 = re.sub(r"(?is)<(script|style).*?</\1>", " ", t); i = t2.find("<h1"); print("POU", net(t2)[-2000:], flush=True)
    voir(P, R, "https://tourism.gov.sc/?ova_doc=safe-certified-tour-operators-and-travel-agencies", n=30)
    voir(P, R, "https://tourism.gov.sc/?post_type=ova_doc&paged=2", mots="ova_doc=", liens=60, n=1)
    voir(P, R, "https://tourism.gov.sc/?post_type=ova_doc&paged=3", mots="ova_doc=", liens=60, n=1)
