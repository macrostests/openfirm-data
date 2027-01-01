"""Mozambique : Boletim da República, série III (publications de sociétés)."""
import re, json, os, subprocess, urllib.parse


def sonde(R):
    P = R.Poli()
    def voir(u, motif=None, n=40, **k):
        try:
            c, e, b = P.lire(u, **k); t = b.decode("utf-8", "replace")
            print("==", u, c, e.get("Content-Type"), len(b), "|", (re.findall(r"(?is)<title[^>]*>(.*?)</title>", t) or [""])[0].strip()[:90], flush=True)
            L = list(dict.fromkeys(re.findall(r'(?:href|action|src)="([^"]+)"', t)))
            if motif is not None:
                print("   ", [x for x in L if re.search(motif, x)][:n])
            return t
        except Exception as x:
            print("==", u, type(x).__name__, str(x)[:150], flush=True)
    M = r"(?i)bolet|legisl|download|pesquis|consult|entidad|regist|serie"
    for u in ("https://www.portaldogoverno.gov.mz/", "https://www.portaldogoverno.gov.mz/por/Governo/Legislacao/Boletins-da-Republica", "https://www.portaldogoverno.gov.mz/por/Governo/Legislacao/Boletins-da-Republica/Boletins-da-Republica-2020",
              "https://portaldogoverno.gov.mz/", "https://www.imprensanacional.gov.mz/", "https://imprensanacional.gov.mz/", "https://www.inm.gov.mz/", "https://gazettes.africa/", "https://gazettes.africa/gazettes/mz", "https://gazettes.africa/gazettes/mz/2023", "https://archive.gazettes.africa/", "https://mozlii.org/", "https://africanlii.org/", "https://www.crel.gov.mz/", "https://crel.gov.mz/", "https://www.dnrn.gov.mz/", "https://dnrn.gov.mz/", "https://www.portaldocidadao.gov.mz/", "https://www.ebau.gov.mz/", "https://portals.landfolio.com/mozambique/en/", "https://www.ine.gov.mz/", "https://www.at.gov.mz/", "https://www.ufsa.gov.mz/", "https://www.anarme.gov.mz/", "https://www.inatur.org.mz/", "https://www.apiex.gov.mz/", "https://www.bvm.co.mz/"):
        voir(u, M)
    for u in ("https://www.portaldogoverno.gov.mz/por/content/download/12436/99699/version/1/file/BR_181_III_SERIE_2019.pdf",):
        try:
            c, e, b = P.lire(u, timeout=300); print("PDF", c, e.get("Content-Type"), len(b)); open("/tmp/a.pdf", "wb").write(b)
            subprocess.run("which pdftotext || sudo apt-get install -y -q poppler-utils", shell=True, capture_output=True)
            print(subprocess.run(["pdfinfo", "/tmp/a.pdf"], capture_output=True, text=True).stdout[-500:])
            t = subprocess.run(["pdftotext", "-f", "1", "-l", "60", "/tmp/a.pdf", "-"], capture_output=True, text=True).stdout
            print(len(t), "NUEL", len(re.findall("(?i)NUEL", t)), "Entidades Legais", len(re.findall(r"(?i)entidades\s+legais", t)), "ponto", len(re.findall("Está conforme", t)))
            for m in list(re.finditer("(?i)NUEL", t))[3:9]:
                print("---", re.sub(r"\n+", " / ", t[max(0, m.start() - 450):m.start() + 500]))
        except Exception as x:
            print("PDF", type(x).__name__, str(x)[:200])
