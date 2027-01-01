"""Jordanie : essais sur les données ouvertes officielles et les listes publiques."""
import io, json, re, time, urllib.parse


def sonde(R):
    P = R.Poli()
    def page(u, n=300, timeout=45, motif=None, k=25):
        t = time.time(); u = urllib.parse.quote(u, safe=":/?&=%#+,;@")
        try:
            c, e, b = P.lire(u, timeout=timeout)
            x = b.decode("utf-8", "replace"); print("==", urllib.parse.unquote(u)[:160], c, e.get("Content-Type"), len(b), re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", x))[-n:] if n else "")
        except Exception as x:
            print("==", u[:160], type(x).__name__, str(x)[:200], round(time.time() - t, 1), "s"); return ""
        if motif:
            L = sorted({(urllib.parse.unquote(urllib.parse.urljoin(u, a))[:200], re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", z)).strip()[:60]) for a, z in re.findall(r'(?s)<a[^>]+href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', x)})
            for q in [q for q in L if re.search(motif, " ".join(q))][:k]:
                print("   ", q)
            print("   scripts", sorted(set(re.findall(r'src="([^"]+\.js[^"]*)"', x)))[:6], "api", sorted(set(re.findall(r'["\'](/?(?:api|wp-json|ajax)[^"\']{2,80})["\']', x)))[:10])
        return x
    page("https://jci.org.jo/", 0, motif=r".", k=90)
    page("https://www.zci.org.jo/", 0, motif=r"(?i)دليل|مصانع|directory|sector|قطاع|\.pdf|xls", k=40)
    page("https://ici.org.jo/", 0, motif=r".", k=60)
    page("https://www.jiec.com/", 0, motif=r".", k=40)
    page("https://www.jfdz.jo/", 0, motif=r".", k=40)
    page("https://jba.com.jo/دليل-الأعضاء/", 300, motif=r"(?i)page|member|عضو", k=10)
    page("https://www.cbj.gov.jo/AR/List/دليل_قطاع_التمويل-1", 300, motif=r"(?i)شرك|pdf|xls", k=20)
    x = page("https://www.jeagate.org/officesinq", 300, motif=r".", k=20); print(re.findall(r"(?s)<script[^>]*>(.*?)</script>", x)[-3:] and [s[:1500] for s in re.findall(r"(?s)<script[^>]*>(.*?)</script>", x)[-3:]])
    for h in ("https://jitoa.org/", "https://www.jitoa.org/", "https://jordanhotels.org/", "https://www.johotels.org/", "https://www.jra.jo/", "https://jordanexporters.org/", "https://www.jea.org.jo/", "https://www.jif.jo/", "https://www.jordanimporters.com/", "https://www.mol.gov.jo/", "https://www.moh.gov.jo/", "https://www.memr.gov.jo/", "https://emrc.gov.jo/", "https://www.ltrc.gov.jo/", "https://www.jcc.org.jo/", "https://jordanchamber.com/", "https://www.zarqachamber.com/", "https://www.aqabacci.org/", "https://aqabacc.com/", "https://www.visitjordan.com/", "https://www.jtcc.org.jo/", "https://jif.org.jo/", "https://www.jogate.org/", "https://www.jordanyp.com/", "https://www.moe.gov.jo/", "https://www.moa.gov.jo/", "https://www.mma.gov.jo/", "https://www.carc.gov.jo/", "https://www.jma.gov.jo/", "https://www.jvc.gov.jo/", "https://www.jsmo.gov.jo/", "https://www.dos.gov.jo/"):
        page(h, 0, motif=r"(?i)compan|director|members|شركات|أعضاء|اعضاء|منشآت|مكاتب|مرخص|منتسب", k=8)
    try:
        import subprocess
        open("/tmp/m.pdf", "wb").write(P.lire("https://www.jocc.org.jo/Docs/MDEEN.pdf")[2])
        import pypdf
        r = pypdf.PdfReader("/tmp/m.pdf"); print("MDEEN pages", len(r.pages), [r.pages[i].extract_text()[:300] for i in (0, 1, 2)])
    except Exception as x:
        print("MDEEN", type(x).__name__, x)
