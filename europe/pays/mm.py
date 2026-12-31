"""Myanmar : le registre (MyCO, DICA) demande un captcha. Recherche de listes officielles publiées par ailleurs."""
import re, subprocess, html as H, urllib.parse
from collections import Counter

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()


def liens(b, base):
    x = b.decode("utf-8", "replace"); return [(urllib.parse.urljoin(base, H.unescape(u).strip()), txt(t)[:110]) for u, t in re.findall(r"""(?is)<a\b[^>]*?href=["']([^"']+)["'][^>]*>(.*?)</a>""", x)]


def outils():
    import shutil, sys
    if not shutil.which("pdftotext"):
        subprocess.run("sudo apt-get install -y -qq poppler-utils >/dev/null 2>&1", shell=True)


def q(u):
    p = urllib.parse.urlsplit(u); return urllib.parse.urlunsplit((p.scheme, p.netloc, urllib.parse.quote(urllib.parse.unquote(p.path)), p.query, ""))


def essai(P, u, **k):
    try:
        c, e, b = P.lire(q(u), **k); return c, e, b
    except Exception as x:
        print(f"[mm] {u[:140]} : {type(x).__name__} {str(x)[:140]}", flush=True); return 0, {}, b""


def forme(R, b, n=3):
    x = b.decode("utf-8", "replace")
    print("      titre", txt((re.findall(r"(?is)<title[^>]*>(.*?)</title>", x) or [""])[0])[:80], "| en-têtes", [txt(h)[:30] for h in re.findall(r"(?is)<th\b[^>]*>(.*?)</th>", x)][:20], "| lignes", len(re.findall(r"(?i)<tr\b", x)), "| formulaires", R.masque_html(x)[:900])
    print("      classes", Counter(re.findall(r'(?i)<(\w+ class="[^"]{1,60}")', x)).most_common(14))
    print("      chemins", Counter(re.sub(r"[0-9]+|=[^&]*", "9", urllib.parse.urlsplit(u).path + "?" + urllib.parse.urlsplit(u).query)[:80] for u, _ in liens(b, "https://x/")).most_common(14))
    print("      scripts", re.findall(r"""(?:url|ajax|fetch|action)\s*[:(=]\s*["']([^"'\s]{3,110})""", x)[:12], flush=True)


