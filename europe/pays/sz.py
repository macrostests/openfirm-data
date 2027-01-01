"""Eswatini : listes officielles publiées."""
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


def _champs(h):
    return {n: H.unescape(v) for n, v in re.findall(r"""(?is)<input[^>]*type="hidden"[^>]*name="([^"]+)"[^>]*value="([^"]*)\"""", h)}


U = "https://online.gov.sz/e-companysearch.aspx"


def _cherche(P, q, h):
    d = _champs(h); d.update({"ctl00$MainContent$txtreserve": q, "ctl00$MainContent$Button1": re.search(r"""(?is)name="ctl00\$MainContent\$Button1"[^>]*value="([^"]*)""", h).group(1)})
    c, e, b = P.lire(U, data=urllib.parse.urlencode(d).encode(), entetes={"Content-Type": "application/x-www-form-urlencoded", "Referer": U}, timeout=600)
    if c != 200:
        raise RuntimeError(f"HTTP {c}, {len(b)} octets")
    f = lambda k: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", k))).strip(); x = b.decode("utf-8", "replace")
    L = [[f(k) for k in re.findall(r"(?is)<t[dh].*?</t[dh]>", t)] for t in re.findall(r"(?is)<tr(?:(?!<tr).)*?</tr>", x)]
    return [l for l in L if len(l) == 3 and re.fullmatch(r"(?:\d+/\d+/\d{4})?", l[2]) and l[1]], len(b)


def sonde(R):
    P = R.Poli(); f = lambda k: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", k))).strip()
    try:
        c, e, b = P.lire(U); h = b.decode("utf-8", "replace"); V = {}
        for q in ("zu", "qh", "trading", "investments", "limited", "associat", "co-op", "pty"):
            try:
                L, n = _cherche(P, q, h)
            except R.Refus:
                raise
            except Exception as x:
                print("==", q, type(x).__name__, str(x)[:150]); continue
            a = len(V)
            for l in L:
                V[tuple(l)] = 1
            d = R.pd.DataFrame(L, columns=["n", "s", "d"]); print("==", q, n, "octets", len(d), "lignes, nouvelles", len(V) - a, "statuts", d["s"].value_counts().head(25).to_dict(), "années", d["d"].str[-4:].value_counts().sort_index().to_dict()); print(d[d["d"].str[-4:] == d["d"].str[-4:].max()].tail(3).values.tolist(), d["d"].head(2).tolist())
        d = R.pd.DataFrame(list(V), columns=["n", "s", "d"]); print("TOTAL", len(d), "noms", d["n"].nunique(), d["s"].value_counts().to_dict(), "sans date", (d["d"] == "").sum()); print(d.groupby("s").sample(3, replace=True, random_state=1).values.tolist())
        g = d[~d["n"].str.contains(r"(?i)limited|ltd", regex=True)]; print("sans limited", len(g), g.sample(min(25, len(g)), random_state=2).values.tolist())
        t = R.pd.to_datetime(d["d"], format="%m/%d/%Y", errors="coerce"); print("plus récente", t.max(), "plus ancienne", t.min(), "non lues", (t.isna() & (d["d"] != "")).sum())
    except Exception as x:
        print("registre", type(x).__name__, str(x)[:200])
    for u in ("https://www.fsra.co.sz/credit-savings-institutions-licensed/list.php?ldsbhgy=Credit+Providers", "https://www.fsra.co.sz/insurance-licensed/list.php?ldsbhgy=Insurance+Brokers"):
        try:
            c, e, b = P.lire(u); h = b.decode("utf-8", "replace"); k = [m.start() for m in re.finditer(r"(?i)(?:limited|ltd|pty)", h)]; print("==", u, len(k)); print(re.sub(r"\s+", " ", h[k[len(k) // 2] - 900:k[len(k) // 2] + 900]) if k else h[30000:31500])
        except Exception as x:
            print("==", u, type(x).__name__, str(x)[:110])
