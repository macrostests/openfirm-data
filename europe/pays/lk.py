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
    for d in ("2012-01-27", "2026-12-18", "2006-06-02", "2009-03-06", "2016-05-13", "2020-01-17", "2013-05-10"):
        u = D + "/web/Gazette?date=" + d; b = v(u); t = b.decode("utf-8", "replace").replace('\\"', '"')
        i = t.find("initialData"); print("   ", d, len(t), t[i:i + (1800 if d == "2012-01-27" else 300)].replace("\n", " "))
        F = re.findall(r'"uploadedFile":"([^"]+)"', t); print("   ", len(F), F[:30], sorted(set(re.findall(r'"(?:section|partNo|language)":"([^"]+)"', t))), re.findall(r'"total":\d+', t)[:3])
        for f in F:
            if re.search(r"(?i)I[-_ ]*IIB.*E|IIB", f) and "E" in f:
                p = v(D + "/api/content-file-proxy?file=/" + f, 60000000)
                if p[:4] == b"%PDF":
                    open("/tmp/a.pdf", "wb").write(p); x = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True, text=True, errors="replace").stdout; q = x.split("\f"); print("   PDF", len(q), "pages", len(x), "numéros", len(set(re.findall(r"\b(?:P ?V|P ?B|GL|GA)[ .:/-]*\d{2,8}", x))))
                    print("\n".join(l[:200] for l in MAIL.sub("(x)", "\n".join(q[2:4])).split("\n") if l.strip())[:3500])
                break
