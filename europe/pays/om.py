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


def sonde(R):
    P = R.Poli()
    U = "https://ems.madayn.om/newDir/directory.aspx"
    try:
        c, e, b = P.lire(U); t = b.decode("utf8", "replace"); i = t.find("RadGrid_tenants"); print("GRILLE", re.findall(r'(?i)"?\\?"DataField\\?"\s*:\s*\\?"(\w+)', t)[:60])
        for k in ("Button_Export", "RadGrid_tenants_ctl00_ctl03_ctl01_PageSize", "rgInfoPart", "rgHeader"):
            j = t.find(k); print("==", k, re.sub(r"\s+", " ", t[max(0, j - 200):j + 900]))
        j = t.find("rgRow"); print("== ligne", re.sub(r"\s+", " ", t[j:j + 3000]))
        d = champs(t); print("champs", {k: len(v) for k, v in d.items()})
        for bouton in ("ctl00$MainContent$Button_Export_Excel", "ctl00$MainContent$Button_Export"):
            m = re.search(r"(?is)<[^>]*name=\"" + re.escape(bouton) + r"\"[^>]*>", t); print("bouton", m.group(0) if m else None)
            q = dict(d); q.update({bouton: "Export", bouton + ".x": "5", bouton + ".y": "5"} if m and 'image' in m.group(0) else {bouton: (re.search(r'value="([^"]*)"', m.group(0)) or [0, ""])[1] if m else ""})
            c, e, b = P.lire(U, data=urllib.parse.urlencode(q).encode(), entetes={"Content-Type": "application/x-www-form-urlencoded", "Referer": U}, timeout=240)
            print("EXPORT", bouton, c, len(b), e.get("Content-Type"), e.get("Content-Disposition"), b[:1500])
    except Exception as x:
        print("MAD", type(x).__name__, x)
    for u in ["https://ems.madayn.om/newDir/ProvidersDir.aspx", "https://ems.madayn.om/newDir/TenantDetails.aspx?lang=&tid=20"]:
        try:
            c, e, b = P.lire(u); t = b.decode("utf8", "replace"); print("@@", u, c, len(b), re.findall(r'(?i)\\?"DataField\\?"\s*:\s*\\?"(\w+)', t)[:60]); print(re.sub(r"\s+", " ", re.sub(r"(?is)<script.*?</script>|<style.*?</style>|<li.*?</li>|<[^>]+>", " ", t))[:900]); print(re.findall(r'id="([^"]*(?:Label|lbl|TextBox)[^"]*)"', t)[:60])
        except Exception as x:
            print("@@", u, type(x).__name__, x)
    for u in ["https://opendata.madayn.om/dataset", "https://opendata.mol.gov.om/dataset.aspx"]:
        voir(R, P, [u], motif=".", n=90)
    # Conseil des marchés : bouton public de la page d'accueil, dans un navigateur ordinaire ; arrêt si la page de refus revient
    T = "https://etendering.tenderboard.gov.om/product/publicDash"
    try:
        if not R.permis(T) or not R.permis("https://etendering.tenderboard.gov.om/product/ReportAction"):
            print("TB robots non"); return
        p, n, g = R._chrome(); g.goto(T, wait_until="domcontentloaded", timeout=90000); g.wait_for_timeout(6000)
        L = g.evaluate("()=>[...document.querySelectorAll('a,button,li,div[onclick]')].filter(x=>/getRegVendors|getCompletedTenders|getCanceledTenders/.test((x.getAttribute('onclick')||'')+(x.getAttribute('href')||''))).map(x=>[x.innerText.trim().slice(0,80),x.getAttribute('onclick')||x.getAttribute('href'),x.offsetParent!==null,(x.parentElement||{}).innerText||''].map(String).map(s=>s.slice(0,160)))")
        print("TB boutons", L)
        print("TB void", g.evaluate("()=>[...document.querySelectorAll('a')].filter(x=>/void|#/.test(x.getAttribute('href')||'')&&!/getNit|showPart/.test(x.getAttribute('onclick')||'')).map(x=>x.outerHTML.slice(0,260)).filter(s=>/تسجيل|ompan|طرح|منته|ender/.test(s)).slice(0,40)"))
        n.close(); p.stop()
    except Exception as x:
        print("TB", type(x).__name__, str(x)[:400])
