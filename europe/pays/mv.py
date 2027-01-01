"""Maldives : listes officielles de sociétés et d'établissements (tourisme, investisseurs étrangers, commerce). Le portail du registre (business.egov.mv) refuse les robots : non lu."""
import html as H, re, subprocess, urllib.parse


def textes(b, n="/tmp/mv_s.pdf"):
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
    import json
    P = R.Poli(); U = {}
    for q in ("compan", "dissol", "inactive", "registrar", "deregist", "sole", "partnership", "cooperative", "business", "trademark"):
        for u in ("https://trade.gov.mv/wp-json/wp/v2/media?search=" + q + "&per_page=100&_fields=source_url,date,title",):
            try:
                c, e, b = P.lire(u)
                for x in json.loads(b):
                    if re.search(r"(?i)\.(pdf|xlsx?|csv)$", x["source_url"]):
                        U[x["source_url"]] = x["date"][:10]
            except Exception as z:
                print(q, type(z).__name__, z, flush=True)
    for u, d in sorted(U.items()):
        print(d, u.split("uploads/")[-1], flush=True)
    for u in sorted(U):
        if re.search(r"(?i)(dissolved-compan|inactive|list-)", u) and not re.search(r"(?i)closed|registration-form", u):
            t = voir(P, R, u, n=12)
            if t:
                print("   numéros", len(set(re.findall(r"\b[A-Z]{1,4}-?\d{2,6}/\d{4}", t))), __import__("collections").Counter(re.match("[A-Z]+", x).group() for x in re.findall(r"\b[A-Z]{1,4}-?\d{2,6}/\d{4}", t)), flush=True)
    for v in ("registrars-gazette-dv", "en/registrars-gazette"):
        t = voir(P, R, f"https://trade.gov.mv/{v}/", n=1, mots=r"nope") or ""
        print(len(t), sorted(set(re.findall(r"https?:[^\s\"'<>]*?(?:\.pdf|\.xlsx?|\.csv|sheets|drive\.google)[^\s\"'<>]*", t.replace("\\/", "/"))))[:120], flush=True)
        i = t.find("<main"); print(net(re.sub(r"(?is)<(script|style).*?</\1>", " ", t))[-2500:], flush=True)
    c, e, b = P.lire("https://trade.gov.mv/wp-json/wp/v2/types"); print(list(json.loads(b)), flush=True)
