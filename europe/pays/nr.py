"""Nauru : avis de la Gazette (licences commerciales), site du gouvernement. PacLII refuse (403) : ne pas le lire, sous aucune de ses adresses."""
import re


def voir(P, u, n=700, tous=False, m=60):
    try:
        c, e, b = P.lire(u, timeout=60); t = b.decode("utf8", "replace")
        print("==", u, c, len(b), e.get("Content-Type"), e.get("Last-Modified"))
        if b[:4] == b"%PDF":
            return b
        x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style|header|nav).*?</\1>", " ", t))); i = max(0, x.find("Skip to"))
        print("  ", x[i:i + n]); L = list(dict.fromkeys(re.findall(r'(?i)(?:href|src)="([^"#]+)"', t)))
        print("  ", len(L), "liens", [l for l in L if tous or re.search(r"(?i)\.pdf|xls|csv|docx|regist|licen|compan|member|director|gazet|notice|publication|accommod", l)][:m])
        return t
    except Exception as x:
        print("==", u, type(x).__name__, str(x)[:200])


def outil():
    import subprocess
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def texte(b):
    import subprocess
    open("/tmp/nr.pdf", "wb").write(b)
    return subprocess.run(["pdftotext", "-layout", "/tmp/nr.pdf", "-"], capture_output=True).stdout.decode("utf8", "replace")


G = "https://www.nauru.gov.nr/government-information-office/government-gazette/gazette-%d.aspx"


def liens(P, an):
    import html, urllib.parse
    c, e, b = P.lire(G % an, timeout=90); t = b.decode("utf8", "replace")
    return c, t, list(dict.fromkeys((urllib.parse.urljoin(G % an, html.unescape(u)), re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", html.unescape(x))).strip()) for u, x in re.findall(r'(?is)<a [^>]*href="([^"#]+)"[^>]*>(.*?)</a>', t) if re.search(r"(?i)\.(pdf|docx?)|/media/", u)))


def sonde(R):
    import urllib.parse
    outil(); P = R.Poli(); T = []
    for an in (2024, 2025, 2026):
        c, t, L = liens(P, an); print("==", an, c, len(t), len(L), L[:12], L[-4:]); T += L[:3] + L[len(L) // 2:len(L) // 2 + 2]
    for u, x in T:
        u = urllib.parse.quote(u, safe=":/%?=&(),'")
        try:
            c, e, b = P.lire(u, timeout=200); t = texte(b) if b[:4] == b"%PDF" else ""
            print("--", u[-90:], c, len(b), "texte", len(t), "pages", t.count("\f"), "| avis licence", len(re.findall(r"(?i)business licen", t)), len(re.findall(r"(?i)corporation", t)), repr(re.sub(r"\s+", " ", t[:300])))
        except R.Refus as x:
            print("REFUS", x); break
    for q in ["https://www.nauru.gov.nr/government/departments/department-of-justice-and-border-control/business-registration,-business-licensing,-security-licensing,-import-licensing-and-beneficial-ownership-division.aspx", "https://www.nauru.gov.nr/government/departments/department-of-justice-and-border-control/corporations,-partnership,-associations-and-trust-registration-division.aspx"]:
        voir(P, q, 2500, True, 130)
    voir(P, "https://cookislands.travel/where-to-stay", 1500, True, 120); voir(P, "https://mtcic.gov.ki/publication/", 1500)
