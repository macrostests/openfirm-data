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
    import io
    P = R.Poli(); D = {}
    for p in range(1, 5):
        try:
            t = P.lire(f"https://tourism.gov.sc/?post_type=ova_doc&paged={p}")[2].decode("utf-8", "replace")
            for h, x in re.findall(r"(?is)<a\b[^>]*href=[\"']([^\"']*ova_doc=[^\"'&]+)[\"'][^>]*>(.*?)</a>", t):
                D.setdefault(H.unescape(h), "")
        except Exception as z:
            print(p, z)
    print(len(D), [d.split("=")[-1] for d in D], flush=True); F = {}
    for h in D:
        if re.search(r"(?i)minimum|polic|master|sop|study|vacan", h):
            continue
        t = P.lire(h)[2].decode("utf-8", "replace")
        for f in re.findall(r"href=[\"']([^\"']+wp-content/uploads/[^\"']+\.(?:xlsx?|csv|pdf))", t):
            F[f.replace(":443", "")] = h.split("=")[-1]
    for f, h in F.items():
        print("FICHIER", h[:60], f, flush=True)
    for f in F:
        if re.search(r"(?i)xls|csv|DOP|director", f):
            try:
                b = P.lire(f)[2]
                if b[:4] == b"%PDF":
                    voir(P, R, f); continue
                for n, d in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str).items():
                    print("XLS", f.split("/")[-1], n, d.shape, flush=True)
                    for r in d.head(4).fillna("").values.tolist():
                        print("   ", [q[:40] for q in r][:14], flush=True)
            except Exception as z:
                print("ERR", f[-60:], type(z).__name__, str(z)[:200], flush=True)
    for h in ("capital-markets", "fiduciary", "international-trade-zone", "insurance", "collective-investment-scheme", "gambling", "hire-purchase-and-credit-sales"):
        t = P.lire("https://fsaseychelles.sc/regulated-entities/" + h)[2].decode("utf-8", "replace")
        q = re.split(r'<div class="tab-pane tab-pane[^"]*" id="tab-', t)[1:]; print(h, [(z.split('"')[0], len(re.findall(r"<h5>(.*?)</h5>", z, re.S))) for z in q], flush=True)
    t = P.lire("https://fsaseychelles.sc/regulated-entities/collective-investment-scheme")[2].decode("utf-8", "replace"); print(re.findall(r"(?s)<spanbdl>\s*\S.*?</spanbdl>", t)[:30], flush=True)
    for h in ("terms-conditions", "disclaimer"):
        t = P.lire("https://fsaseychelles.sc/" + h)[2].decode("utf-8", "replace"); i = t.find('id="sp-main-body"'); print("COND", h, net(re.sub(r"(?is)<(script|style).*?</\1>", " ", "<" + t[i:]))[:3500], flush=True)
    voir(P, R, "https://fsaseychelles.sc/vasp/licensed-vasps", n=5)
