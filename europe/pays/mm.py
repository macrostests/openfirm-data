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


def cellules(b):
    x = b.decode("utf-8", "replace"); return [[txt(c) for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", r)] for r in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]


def sonde(R):
    import json
    P = R.Poli(); outils(); M = lambda x: re.sub(r"[A-Za-z]", "a", re.sub(r"[0-9]", "9", x))
    for u in ("https://tourism.gov.mm/en/inbound-tour-companies", "https://tourism.gov.mm/en/outbound-tour-companies", "https://tourism.gov.mm/en/hotels-and-resorts"):
        k = []
        for p in (1, 2, 500):
            c, e, b = essai(P, f"{u}?page={p}"); q0 = [l for l in cellules(b) if len(l) > 3]; k.append({" ".join(l[1:3]) for l in q0}); x = b.decode("utf-8", "replace")
            print("[mm]", u, p, c, len(b), re.findall(r"Page \d+ of \d+", txt(x)), len(q0), "n° ", [l[0] for l in q0[:1] + q0[-1:]], "th", [txt(h) for h in re.findall(r"(?s)<th\b[^>]*>(.*?)</th>", x)][:9])
        print("      communs", len(k[0] & k[1])); [print("       ", [M(c)[:60] for c in l]) for l in q0[:0] or [l for l in cellules(b) if l][:2]]
    c, e, b = essai(P, "https://tourism.gov.mm/en/inbound-tour-companies?page=2"); [print("       ", [R.masque(c)[:50] for c in l]) for l in cellules(b)[:4]]
    u = "https://www.myantrade.gov.mm/exporter-directory?page=5"; c, e, b = essai(P, u); x = b.decode("utf-8", "replace"); z = re.findall(r'(?s)<div class="list_item.*?(?=<div class="list_item|<ul class="pagination|$)', x)
    print("[mm] fiches/page", len(z)); print("     ", re.sub(r">([^<]+)<", lambda m: ">" + ("" if not m.group(1).strip() else R.masque(m.group(1).strip())[:40]) + "<", re.sub(r'(?:title|alt|src|href)="[^"]*"', "", re.sub(r"\s+", " ", z[1])))[:1800])
    z0 = [l for l, t in liens(b, u) if "/detail" in l][0]; c, e, b = essai(P, z0); x = re.sub(r"(?s)<(script|style).*?</\1>", "", b.decode("utf-8", "replace")); k = x.find("SECTORS")
    y = x[x.find("breadcrumb"):]; print("      fiche", re.sub(r">([^<]+)<", lambda m: ">" + (m.group(1).strip() if re.fullmatch(r"(?i)[\s:]*(sectors|main sector|agri products|contact person|phone no|email|website|products|address)[\s:]*", m.group(1)) else R.masque(m.group(1).strip())[:30]) + "<", re.sub(r'(?:title|alt|src|href|style)="[^"]*"', "", re.sub(r"\s+", " ", y)))[-5500:-1500])
    c, e, b = essai(P, "https://www.mol.gov.mm/"); vus = set()
    for u, t in dict.fromkeys(liens(b, "https://www.mol.gov.mm/")):
        if "လိုင်စင်" in t and u not in vus:
            vus.add(u); c, e, b2 = essai(P, u); x = b2.decode("utf-8", "replace"); a = x[x.find("mg-blog-post-box"):x.find("<footer")]; L = [(l, t2) for l, t2 in liens(a.encode(), u) if not re.search("facebook|twitter|/category/|/author/", l)]
            print("[mm] mol", t[:50], "| article", len(txt(a)), "liens", [(re.sub("[0-9]{6,}", "N", l)[-60:], R.masque(t2) if len(t2) < 1 else t2[:45]) for l, t2 in L][:20])
            for l in [l for l, _ in L if l.endswith(".pdf")][:2]:
                c, e, d = essai(P, l); open("/tmp/c.pdf", "wb").write(d); t3 = subprocess.run(["pdftotext", "-layout", "/tmp/c.pdf", "-"], capture_output=True, text=True).stdout.split("\n"); print("       pdf", c, len(d), len(t3), "lignes", [re.sub(r"[A-Za-z\u1000-\u109f]+", "a", re.sub("[0-9]", "9", q1))[:110] for q1 in t3 if q1.strip()][8:14])
            for l in [l for l, _ in L if not l.endswith(".pdf") and "mol.gov.mm" in l][:2]:
                c, e, b3 = essai(P, l); y = b3.decode("utf-8", "replace"); a3 = y[y.find("mg-blog-post-box"):y.find("<footer")]; print("       sous-page", c, "texte", len(txt(a3)), "tr", len(re.findall("<tr", a3)), "p", len(re.findall("<p", a3)), "img", re.findall(r'<img[^>]*src="[^"]*?([^/"]+)"', a3)[:0], len(re.findall("<img", a3)), "pdf", len(re.findall(r"\.pdf", a3)), [[re.sub(r"[A-Za-z\u1000-\u109f]+", "a", re.sub("[0-9]", "9", w))[:40] for w in r1] for r1 in cellules(a3.encode())[:4]])
    c, e, b = essai(P, "https://www.frd.gov.mm/")
    print("[mm] frd", [(u.split(".mm/")[-1], t[:50]) for u, t in dict.fromkeys(liens(b, "https://www.frd.gov.mm/"))][12:75])
    for u in ("https://ysx-mm.com/listing/company/", "https://ysx-mm.com/plb-companies-info/"):
        c, e, b = essai(P, u); x = b.decode("utf-8", "replace"); print("[mm]", u, c, "tr", len(re.findall("<tr", x)), [[M(w)[:30] for w in l] for l in cellules(b)[:5]], [M(u1)[-40:] for u1, t in liens(b, u) if "compan" in u1][:12])
    for r0 in ("regis", "myanmar-jade-and-gems-mining-licences-2017-2018", "myanmar_eiti_report_december_2015_jade_mining_licenses"):
        c, e, b = essai(P, "https://data.opendevelopmentmekong.net/api/3/action/package_show?id=" + r0)
        if c == 200:
            d = json.loads(b)["result"]; print("[mm] odm", r0, d.get("license_id"), d.get("license_title"), [(x.get("format"), x.get("url", "")[-60:]) for x in d["resources"]])
            for x in d["resources"]:
                if (x.get("format") or "").lower() == "csv":
                    c, e, b = essai(P, x["url"]); print("       ", c, len(b), b.split(b"\n")[0][:300], len(b.split(b"\n")))
    c, e, b = essai(P, "https://data.opendevelopmentmekong.net/api/3/action/package_search?q=myanmar+companies+list&rows=60")
    if c == 200:
        for d in json.loads(b)["result"]["results"]:
            print("       odm", d["name"][:70], d.get("license_id"), Counter(x.get("format") for x in d["resources"]))


def recolte(R):
    raise RuntimeError("mm : pas encore de source")
