"""Libye : essais."""
import json, re, io, subprocess, urllib.parse


def sonde(R):
    P = R.Poli(); vu = set()
    subprocess.run("which pdftotext || (sudo apt-get update -qq; sudo apt-get install -y -qq poppler-utils)", shell=True, capture_output=True)
    def q(u): return urllib.parse.quote(urllib.parse.unquote(u), safe=":/?&=%,+")
    def t(u, n=1500, motif=None, N=80):
        try:
            c, e, b = P.lire(q(u), timeout=60); s = b.decode("utf8", "replace").replace("\0", "")
        except Exception as x:
            print("##", u, type(x).__name__, str(x)[:200]); return ""
        x = re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", s))
        print("##", urllib.parse.unquote(u), c, e.get("content-type"), len(b), "|", x[:n])
        L = sorted({urllib.parse.urljoin(u, h) for h in re.findall(r"""(?:href|src|action)=["']([^"'#]+)""", s) if not re.search(r"\.(css|js|png|jpe?g|svg|woff2?|ico|webp)(\?|$)", h)} - vu); vu.update(L)
        if motif is not None:
            L = [h for h in L if re.search(motif, urllib.parse.unquote(h))]; print("   liens", len(L)); [print("   ", urllib.parse.unquote(h)[:200]) for h in L[:N]]
        return s
    E = "https://es.eidc.gov.ly/service/"
    t("https://es.eidc.gov.ly/", 10, "zzz")
    for u in ("البحث-عن-اسماء-الشركات-المقيده", "التحقق-من-الرقم-الآلي-الموحد-الخاص-بالشركات", "الاستعلام-عن-رقم-رخصة-فردية", "قرارات-ونماذج-الوكالات-التجارية", "منظومة-التأمين"):
        t(E + u + "/", 2500, "")
    W = "https://economy.gov.ly/"
    t(W, 10, "zzz")
    for u in ("joint-companies", "digital-services/platforms", "digital-services/platforms/unified-economic-number", "digital-services/platforms/commercial-agencies", "digital-services/platforms/misurata-chamber", "digital-services/platforms/foreign-company-branches", "entities/commercial-registry", "entities/chambers-of-commerce", "foreign-companies-license", "reports", "reports/statistical"):
        t(W + u, 2500, "")
    for u in ("https://ca.eidc.gov.ly/", "https://gucc.ly/", "https://eidc.gov.ly/", "https://fda.ly/", "https://lsm.ly/", "https://cca.gov.ly/ar"): t(u, 400, "")
    s = t("https://cbl.gov.ly/", 10, "cbl", 150); print(re.findall(r'api\.w\.org/"[^>]*', s))
    try:
        for u in ("https://cbl.gov.ly/micifaf/2021/11/28Oct-3Nov2021.pdf", "https://cbl.gov.ly/en/wp-content/uploads/sites/4/2025/02/Details-of-Accepted-Coverage-Requests-for-Companies-and-Factories-from-01-Nov-2024-to-20-Feb-1.pdf", q("https://cbl.gov.ly/micifaf/2023/11/اعتمادات-من-3-حتى-8-نوفمبر-2023-1.pdf")):
            c, e, b = P.lire(u); print(c, len(b)); open("/tmp/a.pdf", "wb").write(b)
            print(subprocess.run("pdfinfo /tmp/a.pdf; pdftotext -layout -l 1 /tmp/a.pdf - | head -25", shell=True, capture_output=True, text=True).stdout)
    except Exception as x: print(x)
