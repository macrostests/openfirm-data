"""Salvador : essais des sources officielles."""
import html as H, io, json, re, urllib.parse


def sonde(R):
    P = R.Poli()
    T = "https://transparencia.gob.sv"
    def page(u, n=0, motif=None):
        try:
            c, e, b = P.lire(u, timeout=60)
        except R.Refus as x:
            print("REFUS", u[:120], x); return b""
        except Exception as x:
            print("ERR", u[:120], type(x).__name__, str(x)[:120]); return b""
        t = b.decode("utf8", "replace")
        ti = re.search(r"<title[^>]*>(.*?)</title>", t, re.S)
        print("==", c, len(b), str(e.get("Content-Type"))[:50], str(e.get("Content-Disposition"))[:120], u[:150], "|", H.unescape(ti.group(1)).strip()[:80] if ti else "")
        if n:
            for a, x in re.findall(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', t, re.S)[:n]:
                x = H.unescape(re.sub(r"<[^>]+>|\s+", " ", x)).strip()
                if motif is None or re.search(motif, a + " " + x, re.I):
                    print("   ", a[:140], "|", x[:100])
        return b
    page(T + "/", 60)
    page(T + "/institutions/cnr", 120)
    page(T + "/institutions/minec", 120)
    for d in ("minec/documents/449367", "minec/documents/308886", "minec/documents/296677", "minec/documents/307235", "minec/documents/433826", "minec/documents/425292", "minec/documents/440066", "conamype/documents/398805", "cnr/documents/299622", "cnr/documents/446190", "cnr/documents/366464", "cnr/documents/575412", "cnr/documents/299659"):
        b = page(f"{T}/institutions/{d}/download")
        if b[:4] == b"%PDF":
            import subprocess
            open("/tmp/a.pdf", "wb").write(b); s = subprocess.run(["pdftotext", "-l", "2", "-layout", "/tmp/a.pdf", "-"], capture_output=True, text=True)
            print("    ", re.sub(r"\s+", " ", s.stdout)[:500])
    for u in ("https://www.cnr.gob.sv/", "https://www.e.cnr.gob.sv/", "https://www.mh.gob.sv/", "https://transparencia.mh.gob.sv/", "https://onec.bcr.gob.sv/", "https://www.digestyc.gob.sv/", "https://www.comprasal.gob.sv/", "https://dinac.gob.sv/", "https://www.siget.gob.sv/", "https://www.ssf.gob.sv/", "https://www.srs.gob.sv/", "https://exporta.gob.sv/", "https://www.bcr.gob.sv/", "https://www.defensoria.gob.sv/", "https://www.medicamentos.gob.sv/", "https://datos.gob.sv/", "https://www.diariooficial.gob.sv/", "https://dgehm.gob.sv/", "https://www.insafocoop.gob.sv/", "https://www.conamype.gob.sv/"):
        page(u, 150, r"directori|listad|registr|empresa|sociedad|estableci|proveed|datos|contribuy|padr|agente|consult|matr")
