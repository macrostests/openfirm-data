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
    P = R.Poli()
    t = voir(P, R, "https://www.tourism.gov.mv/en/registered/facilities", n=1, mots="nope")
    for p in ("facilities", "travel_agencies", "dive_centers"):
        t = voir(P, R, "https://www.tourism.gov.mv/en/registered/" + p, n=1, mots=r"csv|xls")
        m = re.search(r"href=[\"']([^\"']+\.csv)", t or "")
        if m:
            u = urllib.parse.urljoin("https://www.tourism.gov.mv/", H.unescape(m.group(1)))
            try:
                c, e, b = P.lire(u); x = b.decode("utf-8", "replace"); print("CSV", c, len(b), x.count("\n"), "\n" + x[:900], flush=True)
            except Exception as z:
                print("CSV", type(z).__name__, z, flush=True)
    voir(P, R, "https://www.tourism.gov.mv/en/page/privacy_policy", n=40, mots="nope")
    t = voir(P, R, "https://trade.gov.mv/registrars-gazette-dv/", mots=r"uploads|gazette", liens=80)
    voir(P, R, "https://trade.gov.mv/downloads-dv/", mots=r"uploads", liens=150)
    for q in ("gazette", "dissol", "compan", "strike", "agent", "licen", "contractor", "exporter"):
        try:
            c, e, b = P.lire(f"https://trade.gov.mv/wp-json/wp/v2/media?search={q}&per_page=100&_fields=source_url"); print(q, c, e.get("X-WP-Total"), [x["source_url"].split("uploads/")[-1] for x in __import__("json").loads(b) if re.search(r"(?i)pdf|xls|csv", x["source_url"])][:60], flush=True)
        except Exception as z:
            print(q, type(z).__name__, z, flush=True)
    for u in ("https://trade.gov.mv/wp-content/uploads/Maavadi-List-updated-December-2026.pdf", "https://trade.gov.mv/wp-content/uploads/Boat-Yard-List-December-2026.pdf"):
        voir(P, R, u)
    t = voir(P, R, "https://www.customs.gov.mv/", n=1, mots="nope") or ""
    i = t.find('companySearch"'); print("CUSTOMS", t[i - 200:i + 2500] if i > 0 else "", [x[:300] for x in re.findall(r".*(?i:companysearch|searchcompany).*", t)][:10], flush=True)
    voir(P, R, "https://www.customs.gov.mv/Business/Brokers/b-broker-list")
    t = voir(P, R, "https://gazette.gov.mv/iulaan/213950", n=1) or ""
    L = re.findall(r"(?is)<tr\b.*?</tr>", t); print("GAZ", len(L), [net(x)[:150] for x in L[:5]], len(set(re.findall(r"\b[A-Z]{1,3}-\d{2,6}/\d{4}", t))), __import__("collections").Counter(x.split("-")[0] for x in re.findall(r"\b[A-Z]{1,3}-\d{2,6}/\d{4}", t)), flush=True)
    voir(P, R, "https://storage.googleapis.com/gazette.gov.mv/docs/iulaan/103168.pdf")
    voir(P, R, "https://gazette.gov.mv/iulaan/328546", n=30)
    voir(P, R, "https://gazette.gov.mv/iulaan?type=&job-category=&office=MIRA&q=Non+Payers", n=40)
