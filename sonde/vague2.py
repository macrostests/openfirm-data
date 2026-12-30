"""Sonde : guide public des comptes numériques finlandais, codes et libellés."""
import io, re, urllib.request, zipfile
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
for u in ("https://www.xbrl.org/wp-content/uploads/sites/17/2020/04/soveltajan_ohjeet_PRHn_iXBRL_raportointiin_update.docx",):
    try:
        b = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read()
    except Exception as e:
        print("##", type(e).__name__, getattr(e, "code", "")); continue
    x = zipfile.ZipFile(io.BytesIO(b)).read("word/document.xml").decode()
    t = re.sub(r"<w:p[ >]", "\n<", x); t = re.sub(r"<[^>]+>", "", t); L = [l.strip() for l in t.split("\n") if l.strip()]
    print("## lignes", len(L), "codes", len(re.findall(r"x\d{3,4}", t)))
    for i, l in enumerate(L):
        if re.search(r"fi_MC|:x\d{2,4}|(?i:liikevaihto|taksonomia)", l):
            print("##", i, " / ".join(L[max(0, i - 1):i + 2])[:300])