def sonde(R):
    import sys, json
    P = R.Poli(); subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"])
    import pdfplumber, logging; logging.getLogger("pdfminer").setLevel(logging.ERROR)
    u = "https://ird.gov.mm/storage/announcements/6b194f96933f4-NOV (1) (1).pdf"; c, e, d = essai(P, u); open("/tmp/a.pdf", "wb").write(d)
    n = 0; num = Counter(); lar = Counter()
    with pdfplumber.open("/tmp/a.pdf") as pdf:
        for i, p in enumerate(pdf.pages):
            for t in p.extract_tables():
                for l in t:
                    n += 1; lar[len(l)] += 1; num[" / ".join(R.masque(re.sub(r"\s+", " ", x or ""))[:22] for x in l)[:200] if i in (3, 40) else ""] += 1
    print("[mm] TIN :", n, "lignes de tableau, colonnes", dict(lar)); [print("     ", k) for k, v in list(num.items())[:16]]
    u = "https://ird.gov.mm/announcement-lists/104"; c, e, b = essai(P, u)
    for x in {l for l, t in liens(b, u) if "/storage/ann" in l}:
        c, e, d = essai(P, x); open("/tmp/b.pdf", "wb").write(d)
        with pdfplumber.open("/tmp/b.pdf") as pdf:
            print("[mm] 104 :", len(pdf.pages), "pages, texte", [len(p.extract_text() or "") for p in pdf.pages][:20], "tableaux", [[(len(t), len(t[0])) for t in p.extract_tables()] for p in pdf.pages][:8])
    for u in ("https://www.myantrade.gov.mm/exporter-directory", "https://www.myantrade.gov.mm/service-directory"):
        c, e, b = essai(P, u); L = liens(b, u); pg = [int(m.group(1)) for l, t in L for m in [re.search(r"[?&]page=(\d+)", l)] if m]; print("[mm]", u, "dernière page", max(pg or [0]))
        x = b.decode("utf-8", "replace"); k = x.find("list_item"); print("      bloc", re.sub(r">([^<]+)<", lambda m: ">" + R.masque(m.group(1).strip())[:30] + "<", re.sub(r"\s+", " ", x[k - 20:k + 1500])))
        z = [l for l, t in L if "/detail" in l][0]; c, e, b = essai(P, z); x = b.decode("utf-8", "replace"); k = x.find("breadcrumb"); k2 = x.find("<footer"); y = re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>", "", x[k:k2 if k2 > 0 else k + 6000])); print("      fiche : libellés", [w for w in re.findall(r">\s*([A-Z][A-Za-z /]{2,30})\s*:?\s*</(?:th|label|b|strong|dt|span|h\d|td)>", y) if re.search(r"(?i)name|addr|regist|sector|product|phone|mail|web|year|capital|employ|type|city|township|about|contact|business|company", w)][:30])
    for u in ("https://tourism.gov.mm/en/inbound-tour-companies", "https://tourism.gov.mm/en/hotels-and-resorts"):
        c, e, b = essai(P, u); x = b.decode("utf-8", "replace"); m = re.search(r'(?s)<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', x); print("[mm]", u, len(x), "next", bool(m), "pages", re.findall(r"(?i)(?:showing|total|page)[^<]{0,40}\d+", txt(x))[:5])
        def arbre(o, p="", k=0):
            if k > 5: return
            if isinstance(o, dict):
                for a, v in o.items():
                    if not isinstance(v, (dict, list)): print("       ", p + "." + a, type(v).__name__, v if isinstance(v, int) and re.search("(?i)total|page|limit", a) else "") if re.search("(?i)compan|hotel|total|page|name|addr|licen", p + a) else None
                    else: arbre(v, p + "." + a, k + 1)
            elif isinstance(o, list) and o: print("       ", p, "liste", len(o)); arbre(o[0], p + "[]", k + 1)
        if m: arbre(json.loads(m.group(1)).get("props", {}).get("pageProps", {}))
        js = re.findall(r'src="([^"]+_next[^"]+\.js)"', x); print("      js", [q.split("/")[-1][:50] for q in js], "api", sorted(set(re.findall(r'https?://[\w./-]*api[\w./-]*', x)))[:8])
        for q0 in js:
            if re.search(r"pages/|app/", q0) and "_app" not in q0:
                c, e, b = essai(P, urllib.parse.urljoin(u, q0)); print("      ", q0[-60:], c, len(b), sorted(set(re.findall(r'["`]((?:https?://|/)?[\w./${}?=&-]*(?:api|compan|hotel|page=)[\w./${}?=&-]*)["`]', b.decode("utf-8", "replace"))))[:20])
    c, e, b = essai(P, "https://www.mol.gov.mm/")
    for u, t in dict.fromkeys(liens(b, "https://www.mol.gov.mm/")):
        if "လိုင်စင်" in t:
            c, e, b = essai(P, u); print("[mm] mol", c, t[:60], len(b)); forme(R, b); print("       fichiers", [l[-70:] for l, _ in liens(b, u) if re.search(r"(?i)\.(pdf|xlsx?|docx?)$", l)][:12])
    u = "https://www.umfcci.com.mm/business_partner_list.php"; c, e, b = essai(P, u); x = b.decode("utf-8", "replace"); x = x[x.find("Find Your"):]; print("[mm] umfcci champs", re.findall(r"(?i)<(?:input|select|form)\b[^>]*>", x)[-14:], "js", re.findall(r'src="([^"]+\.js[^"]*)"', x)); [print("       ", s0[:1500]) for s0 in re.findall(r"(?s)<script[^>]*>(.*?)</script>", x) if re.search("(?i)datatable|ajax|partner", s0)]
    for h in ("http://www.myanmartradenet.com/directories.cfm", "https://ysx-mm.com/listing/company/", "https://www.frd.gov.mm/", "https://myanmareiti.org/", "https://mining.gov.mm/", "https://www.moee.gov.mm/"):
        c, e, b = essai(P, h, timeout=40)
        if c:
            L = liens(b, h); print(f"[mm] {h} {c} {len(b)} o, {len(L)} liens", [(urllib.parse.unquote(u)[:100], t[:40]) for u, t in dict.fromkeys(L)][:100], flush=True)


def recolte(R):
    raise RuntimeError("mm : pas encore de source")
