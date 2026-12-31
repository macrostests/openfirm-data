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
    P = R.Poli()
    for c, d in ouvertes(R, P).items():
        print("  SFDA", c, len(d), {x: (int(d[x].notna().sum()), int(d[x].nunique())) for x in d.columns})
        for x in d.columns:
            if re.search("Type|OriginEnglish|CountryEnglish|ProvinceEnglish|WarehouseProvince", x):
                print("   ", x, d[x].value_counts().head(12).to_dict())
    s = voir(R, P, "https://es.ncnp.gov.sa/v5/nonprofits?page=2", n=0) or ""
    i = s.find("<form"); print("   libellés", [texte(x)[:40] for x in re.findall(r"(?s)<(?:label|option)[ >].*?</(?:label|option)>", s)][:60])
    a = re.findall(r'href="(https://es.ncnp.gov.sa/v5/[^"]+|/v5/[^"]+)"', s); print("   liens", sorted({R.masque(x) for x in a})[:15]); print("   conditions", [(x, texte(y)[:40]) for x, y in re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', s) if re.search("شروط|سياس|terms|policy|أحكام", x + y)][:10])
    m = max((s.rfind(x) for x in ("nonprofits/",)), default=-1); L = [m.start() for m in re.finditer("nonprofits/", s)]
    if L:
        print("   carte", R.masque_html(s[L[0] - 1500:L[0] + 1500])[:3000] if hasattr(R, "masque_html") else "")
    voir(R, P, "https://ncnp.gov.sa/ar", n=60, mots="شروط|سياس|أحكام|terms|polic|open|مفتوح")
    for u in ("https://huggingface.co/api/datasets?search=saudi&limit=200", "https://zenodo.org/api/records?q=%22saudi%22%20AND%20(companies%20OR%20establishments%20OR%20factories)&type=dataset&size=25", "https://api.github.com/search/repositories?q=saudi+companies&per_page=60", "https://api.github.com/search/repositories?q=saudi+open+data&per_page=60",
              "https://api.github.com/search/repositories?q=%D8%A7%D9%84%D8%B3%D8%AC%D9%84+%D8%A7%D9%84%D8%AA%D8%AC%D8%A7%D8%B1%D9%8A&per_page=30", "https://api.github.com/search/repositories?q=saudi+dataset+establishments&per_page=30", "https://huggingface.co/api/datasets?search=ksa&limit=100", "https://data.humdata.org/api/3/action/package_search?q=saudi+companies&rows=20"):
        s = voir(R, P, u, n=0)
        try:
            j = json.loads(s); T = [x["id"] for x in j] if isinstance(j, list) else [x["full_name"] + " : " + str(x.get("description"))[:90] for x in j["items"]] if "items" in j else [x["metadata"]["title"][:100] for x in j["hits"]["hits"]] if "hits" in j else [x["title"] for x in j["result"]["results"]]
            for i in range(0, len(T), 8):
                print("     ", " | ".join(T[i:i + 8]))
        except Exception as x:
            print("     ", type(x).__name__)


def recolte(R):
    raise RuntimeError("source à confirmer")
