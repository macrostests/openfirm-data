import re, html as H, io, urllib.parse


def _txt(x):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x)))).strip()


def _base(R, cc):
    try:
        R.r2().download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet")
        print("BASE", cc, len(a), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict(), a["id"].head(3).tolist())
    except Exception as e:
        print("BASE", cc, type(e).__name__, str(e)[:100])


def _voir(R, P, u, motif=r".", n=40, t=500):
    try:
        c, e, b = P.lire(u, timeout=60)
    except Exception as x:
        print("##", u, type(x).__name__, str(x)[:150]); return b""
    s = b.decode("utf-8", "replace"); print("##", u, c, e.get("Content-Type"), len(b), "|", _txt(s)[:t] if b[:4] != b"%PDF" else "pdf")
    L = []
    for l, z in re.findall(r"(?s)<a[^>]*href=[\"']([^\"']+)[^>]*>(.*?)</a>", s):
        if re.search(motif, l + " " + _txt(z)) and (l, _txt(z)[:60]) not in L:
            L.append((l[:160], _txt(z)[:60]))
    print("   liens", len(L), L[:n]); return b


def sonde(R):
    P = R.Poli(); _base(R, "sx"); G = "https://www.sintmaartengov.org"
    _voir(R, P, G + "/robots.txt")
    _voir(R, P, G + "/", r"(?i)gazette|landscourant|licen|business|tender|register", 60)
    for u in ("/government/Pages/National-Gazette.aspx", "/Pages/National-Gazette.aspx", "/Documents/Forms/AllItems.aspx", "/Ministries/Departments/Pages/Department-of-Economic-Licenses.aspx"):
        _voir(R, P, G + u, r"(?i)gazette|landscourant|pdf|xls|licen", 60)
    for u in ("/Documents/National%20Gazette/21%20Landscourant%2016%20augustus%202024.pdf", "/Documents/National%20Gazette/17%20Landscourant%2005%20augustus%202022.pdf"):
        b = _voir(R, P, G + u)
        if b[:4] == b"%PDF":
            open("/tmp/x.pdf", "wb").write(b); import subprocess
            subprocess.run("which pdftotext || (sudo apt-get update -qq; sudo apt-get install -y -qq poppler-utils)", shell=True, capture_output=True)
            t = subprocess.run(["pdftotext", "-layout", "/tmp/x.pdf", "-"], capture_output=True).stdout.decode(); print(len(t), t[:5000])
    _voir(R, P, "https://www.centralbank.cw/supervision/registers", r"(?i)regist|pdf|xls|institution", 60)
    _voir(R, P, "https://www.centralbank.cw/", r"(?i)regist|supervis|institution", 60)
    _voir(R, P, "https://www.shta.com/", r"(?i)member|director", 30)
