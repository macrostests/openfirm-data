"""Malawi : essais de sources officielles (fournisseurs, entrepreneurs de la construction, journal officiel, licences)."""
import re, html as H, urllib.parse

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()


def voir(P, R, u, n=60, mot=None, texte=0):
    try:
        c, e, b = P.lire(u, timeout=50)
    except R.Refus as x:
        print("##", u, "REFUS", x); return b""
    except Exception as x:
        print("##", u, type(x).__name__, str(x)[:100]); return b""
    t = b.decode("utf-8", "replace") if b[:4] != b"%PDF" else ""; m = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
    L = list(dict.fromkeys((urllib.parse.urljoin(u, H.unescape(a).strip()), txt(s)[:80]) for a, s in re.findall(r"""(?is)<a\b[^>]*?href=["']([^"']+)["'][^>]*>(.*?)</a>""", t)))
    L = [l for l in L if not mot or re.search(mot, l[0] + " " + l[1])]
    print("##", u, c, len(b), e.get("Content-Type"), "|", (m.group(1).strip()[:90] if m else ""), "|", len(L), "liens")
    if texte or len(L) < 4:
        print("  texte", txt(t)[:texte or 400], "scripts", re.findall(r'src="([^"]+\.js[^"]*)"', t)[:6])
    for l in L[:n]:
        print("  ", l[0][:170], "|", l[1])
    return b


def js(P, R, u, mot=r"api|list|search|regis|tax|contract|compan|member"):   # chemins cités dans un script de site
    try:
        c, e, b = P.lire(u, timeout=90)
    except Exception as x:
        print("##", u, type(x).__name__, str(x)[:120]); return ""
    t = b.decode("utf-8", "replace"); print("## JS", u, c, len(b))
    S = list(dict.fromkeys(re.findall(r"""["'`]((?:https?://|/)[^"'`\s<>]{2,140})["'`]""", t))); print("  chemins", len(S), [s for s in S if re.search(mot, s, re.I)][:120])
    print("  base", re.findall(r"(?i)base_?url[\"']?\s*[:=]\s*[^,;}]{3,90}", t)[:8])
    return t


def robot(R, *sites):
    for s in sites:
        r = R.robots(s + "/"); print("robots", s, {k: str(v)[:700] for k, v in vars(r).items()})


def sonde(R):
    P = R.Poli()
    import subprocess
    t = ""
    for k in ("2692.005ade1e",):
        s = js(P, R, f"https://www.mra.mw/static/js/{k}.chunk.js", "."); print(s[:4000])
    b = P.lire("https://www.maneps.mw/")[2].decode("utf-8", "replace"); S = re.findall(r'(?:src|href)="(/_next/static/chunks/[^"]+\.js[^"]*)"', b); print(len(S), "scripts"); print("liens", sorted(set(re.findall(r'\\?"(?:href|url|link)\\?":\\?"([^"\\]{1,120})', b)))[:80])
    i = b.find("Registered Vendors"); print(re.sub(r"\s+", " ", b[i - 1500:i + 600]))
    vus = set()
    for s in dict.fromkeys(S):
        try:
            c, e, x = P.lire("https://www.maneps.mw" + s, timeout=60)
        except Exception as q:
            print(s, type(q).__name__); continue
        x = x.decode("utf-8", "replace")
        for m in re.finditer(r"(?i)vendors?[/\"`?]|registered-?vendor|supplier-?(?:list|director)|NEXT_PUBLIC|https?://[\w.-]*(?:maneps|ppda|perago)[\w./:-]*|terms", x):
            z = x[max(0, m.start() - 100):m.end() + 160].replace("\n", " ")
            if z[:60] not in vus and len(vus) < 60:
                vus.add(z[:60]); print(s[-22:], "..", z)
    for u in ("https://www.maneps.mw/robots.txt", "https://www.maneps.mw/about-us"):
        voir(P, R, u, 20, texte=1500)
    voir(P, R, "https://ppda.mw/general-resources?page=2", 30, mot="storage", texte=200)
    def pdf(u):
        c, e, b = P.lire(u.replace(" ", "%20")); open("/tmp/a.pdf", "wb").write(b); subprocess.run("which pdftotext >/dev/null || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        t = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace"); print("##", u, c, len(b), e.get("Last-Modified"), "pages", t.count("\f"), "lignes", t.count("\n")); return t
    for u in ("List of Registered Suppliers-October.pdf", "PPDA Training-List of MSMEs.pdf"):
        t = pdf("https://ppda.mw/storage/documents/resources/" + u); print("\n".join(l[:200] for l in t.split("\n")[:25]))
