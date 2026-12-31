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


def sonde(R):
    P = R.Poli(); outils()
    # fisc : annonces
    vus = {}
    for p in range(1, 8):
        c, e, b = essai(P, f"https://ird.gov.mm/announcement-lists?page={p}")
        for u, t in liens(b, "https://ird.gov.mm/"):
            if re.search(r"/announcement-lists/\d+$", u):
                vus[u] = max(vus.get(u, ""), t, key=len)
        if not c:
            break
    print(f"[mm] fisc : {len(vus)} annonces")
    for u in sorted(vus, key=lambda x: -int(x.split("/")[-1])):
        c, e, b = essai(P, u)
        if not c:
            break
        f = sorted({l for l, t in liens(b, u) if "/storage/" in l}); m = re.search(r"(?s)<h[1-4][^>]*>(.*?)</h", b.decode("utf-8", "replace"))
        print(f"[mm] {u.split('/')[-1]} {c} | {vus[u][:90]} | {[x.split('/storage/')[1][:80] for x in f]}", flush=True)
        for x in f:
            if x.lower().endswith(".pdf") and re.search(r"TIN|ကုမ္ပဏီ|လျှောက်ထား", vus[u] + b.decode("utf-8", "replace")[:0]):
                c2, e2, d = essai(P, x); open("/tmp/a.pdf", "wb").write(d)
                i = subprocess.run(["pdfinfo", "/tmp/a.pdf"], capture_output=True, text=True).stdout; t = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True, text=True).stdout; l = [z for z in t.split("\n") if z.strip()]
                print(f"      {c2} {len(d)} o, {re.findall(r'(?:Pages|Producer|CreationDate):.*', i)}, {len(l)} lignes ; formes {[R.masque(z.strip()) for z in l[5:9]]}", flush=True)
    for h in ("https://www.dica.gov.mm/", "https://dica.gov.mm/wp-json/wp/v2/media?per_page=100&search=compan", "https://dica.gov.mm/wp-json/wp/v2/pages?per_page=100", "https://myindy.dica.gov.mm/", "https://www.umfcci.com.mm/", "https://www.myanmargarments.org/", "https://ysx-mm.com/en/", "https://www.cbm.gov.mm/", "https://mcea.org.mm/", "https://www.commerce.gov.mm/", "https://www.myantrade.gov.mm/",
              "https://www.msmeagency.gov.mm/", "https://www.industry.gov.mm/", "https://www.mifer.gov.mm/", "https://www.fda.gov.mm/", "https://www.myanmar.gov.mm/", "https://tourism.gov.mm/", "https://www.customs.gov.mm/", "https://data.gov.mm/", "https://www.mopf.gov.mm/", "https://www.mol.gov.mm/", "https://myanmartradeportal.gov.mm/", "https://www.frd.gov.mm/", "https://www.rcdccmyanmar.gov.mm/", "https://www.motc.gov.mm/", "https://eproc.gov.mm/", "https://www.construction.gov.mm/", "https://www.mswrr.gov.mm/"):
        c, e, b = essai(P, h, timeout=40)
        if not c:
            continue
        L = liens(b, h); print(f"[mm] {h} {c} {len(b)} o, titre {re.findall(rb'(?is)<title[^>]*>(.*?)</title>', b)[:1]and txt(re.findall(rb'(?is)<title[^>]*>(.*?)</title>', b)[0].decode('utf-8','replace'))[:80]}, {len(L)} liens")
        for u, t in dict.fromkeys(L):
            if re.search(r"(?i)compan|director|list|member|enterpri|registr|licen|permit|contractor|data|ကုမ္ပဏီ|စာရင်း|လိုင်စင်", u + " " + t):
                print("      ", u[:130], "|", t[:60])
        if "wp-json" in h:
            print("      ", [(x.get("slug", "")[:70]) for x in __import__("json").loads(b)][:100] if b[:1] == b"[" else b[:200])


def recolte(R):
    raise RuntimeError("mm : pas encore de source")
