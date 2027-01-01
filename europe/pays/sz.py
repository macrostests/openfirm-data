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


def sonde(R):
    P = R.Poli(); f = lambda k: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", k))).strip()
    U = "https://online.gov.sz/e-companysearch.aspx"
    try:
        c, e, b = P.lire("https://online.gov.sz/"); print("accueil", f(re.sub(r"(?is)<(script|style).*?</\\1>", " ", b.decode("utf-8", "replace")))[:900])
        c, e, b = P.lire(U); h = b.decode("utf-8", "replace")
        for q in ("trading", "zu"):
            d = _champs(h); d.update({"ctl00$MainContent$txtreserve": q, "ctl00$MainContent$Button1": re.search(r"""(?is)name="ctl00\$MainContent\$Button1"[^>]*value="([^"]*)""", h).group(1)})
            c, e, b = P.lire(U, data=urllib.parse.urlencode(d).encode(), entetes={"Content-Type": "application/x-www-form-urlencoded", "Referer": U}); h = b.decode("utf-8", "replace")
            T = re.findall(r"(?is)<tr.*?</tr>", h); print("== recherche", q, c, len(b), "tr", len(T), "pages", len(re.findall(r"Page\$", h)), "captcha" if "aptcha" in h else "")
            for t in T[:16] + T[-3:]:
                print("   ", [f(k)[:60] for k in re.findall(r"(?is)<t[dh].*?</t[dh]>", t)][:8])
            print("   ", f(re.sub(r"(?is)<(script|style).*?</\\1>", " ", h))[:700])
    except Exception as x:
        print("registre", type(x).__name__, str(x)[:200])
    for u, d in (("https://esppra.co.sz/api/suspendedSupplier_list.php", None), ("https://esppra.co.sz/api/get_intentions.php", None), ("https://esppra.co.sz/documents/intentions/entity-34/ita_20261224_153513_ebc5eb496a9bd9f7b6ec7132.pdf", None),
                 ("https://esppra.co.sz/documents/intentions/entity-29/ita_20261214_125850_7a4ab57b2e9fcdbc3209f682.pdf", None), ("https://esccom.org.sz/wp-content/uploads/2026/02/LIST_OF_ALL_ESCCOM_LICENSEES.pdf", None),
                 ("https://www.fsra.co.sz/credit-savings-institutions-licensed/list.php?ldsbhgy=Credit+Providers", None), ("https://www.fsra.co.sz/insurance-licensed/list.php?ldsbhgy=Insurance+Brokers", None), ("https://esppra.co.sz/award_intention.php", None), ("https://esppra.co.sz/", None)):
        try:
            c, e, b = P.lire(u)
            if b[:4] == b"%PDF":
                t = [l for l in _pdf(b).split("\n") if l.strip()]; print("== PDF", u, len(b), len(t)); print("\n".join("    " + l[:170] for l in t[:45])); continue
            h = b.decode("utf-8", "replace"); print("==", u, c, len(b)); x = re.sub(r"(?is)<(script|style|nav|header|footer)[ >].*?</\\1>", " ", h)
            if "award_intention" in u:
                for m in re.finditer(r"get_intentions", h):
                    print(h[max(0, m.start() - 900):m.start() + 900])
            elif "fsra" in u:
                x = f(x); k = x.find("Licensed Entities"); print("   ", x[k:k + 1500])
            else:
                print("   ", x[:1200] if "api/" in u else f(x)[:1500])
        except Exception as x:
            print("==", u, type(x).__name__, str(x)[:110])
