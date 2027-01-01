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
    t = voir(P, R, "https://fsaseychelles.sc/regulated-entities", n=1, mots=r"(?i)regulated|struck|ibc|terms|disclaim|privacy", liens=80) or ""
    L = sorted(set(re.findall(r"href=[\"']([^\"'#]*(?:regulated-entities/|struck)[^\"'#]*)", t))); print(L, flush=True)
    for h in L[:30]:
        u = urllib.parse.urljoin("https://fsaseychelles.sc/", h); x = voir(P, R, u, n=3, mots=r"(?i)page=|start=|limit|export|csv|xls") or ""
        T = re.findall(r"(?is)<tr\b.*?</tr>", x); print("   TR", len(T), [net(q)[:200] for q in T[:3]], "FORM", re.findall(r"(?is)<form[^>]*>", x)[:4], re.findall(r"(?is)<(?:input|select)[^>]*>", x)[:12], flush=True)
    for h in ("terms-of-use", "disclaimer", "terms-and-conditions", "privacy-policy"):
        voir(P, R, "https://fsaseychelles.sc/" + h, n=60, mots="nope")
    t = voir(P, R, "https://www.pou.gov.sc/", n=1, mots=r"(?i)award|vendor|stat|archiv", liens=40) or ""
    for h in sorted(set(re.findall(r"href=[\"']([^\"'#]*(?i:award|vendor)[^\"'#]*)", t)))[:6]:
        voir(P, R, urllib.parse.urljoin("https://www.pou.gov.sc/", h), n=25, mots=r"(?i)award|pdf|xls|page", liens=40)
    for u in ("https://www.egov.sc/", "https://www.nbs.gov.sc/", "https://www.seylii.org/gazettes/", "https://seylii.org/gazettes/2025", "https://tourism.gov.sc/?post_type=ova_doc", "https://www.employment.gov.sc/", "https://www.health.gov.sc/", "https://www.puc.sc/"):
        voir(P, R, u, n=8)
