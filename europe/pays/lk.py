"""Sri Lanka : listes officielles d'entreprises (exportateurs, pharmacies, fournisseurs de la Road Development Authority, agences de recrutement, Gazette)."""
import re, io, json, subprocess, html as H, urllib.parse, collections

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
MAIL = re.compile(r"[\w.+-]+@[\w.-]+|(?<!\d)(?:\+?94|0)[\d -]{8,12}\d")


def liens(b, u):
    t = b.decode("utf-8", "replace"); return [urllib.parse.urljoin(u, H.unescape(x)) for x in re.findall(r"""(?i)href\s*=\s*["']([^"'#]+)["']""", t)]


def sonde(R):
    P = R.Poli()
    def v(u, maxi=6000000):
        try:
            c, e, b = P.lire(u, maxi=maxi, timeout=90); print("##", c, len(b), e.get("Content-Type"), u[:170], flush=True); return b if c == 200 else b""
        except R.Refus as x:
            print("## REFUS", x, flush=True)
        except Exception as x:
            print("##", type(x).__name__, str(x)[:100], u[:120], flush=True)
        return b""
    D = "https://documents.gov.lk"
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
    u = D + "/web/gazettes"; b = v(u); t = b.decode("utf-8", "replace")
    for m in re.finditer(r"(?i)fetchDates|2026-12-25|weekly|gazetteType|dbTable|tableName|dateColumn|totalPages|apiUrl", t):
        print("   page", m.start(), t[max(0, m.start() - 200):m.start() + 300].replace("\n", " ")[:500]); 
    for k in sorted(set(re.findall(r"/_next/static/[\w./~-]+\.js", t))):
        x = v(D + k, 7000000).decode("utf-8", "replace")
        if "fetchDates" in x:
            i = x.index("fetchDates"); print("FETCHDATES", x[i - 3500:i + 6500].replace("\n", " ")[:10000].replace(";", ";\n"))
            i = x.index("TableDataAction"); print("TABLEDATA", x[i - 300:i + 200])
            for m in list(re.finditer(r"content-file-proxy", x))[:1]:
                print("TABLE", x[m.start() - 5000:m.start() + 300].replace(";", ";\n"))
    u = "https://applications.slbfe.lk/feb/feo/jsearchnew.asp"; b = v(u); t = b.decode("utf-8", "replace"); print("   slbfe", txt(t)[:600], re.findall(r"(?i)<(?:form|input|select|option)[^>]*>[^<]{0,40}", t)[:40])
