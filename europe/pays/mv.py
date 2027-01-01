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
    base(R, "mv"); P = R.Poli()
    t = voir(P, R, "https://www.tourism.gov.mv/en/registered/facilities", liens=60)
    i = (t or "").find("<table"); print("TABLE", (t or "")[i:i + 2500] if i > 0 else "aucune")
    for u in ("https://trade.gov.mv/wp-content/uploads/FI-Registry-September-2025-1.pdf", "https://finance.gov.mv/debarred-list", "https://mira.gov.mv/",
              "https://mira.gov.mv/extended/NonCompliers?act=7", "https://trade.gov.mv/", "https://trade.gov.mv/wp-json/wp/v2/media?search=registry&per_page=50&_fields=source_url,date",
              "https://trade.gov.mv/wp-json/wp/v2/media?search=list&per_page=50&_fields=source_url,date", "https://gazette.gov.mv/iulaan/213950", "https://gazette.gov.mv/robots.txt",
              "https://myoffice.moe.gov.mv/robots.txt", "https://cmda.gov.mv/", "https://www.mma.gov.mv/", "https://www.caa.gov.mv/", "https://data.gov.mv/", "https://www.customs.gov.mv/"):
        voir(P, R, u)
