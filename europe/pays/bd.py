"""Bangladesh : essais des listes officielles d'entreprises."""
import html, json, re, urllib.parse


def voir(R, P, u, liens=r"(?i)\.(?:pdf|xlsx?|csv|zip|docx?)\b", n=12, menu=0, **k):
    try:
        c, e, b = P.lire(u, timeout=60, maxi=5000000, **k)
    except R.Refus as x:
        print(f"[bd] {u} : REFUS {x}", flush=True); return ""
    except Exception as x:
        print(f"[bd] {u} : {type(x).__name__} {str(x)[:110]}", flush=True); return ""
    t = b.decode("utf8", "replace"); ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
    print(f"[bd] {u} : {c} {e.get('Content-Type')} {len(b)} o ; {html.unescape(ti.group(1)).strip()[:80] if ti else ''} ; tr {len(re.findall('(?i)<tr', t))} table {len(re.findall('(?i)<table', t))} captcha {len(re.findall('(?i)captcha', t))}", flush=True)
    L = list(dict.fromkeys(re.findall(r"""(?:href|src|action|url)\s*[=:]\s*["']([^"' ]+)""", t)))
    d = [x for x in L if re.search(liens, x)]
    if d:
        print(f"     {len(d)} liens : " + " | ".join(x[-130:] for x in d[:n]), flush=True)
    if menu:
        print("     tous : " + " | ".join(x[-90:] for x in L if not re.search(r"(?i)\.(css|png|jpe?g|svg|ico|woff2?)", x))[:menu], flush=True)
    return t


def robots(R, h):   # le fichier robots.txt lui-même : pourquoi est-il illisible ?
    import urllib.request, urllib.error
    try:
        with urllib.request.urlopen(urllib.request.Request(f"https://{h}/robots.txt", headers=R.UA), timeout=20) as r:
            b = r.read(3000); print(f"[bd] robots {h} : {r.status} {r.headers.get('Content-Type')} {len(b)} o ; {b[:250]!r}", flush=True)
    except urllib.error.HTTPError as x:
        print(f"[bd] robots {h} : HTTP {x.code}", flush=True)
    except Exception as x:
        print(f"[bd] robots {h} : {type(x).__name__} {str(x)[:110]}", flush=True)


def forme(R, t, n=3):   # tableau d'une page : en-têtes et formes masquées
    for tb in re.findall(r"(?is)<table.*?</table>", t)[:4]:
        L = [[re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"(?is)<t[hd][^>]*>(.*?)</t[hd]>", l)] for l in re.findall(r"(?is)<tr.*?</tr>", tb)]
        L = [l for l in L if l]
        print(f"     tableau {len(L)} lignes ; en-têtes {re.findall(r'(?is)<th[^>]*>(.*?)</th>', tb)[:12]} ; formes {[[R.masque(c) for c in l[:9]] for l in L[1:1 + n]]}", flush=True)


def chaines(R, hotes):   # serveurs qui oublient leur certificat intermédiaire : vérification complète avec l'intermédiaire publié par l'autorité
    import urllib.request
    o = urllib.request.urlopen; ctx = {}
    for h in hotes:
        try:
            ctx[h] = R.contexte_chaine(h)
        except Exception as x:
            print(f"[bd] chaîne {h} : {type(x).__name__} {str(x)[:120]}", flush=True)
    def ouvrir(q, *a, **k):
        h = urllib.parse.urlsplit(q if isinstance(q, str) else q.full_url).hostname
        return o(q, *a, **({"context": ctx[h]} if h in ctx else {}), **k)
    urllib.request.urlopen = ouvrir
    return ctx


def sonde(R):
    import subprocess, sys, collections
    P = R.Poli()
    for u in ("https://cevta.gov.bd/list-of-licensee", "https://nbr.gov.bd/nbr-enlisted/eng", "https://cbc.gov.bd/catagorically-bond-license", "https://www.bb.org.bd/", "https://www.sec.gov.bd/", "https://www.bepza.gov.bd/", "https://www.beza.gov.bd/", "http://hospitaldghs.gov.bd/", "https://cbcn.gov.bd/", "https://cbcctg.gov.bd/", "https://customs.gov.bd/", "http://www.chc.gov.bd/", "https://chc.gov.bd/", "https://ltu.gov.bd/", "https://facilityregistry.dghs.gov.bd/", "https://hrm.dghs.gov.bd/"):
        t = voir(R, P, u, liens=r"(?i)list|agent|licen|bond|page=|compan|enterpris|\.xls|\.pdf", n=45); forme(R, t)
        if "<table" in t:
            print("     ajax :", re.findall(r"""(?:url|ajax|action)["']?\s*[:=(]\s*["']([^"']+)["']""", t)[:12], "options", len(re.findall("<option", t)), "pages", re.findall(r"page=(\d+)", t)[-3:], flush=True)
    for a in ("https://bppa.gov.bd/contract-award/contract-award-list.html?page=", "https://bppa.gov.bd/noa-award/noa-award-list.html?page="):
        for k in (50, 200, 1000, 1500, 3000):
            t = voir(R, P, a + str(k), liens=r"page=\d+", n=3)
            print("      lignes", len(re.findall(r"award-details/", t)), "numéros", (re.findall(r"awards-(\d+)\.html", t) or [0])[0], flush=True)
    t = voir(R, P, "https://bppa.gov.bd/contract-award-details/contract-awards-15971.html")
    L = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"(?is)<t[hd][^>]*>(.*?)</t[hd]>", t)]; print("     fiche : ", [x[:45] if x.endswith(":") else R.masque(x)[:40] for x in L][:70], flush=True)
    t = voir(R, P, "https://nbr.gov.bd//frontend_controllers/efd_controller/index/eng", liens="efd_controller")
    T = re.findall(r"(?is)<table.*?</table>", t); print("     tables", [(len(x), len(re.findall("(?i)<tr", x)), re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", " ".join(re.findall(r"(?is)<th.*?</th>", x)[:8])))[:100]) for x in T], flush=True)
    c, e, b = P.lire("https://nbr.gov.bd/uploads/publications/BIN_Holder_List.pdf", timeout=600); open("/tmp/bin.pdf", "wb").write(b)
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=True); import pdfplumber
    with pdfplumber.open("/tmp/bin.pdf") as d:
        print("     titre :", (d.pages[0].extract_text() or "")[:330].replace(chr(10), " | "), flush=True)
        for k in (0, 1, 250, 496):
            tb = d.pages[k].extract_tables(); print(f"     page {k} : {len(d.pages[k].lines)} traits {len(d.pages[k].rects)} cadres, {[(len(x), len(x[0])) for x in tb]}", flush=True)
            for x in tb[:1]:
                if k == 0:
                    print("     en-tête", x[0], flush=True)
                for l in x[1:4]:
                    print("      ", [R.masque(c) for c in l], flush=True)
