"""Arabie saoudite : le registre du commerce est fermé. Base réunie à partir de listes officielles publiques d'établissements."""
import re, html, json, time, urllib.parse


def texte(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", s)))).strip()


def voir(R, P, u, mots=r"xlsx?\b|csv|zip|api|licen|list|open.?data|قائمة|دليل|بيانات|منش", n=25, maxi=6_000_000, timeout=45):
    try:
        c, e, b = P.lire(u, maxi=maxi, timeout=timeout)
    except R.Refus as x:
        print("  REFUS", x, u[:110], flush=True); return None
    except Exception as x:
        P.morts[urllib.parse.urlsplit(u).netloc] = "injoignable"; print("  échec", type(x).__name__, str(x)[:90], u[:110], flush=True); return None
    s = b.decode("utf-8", "replace"); t = re.search(r"(?s)<title[^>]*>(.*?)</title>", s)
    print(f"  {c} {len(b)} {e.get('Content-Type')} {u[:140]} titre {t and texte(t.group(1))[:80]!r} captcha={'captcha' in s.lower()}", flush=True)
    if n and "html" in (e.get("Content-Type") or ""):
        L = {}
        for a, x in re.findall(r'(?s)<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', s):
            if re.search(mots, a + " " + texte(x), re.I):
                L.setdefault(a, texte(x)[:50])
        for a, x in list(L.items())[:n]:
            print("     ", a[:150], "|", x)
    return s


FORMES = [(r"^\s*مؤسس[ةه]|\bEST\b\.?|ESTABLISHMENT|\bFOUNDATION\b", "Establishment"), (r"مساهم[ةه] (?:مغلق|مقفل)|CLOSED JOINT|\bCJSC\b", "Closed Joint Stock Company"), (r"مساهم[ةه]|JOINT STOCK|\bJSC\b", "Joint Stock Company"),
          (r"شخص واحد|ONE PERSON|SINGLE PERSON", "Single Person Company"), (r"ذات مسؤولي[ةه]|ذات مسئولي[ةه]|محدود[ةه]|\bLTD\b|LIMITED|\bLLC\b|L\.L\.C", "Limited Liability Company"), (r"توصي[ةه]", "Limited Partnership"), (r"تضامن", "General Partnership")]


def forme(n):
    return next((f for m, f in FORMES if re.search(m, n, re.I)), None)


def structure(R, s):
    print("      th", [texte(x)[:30] for x in re.findall(r"(?s)<th[ >].*?</th>", s)][:20], "tr", len(re.findall("<tr", s)), "champs", re.findall(r"<(?:input|select)[^>]+name=.([^\"' ]+)", s)[:20],
          "pages", sorted({int(x) for x in re.findall(r"[?&;](?:page|p)=(\d+)", s)})[-3:], "scripts", [x[-70:] for x in re.findall(r"<script[^>]+src=.([^\"' ]+)", s)][-8:], "api", sorted(set(re.findall(r"[\"'](/?[\w/.:-]*api/[\w/.-]+)", s)))[:15])


def ouvertes(R, P):   # fichiers de la page « données ouvertes » de la SFDA seulement ; la recherche d'établissements du même site interdit la copie : non lue
    import io
    s = P.lire("https://www.sfda.gov.sa/en/open-data")[2].decode("utf-8", "replace"); D = {}
    for u in dict.fromkeys(re.findall(r'href="([^"]*/files/[^"]+\.xlsx?)"', s)):
        n = urllib.parse.unquote(u)
        if re.search("مصانع التجميل|المستودعات", n):
            c, e, b = P.lire(urllib.parse.urljoin("https://www.sfda.gov.sa/", u)); D["m" if "المستودعات" in n else "c"] = R.pd.read_excel(io.BytesIO(b), dtype=str)
    return D


def sonde(R):
    import io
    P = R.Poli()
    s = voir(R, P, "https://ncnp.gov.sa/ar", n=0) or ""
    for h, x in re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', s):
        if re.search("الشروط والأحكام|طلب البيانات المفتوحة", x):
            z = texte(voir(R, P, urllib.parse.urljoin("https://ncnp.gov.sa/", html.unescape(h)), n=0) or ""); print("   longueur", len(z))
            for m in list(re.finditer("نسخ|حقوق|ملكية|إعادة|المفتوحة|آلي", z))[:14]:
                print("     ..", z[max(0, m.start() - 130):m.start() + 200])
    s = voir(R, P, "https://es.ncnp.gov.sa/v5/nonprofits?page=2", n=0) or ""
    L = [m.start() for m in re.finditer(r'v5/nonprofits/\d+"', s)]; print("   fiches par page", len(L), "identifiants distincts", len(set(re.findall(r'v5/nonprofits/(\d+)"', s))))
    if len(L) > 1:
        c = s[L[0] - 600:L[1] + 100]; print("   ", re.sub(r">([^<]*)<", lambda m: ">" + R.masque(m.group(1).strip()) + "<", re.sub(r"\s+", " ", c))[:3500])
    for u in ("https://bluepages.com.sa/ar/terms", "https://bluepages.com.sa/ar/terms-and-conditions", "https://bluepages.com.sa/en"):
        s = voir(R, P, u, n=20, mots="term|شروط|سياس|privacy|about|عن") or ""; z = texte(s)
        for m in list(re.finditer(r"(?i)copyright|reproduc|scrap|copy|نسخ|حقوق|ملكية", z))[:6]:
            print("     ..", z[max(0, m.start() - 150):m.start() + 200])
    for r in ("dahabaaly/saudi-government-contracts-dataset", "MohamedAhmedGalal/Saudi-Arabia-Companies-info", "saraii00/SaudiCompaniesDirectory", "HadiAsiri23/saudi-companies", "Lilnedaa/saudi-companies-directory", "jcctvjd-droid/saudi-companies-encyclopedia"):
        try:
            j = json.loads(P.lire("https://api.github.com/repos/" + r)[2]); t = json.loads(P.lire(f"https://api.github.com/repos/{r}/git/trees/{j['default_branch']}?recursive=1")[2]); print("  ", r, "licence", (j.get("license") or {}).get("spdx_id"), [(x["path"][:60], x.get("size")) for x in t.get("tree", []) if x.get("size", 0) > 3000][:12])
        except Exception as x:
            print("  ", r, type(x).__name__, str(x)[:80])
    for u in ("https://momah.gov.sa/sites/default/files/2022-08/alrkhs-altjaryt-llrb-alawl-2022.xlsx", "https://momah.gov.sa/sites/default/files/2022-08/alrkhs-altjaryt-llrb-alrab-2021.xlsx"):
        try:
            c, e, b = P.lire(u)
            for n, d in R.pd.read_excel(io.BytesIO(b), dtype=str, header=None, sheet_name=None).items():
                print("  ", u[-40:], c, len(b), n, d.shape, [str(x)[:40] for x in d.iloc[0].tolist()][:14])
        except Exception as x:
            print("  ", type(x).__name__, str(x)[:90])
    z = texte(voir(R, P, "https://www.sfda.gov.sa/ar/open-data", n=0) or ""); i = z.find("البيانات المفتوحة هي"); print("   définition SFDA", z[max(0, i - 200):i + 700])


def recolte(R):
    raise RuntimeError("source à confirmer")
