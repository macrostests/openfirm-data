"""Érythrée : annuaire minier de l'USGS (structure de l'industrie minière)."""
import importlib.util, os, re

U = ["https://pubs.usgs.gov/myb/vol3/2019/myb3-2019-eritrea.pdf", "https://pubs.usgs.gov/myb/vol3/2016/myb3-2016-eritrea.pdf"]


def pdf(b):
    import subprocess
    subprocess.run("which pdftotext >/dev/null || sudo apt-get install -y -qq poppler-utils", shell=True, check=True, stdout=subprocess.DEVNULL)
    open("/tmp/er.pdf", "wb").write(b); return subprocess.run(["pdftotext", "-layout", "/tmp/er.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")


def sonde(R):
    P = R.Poli()
    for u in U:
        try:
            c, e, b = P.lire(u); t = pdf(b); i = t.upper().rfind("STRUCTURE OF THE MINERAL"); print("==", u, c, len(t), i); print(t[max(0, i - 200):i + 6000])
        except Exception as x:
            print(type(x).__name__, str(x)[:150])
