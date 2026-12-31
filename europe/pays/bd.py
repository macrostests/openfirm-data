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
    P = R.Poli()
    for u in ["http://cbcctg.gov.bd/" + x + "/" for x in ("active-bond-license-list", "suspended-license-list", "bin-lock-list", "gb-lock-list", "close-bond-license-list", "cancel-bond-license-list")] + ["http://hospitaldghs.gov.bd/" + x + "/" for x in ("list-of-private-clinics", "list-of-private-diagnostics", "list-of-blood-bank", "list-of-dialysis-center", "list-of-icu-ccu-in-private-facility")] + ["https://www.sec.gov.bd/public-ltd-company", "https://www.sec.gov.bd/re-listing", "https://license.bb.org.bd", "https://www.bb.org.bd/en/index.php/financialactivity/bankfi"]:
        t = voir(R, P, u, liens=r"(?i)private|listing|registered|licen[sc]e|page[=/]\d+|\.xls|\.pdf|\.csv|docs.google", n=25); forme(R, t)
        if len(t) > 3000:
            print("     ajax :", re.findall(r"""(?:url|ajax|ajaxurl|action)["']?\s*[:=(]\s*["']([^"']+)["']""", t)[:8], "options", len(re.findall("<option", t)), "li", len(re.findall("<li", t)), "p", len(re.findall("<p", t)), flush=True)
    t = voir(R, P, "https://www.sec.gov.bd/", liens=r"(?i)compan|list|licen|intermed|broker|issuer|asset|merchant", n=60)
    t = voir(R, P, "https://www.bepza.gov.bd/", liens=r"(?i)enterpr|investor|industr|zone|compan", n=60, menu=4000)
    for a, b, z in (("contract-award", "contract-award-list", (600, 800, 900)), ("noa-award", "noa-award-list", (250, 300, 350, 400))):
        for k in z:
            t = voir(R, P, f"https://bppa.gov.bd/{a}/{b}.html?page={k}", liens=r"page=\d+", n=3); print("      ", (re.findall(r"awards-(\d+)\.html", t) or [0])[0], flush=True)
