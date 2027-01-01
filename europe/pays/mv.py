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
    P = R.Poli()
    t = voir(P, R, "https://trade.gov.mv/en/registrars-gazette/", n=1, mots="nope") or ""
    x = net(re.sub(r"(?is)<(script|style).*?</\1>", " ", t)); i = x.find("Registrar’s Gazette Trade"); print(x[len(x) // 3:len(x) // 3 + 2500], flush=True)
    for m in list(re.finditer(r"(?i)dissol|inactive|struck", t))[:12]:
        print("   @", t[max(0, m.start() - 200):m.start() + 250].replace("\n", " "), flush=True)
    print(sorted(set(h for h in re.findall(r"href=[\"']([^\"']+)", t) if "trade.gov.mv" in h and not re.search(r"wp-includes|themes|plugins|\.css|\.js", h)))[:150], flush=True)
    for q in ("dissolved", "inactive companies", "registrar gazette", "246"):
        for ty in ("posts", "pages"):
            try:
                c, e, b = P.lire(f"https://trade.gov.mv/wp-json/wp/v2/{ty}?search={urllib.parse.quote(q)}&per_page=30&_fields=link,date,title,content")
                for p in json.loads(b):
                    print(q, ty, p["date"][:10], p["link"][-90:], "|", p["title"]["rendered"][:120], "|", re.findall(r"https?://[^\"' <>]+?\.(?:pdf|xlsx?)", p["content"]["rendered"])[:6], "|", net(p["content"]["rendered"])[:200], flush=True)
            except Exception as z:
                print(q, ty, type(z).__name__, z, flush=True)
    for u in ("https://trade.gov.mv/wp-content/uploads/List-of-Inactive-Companies.pdf", "https://trade.gov.mv/wp-content/uploads/list-dissolved-companies-by-roc.pdf"):
        t = textes(P.lire(u)[2]); K = __import__("collections").Counter()
        for l in t.splitlines():
            if l.strip():
                K[re.sub(r"\s+", " ", re.sub(r"9+", "9", re.sub(r"\d", "9", re.sub(r"(?i)(\d+\s+[A-Z]{1,3}[-\s]?[\d/]+)\s.*", r"\1 …", l.strip()))))[:60]] += 1
        print(u[-40:], K.most_common(25), flush=True); print([l for l in t.splitlines() if l.strip() and not re.match(r"\s*\d+\s+C-?\d{4}/?\d{4}\s", l)][:40], t[-700:], flush=True)
        print(__import__("collections").Counter(re.split(r"\s{2,}", l.strip())[-1][:60] for l in t.splitlines() if l.strip()).most_common(12), flush=True)
    for u in ("212-20062019-winding-up-of-companies", "233-11072019-winding-up-of-companies", "101-br-1-2019-337-winding-up-companies-by-roc", "iul-101-br-1-2019-314-winding-up-of-companies", "iul-101-br-1-2019-352-winding-up-companies"):
        voir(P, R, f"https://trade.gov.mv/wp-content/uploads/{u}.pdf", n=8)
    t = textes(P.lire("https://trade.gov.mv/wp-content/uploads/FI-Registry-September-2025-1.pdf")[2]); print(t[9000:13000], flush=True)
    voir(P, R, "https://www.customs.gov.mv/d/Customs%20Broker%20List%20-%20Active.pdf", n=8)
    for a in ("x",):
        t = P.lire("https://www.tourism.gov.mv/en/registered/facilities")[2].decode("utf-8", "replace"); u = re.search(r"href=[\"']([^\"']+\.csv)", t).group(1); d = R.pd.read_csv(__import__("io").BytesIO(P.lire(urllib.parse.urljoin("https://www.tourism.gov.mv/", u))[2]), dtype=str)
        print(len(d), {c: (int(d[c].notna().sum()), d[c].nunique()) for c in d.columns}, d.iloc[:, 1].value_counts().to_dict(), flush=True)
        for c in ("Operator", "Owner/Lesse", "Management"):
            p = d[c].fillna("").str.split("\n").str[0].str.strip(); print(c, int((p != "").sum()), int(p.str.contains(r"(?i)\b(?:ltd|limited|llp|l\.l\.p)").sum()), int(p.str.contains(r"(?i)\bSP\b").sum()), p[p.str.contains(r"(?i)\b(?:ltd|limited|llp)")].nunique(), [q[:60] for q in p[~p.str.contains(r"(?i)\b(?:ltd|limited|llp)") & (p != "")].head(10)], flush=True)
