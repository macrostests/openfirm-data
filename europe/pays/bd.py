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


def cases(tb):
    return [[re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?i)<br\s*/?>|</p>|</div>", " ¦ ", c)))).strip(" ¦") for c in re.findall(r"(?is)<t[hd][^>]*>(.*?)</t[hd]>", l)] for l in re.findall(r"(?is)<tr.*?(?=<tr|</table|$)", tb)]


def sonde(R):
    import subprocess, sys, collections
    P = R.Poli()
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=True); import pdfplumber
    for x in ("license/status-active", "license/status-suspended", "licenstatus/close", "licenstatus/cancel", "bin/lock-list", "gb/lock-list"):
        t = voir(R, P, "https://www.cbcctg.gov.bd/wp-json/" + x)
        try:
            j = json.loads(t); j = j if isinstance(j, list) else next((v for v in j.values() if isinstance(v, list)), [j]) if isinstance(j, dict) else j
            print("     ", len(j), type(j[0]).__name__, list(j[0])[:20] if isinstance(j[0], dict) else len(j[0]), [R.masque(v)[:50] for v in (j[0].values() if isinstance(j[0], dict) else j[0])][:14], flush=True)
        except Exception as x:
            print("      pas de JSON", type(x).__name__, flush=True)
    B = "http://hospitaldghs.gov.bd/wp-content/uploads/2020/01/"
    for f in ("Private-Hospital-Clinic-New-upto-14-January-2020.pdf", "Private-Hospital-Clinic-Renew-upto-14-January-2020.pdf", "Diagnostic-Center-New-upto-14-January-2020.pdf", "Diagnostic-Center-Renew-upto-14-January-2020.pdf", "Blood-Bank-New-upto-14-January-2020.pdf"):
        try:
            c, e, b = P.lire(B + f, timeout=200); open("/tmp/h.pdf", "wb").write(b)
            with pdfplumber.open("/tmp/h.pdf") as d:
                tb = d.pages[0].extract_tables(); tc = d.pages[len(d.pages) // 2].extract_tables(); print(f"[bd] {f} : {c} {len(b)} o, {len(d.pages)} pages, {[(len(x), len(x[0])) for x in tb + tc]} ; en-tête {tb[0][:1] if tb else (d.pages[0].extract_text() or '')[:80]}", flush=True)
                for l in (tb[0][1:3] + tc[0][:2] if tb and tc else []):
                    print("      ", [R.masque(x) for x in l], flush=True)
        except Exception as x:
            print(f"[bd] {f} : {type(x).__name__} {str(x)[:120]}", flush=True)
    for u in ("https://www.sec.gov.bd/public-ltd-company", "https://www.sec.gov.bd/private-ltd-company"):
        t = voir(R, P, u, liens=r"page=|ltd-company", n=20); T = [l for l in cases(t) if len(l) > 3]; print("     ", len(T), T[:1], collections.Counter(re.sub(r"[\d,./-]+", "9", l[2])[:30] for l in T).most_common(5), flush=True)
    for a, k in (("contract-award", 0), ("contract-award", 100), ("contract-award", 300), ("noa-award", 0), ("noa-award", 200)):
        t = voir(R, P, f"https://bppa.gov.bd/{a}/{a}-list.html?page={k}"); q = 6 if a[0] == "c" else 4
        print("     ", [[R.masque(l[q])[:60], len(l[q])] for l in cases(t) if len(l) > 6 and l[0].strip().isdigit()][:10], flush=True)
        n = (re.findall(r"awards-(\d+)\.html", t) or [0])[0]
        if n and k < 101:
            t = voir(R, P, f"https://bppa.gov.bd/{a}-details/{a}s-{n}.html"); L = [x for l in cases(t) for x in l if x and x != ":"]
            print("      libellés :", [x[:40] if re.search("(?i)^(name|location|address|contract|consultant|supplier|date|status|was|if|procure|proposed|agency|ministry|evalu)", x) and len(x) < 60 and not re.search(r"\d", x) else "~" + str(len(x)) for x in L], flush=True)
    t = voir(R, P, "https://nbr.gov.bd//frontend_controllers/efd_controller/index/eng"); T = [l for l in cases(re.findall(r"(?is)<table.*?</table>", t)[0]) if len(l) == 6]
    print("      EFD", len(T), "catégories", collections.Counter(l[4] for l in T).most_common(12), "noms distincts", len({l[1].lower() for l in T}), "couples", len({(l[1].lower(), l[2].lower()) for l in T}), flush=True)
