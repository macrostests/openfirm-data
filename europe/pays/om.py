"""Oman : recherche d'une liste officielle ou libre d'entreprises."""
import re, json, urllib.parse


def voir(R, P, urls, motif=r"(?i)compan|establish|supplier|vendor|contract|directory|licen|factor|member|list|data|شرك|مؤسس|منشآ|مصنع|دليل|سجل|موردي|مكاتب|بيانات|قائمة", n=45):
    for u in urls:
        try:
            c, e, b = P.lire(u, timeout=45)
        except R.Refus as x:
            print("REFUS", u, x); continue
        except Exception as x:
            print("ERREUR", u, type(x).__name__, str(x)[:120]); continue
        t = b.decode("utf8", "replace"); ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
        print("==", c, len(b), e.get("Content-Type"), u, "|", ti.group(1).strip()[:90] if ti else t[:150].replace("\n", " "))
        vus = set()
        for h, x in re.findall(r"""(?is)<a\b[^>]*href=["']([^"'#]+)["'][^>]*>(.*?)</a>""", t):
            x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x)).strip()[:70]
            if h not in vus and re.search(motif, h + " " + x) and len(vus) < n:
                vus.add(h); print("   ", urllib.parse.urljoin(u, h)[:170], "|", x)
        for s in re.findall(r"""(?is)<script[^>]+src=["']([^"']+)""", t)[:6] if not vus else []:
            print("    js", s[:150])


def champs(t):   # champs cachés et saisis d'un formulaire ASP.NET, comme le navigateur les renverrait
    import html as H
    d = {}
    for m in re.findall(r"(?is)<input\b[^>]*>", t):
        a = dict((k.lower(), H.unescape(v)) for k, v in re.findall(r"""([\w$-]+)=["']([^"']*)["']""", m))
        if a.get("name") and a.get("type", "text").lower() in ("hidden", "text"):
            d[a["name"]] = a.get("value", "")
    return d


TB = "https://etendering.tenderboard.gov.om/product/publicDash"


def texte(h):
    return re.sub(r"\s+", " ", re.sub(r"(?is)<script.*?</script>|<style.*?</style>|<option.*?</option>|<[^>]+>", " ", h)).strip()


def sonde(R):
    try:
        if not all(R.permis("https://etendering.tenderboard.gov.om/product/" + x) for x in ("publicDash", "ReportAction", "CompletedTendersForPublic")):
            print("TB robots non"); return
        p, n, g = R._chrome(); V = []; g.on("request", lambda r: r.resource_type in ("document", "xhr", "fetch") and V.append((r.method, r.url[:300], (r.post_data or "")[:900]))); g.on("response", lambda r: r.request.resource_type in ("document", "xhr", "fetch") and V.append((r.status, r.url[:120])))
        g.goto(TB, wait_until="domcontentloaded", timeout=90000); g.wait_for_timeout(5000)
        g.locator("[onclick*='getRegVendors']").first.click(); g.wait_for_load_state("domcontentloaded", timeout=120000); g.wait_for_timeout(5000)
        for tour in range(2):
            t = g.content(); print("PAGE", tour, g.url[:200], len(t), "tr", t.count("<tr")); print("REQ", V); V.clear()
            if "Security Page" in t or "captcha" in t.lower():
                print("arrêt : page de refus ou captcha", texte(t)[:300]); break
            if tour == 0:
                print("SELECT", [(a, len(re.findall("<option", b)), texte(re.sub("<option", "<x", b))[:300]) for a, b in re.findall(r"""(?is)<select[^>]*name=["']([^"']+)["'][^>]*>(.*?)</select>""", t)])
                print("TEXTE", texte(t)[:3000])
                for m in re.finditer(r"function\s+(\w+)\s*\(", t):
                    if re.search(r"(?i)page|next|search|vendor|detail|excel|export|url", m.group(1)):
                        print("FN", re.sub(r"\s+", " ", t[m.start():m.start() + 500]))
                for m in re.findall(r"(?is)<(?:a|input|button|img)\b[^>]*onclick=[^>]*>", t)[:60]:
                    print("CLIC", re.sub(r"\s+", " ", m)[:260])
            L = re.findall(r"(?is)<tr\b.*?</tr>", t); print("LIGNES", len(L)); [print("  ", re.sub(r"\s+", " ", x)[:1500]) for x in L[-6:-2]]
            s = g.locator("a:has-text('Next'), a:has-text('التالي'), a[onclick*='ext'], a[href*='ext'], a[title*='ext']"); print("suivants", s.count(), [s.nth(i).evaluate("x=>x.outerHTML.slice(0,300)") for i in range(min(4, s.count()))])
            break
        n.close(); p.stop()
    except Exception as x:
        print("TB", type(x).__name__, str(x)[:400])
    P = R.Poli(); U = "https://ems.madayn.om/newDir/directory.aspx"
    try:
        c, e, b = P.lire(U); q = champs(b.decode("utf8", "replace")); q["ctl00$MainContent$Button_Export_Excel"] = "Export To Excel"
        c, e, b = P.lire(U, data=urllib.parse.urlencode(q).encode(), entetes={"Content-Type": "application/x-www-form-urlencoded", "Referer": U}, timeout=240); open("/tmp/mad.xls", "wb").write(b)
        import subprocess, sys; subprocess.run([sys.executable, "-m", "pip", "install", "-q", "xlrd"], check=True)
        d = R.pd.read_excel("/tmp/mad.xls", header=None, dtype=str); print("MADXLS", d.shape); print(d.head(25).to_string(max_colwidth=40)); print("remplies", d.notna().sum().to_dict())
    except Exception as x:
        print("MAD", type(x).__name__, x)
