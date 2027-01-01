"""Oman : recherche d'une liste officielle ou libre d'entreprises."""
import html as H, json, re, urllib.parse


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
    d = {}
    for m in re.findall(r"(?is)<input\b[^>]*>", t):
        a = dict((k.lower(), H.unescape(v)) for k, v in re.findall(r"""([\w$-]+)=["']([^"']*)["']""", m))
        if a.get("name") and a.get("type", "text").lower() in ("hidden", "text"):
            d[a["name"]] = a.get("value", "")
    return d


TB = "https://etendering.tenderboard.gov.om/product/publicDash"


def texte(h):
    return re.sub(r"\s+", " ", re.sub(r"(?is)<script.*?</script>|<style.*?</style>|<option.*?</option>|<[^>]+>", " ", h)).strip()


def lignes_tb(t):   # (identifiant interne, nom, numéros, catégories, échéances, type) ; ni adresse, ni téléphone, ni télécopie
    L = []
    for r in re.findall(r'(?is)<tr class="(?:odd|even)[^"]*">(.*?)</tr>', t):
        k = re.search(r"getProcActivities\('(\w+)'\)", r); r = re.sub(r"(?s)<!--.*?-->", "", r)
        c = [[H.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", y))).strip() for y in re.split(r"(?i)<br\s*/?>", x)] for x in re.findall(r"(?is)<td\b[^>]*>(.*?)</td>", r)]
        if k and len(c) >= 9:
            L.append((k.group(1), " ".join(c[1]), " ".join(c[2]), [x for x in c[6] if x], [x for x in c[7] if x], " ".join(c[8]).strip()))
    return L


class Navigateur:   # liste « Sociétés inscrites », ouverte par le bouton public de l'accueil ; une page par seconde au plus ; arrêt à la première page de refus
    def __init__(self, R, langue):
        assert all(R.permis("https://etendering.tenderboard.gov.om/product/" + x) for x in ("publicDash", "ReportAction")), "robots.txt"
        self.R = R; self.p, self.n, self.g = R._chrome(); g = self.g; g.set_default_timeout(90000)
        g.goto(TB, wait_until="domcontentloaded"); g.wait_for_timeout(3000)
        if langue == "LTR":
            with g.expect_navigation(wait_until="domcontentloaded"):
                g.evaluate("()=>{switchLangauge('LTR')}")
            g.wait_for_timeout(3000)
        with g.expect_navigation(wait_until="domcontentloaded"):
            g.locator("[onclick*='getRegVendors']").first.click()
        self.controle()

    def controle(self):
        t = self.g.content()
        if "Security Page" in t or re.search(r"(?i)captcha|request rejected|access denied", t) or "getProcActivities" not in t:
            raise RuntimeError(f"page inattendue, {len(t)} signes : arrêt")
        self.t = t

    def page(self, k):
        self.g.wait_for_timeout(1100)
        with self.g.expect_navigation(wait_until="domcontentloaded") as r:
            self.g.evaluate("(k)=>{ShowPage(k)}", k)
        if r.value and r.value.status != 200:
            raise RuntimeError(f"HTTP {r.value.status} : arrêt")
        self.controle(); return lignes_tb(self.t)

    def fin(self):
        self.n.close(); self.p.stop()


def sonde(R):
    import time, collections
    for langue in ("RTL", "LTR"):
        try:
            N = Navigateur(R, langue); t = N.t; L = lignes_tb(t); print("TB", langue, len(L), L[1:3], L[-3:])
            i = t.find("ShowPage(2)"); print("pagination", re.sub(r"\s+", " ", t[i - 900:i + 1500])); print("pages", re.findall(r"ShowPage\((\d+)\)", t)); j = t.find("function ShowPage"); print(re.sub(r"\s+", " ", t[j:j + 2200]))
            for k in (2, 100, 300, 500):
                h = time.time(); M = N.page(k); print("page", k, round(time.time() - h, 1), "s", len(M), M[0][0] if M else None, collections.Counter(m[5] for m in M), collections.Counter((m[5][:12], R.masque(m[2])) for m in M).most_common(8)); print(M[:2])
            N.fin()
        except Exception as x:
            print("TB", langue, type(x).__name__, str(x)[:300])
    P = R.Poli(); U = "https://ems.madayn.om/newDir/directory.aspx"
    try:
        c, e, b = P.lire(U); t = b.decode("utf8", "replace"); G = "ctl00$MainContent$RadGrid_tenants"; k = t.find("PageSizeComboBox_DropDown"); print("tailles", texte(t[k - 20:k + 900])[:200])
        for a in ("PageSize;50", "Page;2"):
            q = champs(t); q.update({"__EVENTTARGET": G, "__EVENTARGUMENT": f"FireCommand:{G}$ctl00;{a}"})
            c, e, b = P.lire(U, data=urllib.parse.urlencode(q).encode(), entetes={"Content-Type": "application/x-www-form-urlencoded", "Referer": U}, timeout=240); t = b.decode("utf8", "replace")
            r = re.findall(r'(?is)<tr class="rg(?:Alt)?Row"(.*?)</tr>', t); print("MAD", a, c, len(b), len(r), re.findall(r"rgInfoPart.*?</div>", t, re.S)[:1], [texte(z)[:120] for z in r[:2]])
    except Exception as x:
        print("MAD", type(x).__name__, x)
    for u in ("https://fsa.gov.om/Home/AuthorizedAndAccredited?companyType=1", "https://www.msx.om/companies.aspx"):
        try:
            c, e, b = P.lire(u); t = b.decode("utf8", "replace"); print("@@", u, c, len(b))
            for m in re.finditer(r"(?i)\$\.(?:ajax|get|post|getJSON)|fetch\(", t):
                print("  ", re.sub(r"\s+", " ", t[max(0, m.start() - 150):m.start() + 420]))
            i = t.find("CompaniesTypesList"); print("  LISTE", re.sub(r"\s+", " ", t[i - 300:i + 3500]) if i > 0 else "")
        except Exception as x:
            print("@@", u, type(x).__name__, x)
