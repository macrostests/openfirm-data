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
    import urllib.request
    P = R.Poli(); outils()
    for h in ("www.dica.gov.mm", "myindy.dica.gov.mm", "www.myanmargarments.org", "ysx-mm.com", "www.cbm.gov.mm", "www.commerce.gov.mm", "www.msmeagency.gov.mm", "www.industry.gov.mm", "www.myanmar.gov.mm"):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://{h}/robots.txt", headers=R.UA), timeout=30) as r:
                b = r.read(3000); print("[mm] robots", h, r.status, b[:160])
        except Exception as x:
            print("[mm] robots", h, type(x).__name__, str(x)[:120], flush=True)
    for u in ("https://www.umfcci.com.mm/member_list.php", "https://www.umfcci.com.mm/business_partner_list.php", "https://www.myantrade.gov.mm/exporter-directory", "https://www.myantrade.gov.mm/service-directory", "https://tourism.gov.mm/en/inbound-tour-companies", "https://tourism.gov.mm/en/outbound-tour-companies", "https://mcea.org.mm/"):
        c, e, b = essai(P, u); print(f"[mm] {u} {c} {len(b)} o")
        if c:
            forme(R, b)
            if "tourism" in u or "mcea" in u:
                print("      liens", [l[:110] for l, t in liens(b, u)][-110:])
    u = "https://ird.gov.mm/storage/announcements/6b194f96933f4-NOV (1) (1).pdf"; c, e, d = essai(P, u); open("/tmp/a.pdf", "wb").write(d)
    t = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True, text=True).stdout; l = [z for z in t.split("\n") if z.strip()]
    print("[mm] TIN :", len(l), "lignes ; première page :"); [print("      ", re.sub(r"[A-Za-z]", "a", re.sub(r"[0-9]", "9", z))[:230]) if i > 4 else print("      T", z[:230]) for i, z in enumerate(l[:14])]
    for k in (500, 501, 502, 503, 2000, 2001, 2002, 3600, 3601, 3602):
        print("      ", re.sub(r"[A-Za-z\u1000-\u109f]", "a", re.sub(r"[0-9]", "9", l[k]))[:230])
    print("      motifs", Counter(re.sub(r"\s+", " ", re.sub(r"[A-Za-z\u1000-\u109f]+", "a", re.sub(r"[0-9]", "9", z))).strip()[:60] for z in l).most_common(12))
    for h in ("https://data.gov.mm/", "https://www.mopf.gov.mm/", "https://www.mol.gov.mm/", "https://myanmartradeportal.gov.mm/", "https://www.frd.gov.mm/", "https://www.motc.gov.mm/", "https://eproc.gov.mm/", "https://www.construction.gov.mm/", "https://www.csostat.gov.mm/", "https://moali.gov.mm/", "https://www.moee.gov.mm/", "https://mining.gov.mm/", "https://www.dica.gov.mm/robots.txt"):
        c, e, b = essai(P, h, timeout=40)
        if c:
            L = liens(b, h); print(f"[mm] {h} {c} {len(b)} o, {len(L)} liens", [(u[:100], t[:40]) for u, t in dict.fromkeys(L) if re.search(r"(?i)compan|director[iy]|enterpri|contractor|licen[sc]e|ကုမ္ပဏီ|လိုင်စင်", u + " " + t)][:14], flush=True)


def recolte(R):
    raise RuntimeError("mm : pas encore de source")
