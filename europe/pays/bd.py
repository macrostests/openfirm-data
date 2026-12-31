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
    t = voir(R, P, "https://nbr.gov.bd/information-library/e-bin-report/eng", liens="efd|EFD|BIN|bin|list", n=40)
    print("     efd :", [(a[-150:], re.sub("<[^>]+>", " ", b).strip()[:80]) for a, b in re.findall(r"""(?is)<a[^>]+href=["']([^"']+)["'][^>]*>(.*?)</a>""", t) if re.search("(?i)efd|genex|bin|organi", a + b)][:20], flush=True)
    for a in dict.fromkeys(x for x in re.findall(r"""href=["']([^"' ]*efd[^"' ]*)["']""", t)):
        u = urllib.parse.urljoin("https://nbr.gov.bd/", a); x = voir(R, P, u, liens=r"efd|page|list|\.pdf|\.xls", n=30); forme(R, x)
        print("     ajax :", re.findall(r"""(?:url|ajax|action)\s*[:=(]\s*["']([^"']+)["']""", x)[:12], "options", len(re.findall("<option", x)), flush=True)
    for u in ("https://bangladeshcustoms.gov.bd/trade_info/aeo_list", "https://bangladeshcustoms.gov.bd/", "https://bangladeshcustoms.gov.bd/trade_info/bonded_warehouse_ti", "https://cbc.gov.bd/", "https://cbc.gov.bd/information-library/917504"):
        t = voir(R, P, u, liens=r"(?i)list|agent|licen|bond", n=40)
    H = ("dife.gov.bd", "dgda.gov.bd", "btrc.gov.bd", "mra.gov.bd", "ngoab.gov.bd", "epb.gov.bd", "bscic.gov.bd", "bmet.portal.gov.bd", "bmet.gov.bd", "coop.gov.bd", "lged.gov.bd", "dgfood.gov.bd", "bsti.gov.bd", "reb.gov.bd", "ccie.gov.bd", "mincom.gov.bd", "tourism.gov.bd", "file.portal.gov.bd", "bida.gov.bd", "old.dgda.gov.bd", "berc.org.bd", "explosives.gov.bd", "dam.gov.bd", "badc.gov.bd", "bcc.gov.bd", "dgme.gov.bd", "hospitaldghs.gov.bd", "beza.gov.bd", "bepza.gov.bd", "bhtpa.gov.bd", "smef.gov.bd", "bb.org.bd", "www.bb.org.bd", "sec.gov.bd")
    chaines(R, H)
    for h in H:
        voir(R, P, f"https://{h}/", liens=r"(?i)\.(?:pdf|xlsx?|csv|zip)\b|list|licen|registr|company|factory|তালিকা|লাইসেন্স|নিবন্ধ|%E0%A6%A4%E0%A6%BE%E0%A6%B2", n=30)
