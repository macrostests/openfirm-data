"""Cap-Vert : Boletim Oficial (INCV, boe.incv.cv) : avis de constitution des sociétés."""
import re, html


def txt(b):
    b = re.sub(r"(?is)<(script|style).*?</\1>", " ", b); return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", b))).strip()


def sonde(R):
    P = R.Poli(); pd = R.pd
    for cc in ("cv", "gw", "st"):
        try:
            R.r2().download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/a.parquet"); a = pd.read_parquet("/tmp/a.parquet")
            print(cc, len(a), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict(), list(a.columns))
        except Exception as e:
            print(cc, type(e).__name__, str(e)[:100])
    for u in ("https://boe.incv.cv/robots.txt", "https://boe.incv.cv/", "https://boe.incv.cv/Bulletins", "https://boe.incv.cv/Bulletins/Search", "https://boe.incv.cv/Home/Terms", "https://boe.incv.cv/Bulletins/Download/12747", "https://boe.incv.cv/Bulletins/Download/33971", "https://boe.incv.cv/Bulletins/DownloadAct?id=85160",
              "https://kiosk.incv.cv/", "https://incv.cv/", "https://portondinosilha.cv/", "https://www.portondinosilha.cv/", "https://portondinosilhas.gov.cv/", "https://www.efatura.cv/", "https://ine.cv/", "https://www.arap.cv/", "https://www.ecompras.cv/", "https://www.bcv.cv/", "https://dados.gov.cv/", "https://www.cvtradeinvest.com/", "https://www.igci.cv/",
              "https://www.gue.st/", "https://gue.gov.st/", "https://www.ine.st/", "https://www.anp-stp.gov.st/", "https://bcstp.st/", "https://www.cossil.st/", "https://impostos.financas.gov.st/", "https://www.cfe.gw/", "https://www.kontaktu.mef.gw/", "https://kontaktu.mef.gw/", "https://www.stat-guinebissau.com/", "https://armp.gw/"):
        try:
            c, e, b = P.lire(u, timeout=60); ty = e.get("Content-Type"); print("\n==", u, c, ty, len(b))
            if "pdf" in str(ty) or b[:4] == b"%PDF":
                open("/tmp/a.pdf", "wb").write(b); import subprocess
                print("pdftotext", subprocess.run("which pdftotext; pdftotext -layout /tmp/a.pdf /tmp/a.txt; wc /tmp/a.txt; pip list 2>/dev/null | grep -i pdf", shell=True, capture_output=True, text=True).stdout)
            else:
                x = b.decode("utf-8", "replace"); print(txt(x)[:500]); L = list(dict.fromkeys(re.findall(r'(?:href|src|action)="([^"#]+)"', x))); print(L[:70 if "incv" in u or "ndinos" in u else 35]); print(re.findall(r"<(?:input|select)[^>]*>", x)[:12])
        except Exception as e:
            print("\n==", u, type(e).__name__, str(e)[:160])
