"""Bhoutan : essais de sources officielles."""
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
    def inertia(u):
        try:
            c, e, b = P.lire(u, timeout=90)
        except Exception as x:
            print("##", u, type(x).__name__, str(x)[:100]); return None
        t = b.decode("utf-8", "replace"); m = re.search(r'data-page="([^"]+)"', t); print("##", u, c, len(b), bool(m))
        if m:
            import json
            j = json.loads(H.unescape(m.group(1))); print("  ", j.get("component"), json.dumps(j.get("props"))[:2500]); return j
        print(txt(t)[:600])
    inertia("https://services.bhutan.travel/search/dashboard")
    import subprocess
    for u in ("Defunct-List-Final.pdf", "Public-Notice-for-Defunct-Companies-May-9th-2025-1.pdf", "Updated-Public-Notice-for-Defunct-Companies-18th-April2025.pdf", "Public-Notice-for-Defunct-Companies-4th-April2025-3.pdf"):
        try:
            c, e, b = P.lire("https://www.cra.gov.bt/wp-content/uploads/2026/04/" + u)
            subprocess.run("which pdftotext >/dev/null || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); open("/tmp/a.pdf", "wb").write(b)
            t = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace"); print("##", u, c, len(b), len(t), t.count("\n"), t.count("\f")); print(t[:1800]); print("...", t[-500:])
        except Exception as x:
            print(u, type(x).__name__, x)
    voir(P, R, "https://www.cra.gov.bt/announcements/", 60, mot="upload|page")
    voir(P, R, "https://www.egp.gov.bt/Terms.jsp", 5, texte=2500)
    b = voir(P, R, "https://www.egp.gov.bt/resources/common/ContractListing.jsp", 5, texte=1500).decode("utf-8", "replace")
    for f in re.findall(r"(?is)<(?:form|input|select)\b[^>]*>", b)[:60]:
        print("  F", f[:220])
    print("  ajax", re.findall(r"""(?is)\$\.(?:post|ajax|get)\(.{0,500}""", b)[:4])
    for h, l in (("http://ezotin.bcta.gov.bt/", None), ("https://members.bcci.org.bt/", None), ("https://system.cra.gov.bt/", None), ("https://ibls.systems.gov.bt/", None)):
        b = voir(P, R, h, 30, texte=500).decode("utf-8", "replace")
        for s in re.findall(r'src="([^"]+\.js[^"]*)"', b):
            if not s.startswith("http") and re.search("main|index|app", s):
                js(P, R, urllib.parse.urljoin(h, s), "api|list|public|contract|dashb|verif|member|http")
