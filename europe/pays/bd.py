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


def sonde(R):
    import subprocess
    P = R.Poli()
    u = "https://nbr.gov.bd/uploads/publications/BIN_Holder_List.pdf"
    try:
        c, e, b = P.lire(u, timeout=600)
        print(f"[bd] BIN : {c} {e.get('Content-Type')} {len(b)} o ; modifié {e.get('Last-Modified')} ; {b[:8]!r}", flush=True)
        open("/tmp/bin.pdf", "wb").write(b)
        subprocess.run("which pdftotext >/dev/null || (sudo apt-get -qq update && sudo apt-get -qq install -y poppler-utils) >/dev/null 2>&1; pdftotext -layout /tmp/bin.pdf /tmp/bin.txt", shell=True)
        print(subprocess.run("pdfinfo /tmp/bin.pdf | grep -E 'Pages|Date|Producer'", shell=True, capture_output=True, text=True).stdout, flush=True)
        t = open("/tmp/bin.txt", encoding="utf8", errors="replace").read(); l = [x for x in t.splitlines() if x.strip()]
        bi = set(re.findall(r"\b\d{9}\s?-?\s?\d{4}\b", t)); print(f"[bd] BIN texte {len(t)}, {len(l)} lignes, {len(bi)} BIN distincts ; pages f {t.count(chr(12))}", flush=True)
        for a in (0, 1000, len(l) // 2):
            for x in l[a:a + 12]:
                print("     | " + re.sub(r"[^\W\d_]", "a", re.sub(r"\d", "9", x))[:220], flush=True)
    except Exception as x:
        print(f"[bd] BIN : {type(x).__name__} {str(x)[:200]}", flush=True)
    t = voir(R, P, "https://lima.dife.gov.bd/bn/public-report/establishment-grading", menu=600); forme(R, t); print("     ajax :", re.findall(r"""["'](https?://lima[^"']*(?:grading|data|list|search|establish)[^"']*)["']""", t)[:10], re.findall(r"wire:snapshot", t)[:2], len(re.findall("<option", t)), flush=True)
    for u in ("https://bppa.gov.bd/contract-award/contract-award-list.html", "https://bppa.gov.bd/noa-award/noa-award-list.html"):
        t = voir(R, P, u, liens=r"page=\d+|award.*details|award-\d+", n=30); forme(R, t)
        print("     ", re.findall(r"page=(\d+)", t)[-3:], [R.masque(x) for x in re.findall(r"(?is)<h[3-6][^>]*>(.*?)</h", t)[:4]], flush=True)
    t = voir(R, P, "https://mappedinbangladesh.org/", liens="map|api|data")
    print("     clés JSON :", {k: v for k, v in __import__("collections").Counter(re.findall(r'\\"([a-zA-Z_]{2,40})\\":', t)).most_common(40)}, flush=True)
    for q in dict.fromkeys(re.findall(r"/_next/static/chunks/app/[^\"' \\]+\.js", t)):
        try:
            c, e, b = P.lire("https://mappedinbangladesh.org" + q, timeout=60); print(f"     {q[-60:]} {c} {len(b)} ; ", sorted(set(re.findall(r"""["'`]((?:https?:)?/[\w./:-]*(?:api|factor|export|download|csv|json)[\w./:?=&-]*)""", b.decode("utf8", "replace"))))[:15], flush=True)
        except R.Refus as x:
            print("     ", x); break
    t = voir(R, P, "https://www.bgmea.com.bd/page/member-list", liens=r"page=\d+|member", n=8); forme(R, t); print("     ", re.findall(r"page=(\d+)", t)[-3:])
    t = voir(R, P, "https://basis.org.bd/public/js/frontend_app.js"); print("     api :", sorted(set(re.findall(r"""["'`](/?(?:api|get|member)[\w/-]{3,60})""", t)))[:40], flush=True)
    for q in ("company", "companies", "factory", "license", "exporters", "e-gp", "enterprise", "industry"):
        t = voir(R, P, "https://data.gov.bd/search/type/dataset?query=" + q, liens=r"/dataset/", n=25)
    t = voir(R, P, "https://data.gov.bd/dataset", liens=r"/dataset/", n=60, menu=2500)
    voir(R, P, "https://data.gov.bd/api/download/?id=c787e420-dbac-4258-aafe-152d3c1d50bc")
    for h in ("app.roc.gov.bd", "roc.gov.bd", "www.eprocure.gov.bd", "bida.gov.bd", "dife.gov.bd", "dgda.gov.bd", "btrc.gov.bd", "idra.org.bd", "mra.gov.bd", "ngoab.gov.bd", "epb.gov.bd", "bscic.gov.bd", "www.cse.com.bd", "vat.gov.bd"):
        robots(R, h)
