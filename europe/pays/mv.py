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
    import io, json
    P = R.Poli(); T = "https://www.tourism.gov.mv/"; masq = lambda q: str(q)[:60].replace("\n", " / ")
    for p in ("facilities", "travel_agencies", "dive_centers"):
        t = P.lire(T + "en/registered/" + p)[2].decode("utf-8", "replace"); u = H.unescape(re.search(r"href=[\"']([^\"']+\.xlsx)", t).group(1)); b = P.lire(urllib.parse.urljoin(T, u))[2]; print(p, len(b), b[:4], flush=True)
        try:
            d = R.pd.read_excel(io.BytesIO(b), dtype=str)
        except Exception as z:
            print("XLSX", type(z).__name__, z, flush=True); continue
        print(len(d), {str(c): (int(d[c].notna().sum()), d[c].nunique()) for c in d.columns}, flush=True)
        if "Facility Type" in d: print(d["Facility Type"].value_counts().to_dict(), flush=True)
        for c in ("Operator", "Owner/Lesse", "Management", "Company", "Owner"):
            if c in d:
                p1 = d[c].fillna("").str.split("\n").str[0].str.strip(); l = p1.str.contains(r"(?i)\b(?:ltd|limited|llp)\b"); print(c, int((p1 != "").sum()), "Ltd", int(l.sum()), "distinctes", p1[l].nunique(), "SP", int(p1.str.contains(r"\bSP\b").sum()), [masq(q) for q in p1[~l & (p1 != "")].head(12)], flush=True)
    for q in ("liquidation", "liquidation of", "dissol"):
        for n in (1, 2, 3):
            try:
                c, e, b = P.lire(f"https://trade.gov.mv/wp-json/wp/v2/posts?search={urllib.parse.quote(q)}&per_page=100&page={n}&_fields=link,date,title,content"); J = json.loads(b)
                if not isinstance(J, list): break
                print(q, n, c, e.get("X-WP-Total"), len(J), [(x["date"][:10], H.unescape(x["title"]["rendered"])[:70], re.findall(r"C-?\s?\d{3,4}/?\d{4}", net(x["content"]["rendered"]))[:3]) for x in J if "iquidation" in x["title"]["rendered"]][:60], flush=True)
                if len(J) < 100: break
            except Exception as z:
                print(q, n, type(z).__name__, z, flush=True); break
    for u in ("https://trade.gov.mv/en/28161/", "https://trade.gov.mv/en/28172/"):
        t = P.lire(u)[2].decode("utf-8", "replace"); print(u, re.findall(r"[^\"' ]+\.pdf", t)[:5], re.findall(r"C-?\s?\d{3,4}/?\d{4}", net(t))[:40], flush=True)
    for u in ("https://finance.gov.mv/awarded-projects", "https://www.construction.gov.mv/", "https://construction.gov.mv/", "https://www.gov.mv/en/files", "https://health.gov.mv/", "https://mfda.gov.mv/", "https://www.fishagri.gov.mv/", "https://www.moe.gov.mv/", "https://labour.gov.mv/", "https://cam.gov.mv/", "https://www.mma.gov.mv/files/financialstability/Insurance%20Agents.pdf"):
        voir(P, R, u, n=8, mots=r"(?i)contractor|award|licen[cs]ed|registered|regist|list|agenc", liens=25)
