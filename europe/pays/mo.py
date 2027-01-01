"""Macao : listes officielles de titulaires de licences."""
import re, json, subprocess, urllib.parse, html as H


def sonde(R):
    P = R.Poli()
    def lis(u, n=1200, **k):
        try:
            c, e, b = P.lire(u, **k); t = b.decode("utf-8", "replace"); print(f"\n## {u[:150]} : {c} {e.get('Content-Type')} {len(b)}", flush=True)
        except Exception as x:
            print(f"\n## {u[:150]} : {type(x).__name__} {str(x)[:120]}", flush=True); return b""
        if b[:4] != b"%PDF" and n:
            print("titre", re.findall(r"(?is)<title>(.*?)</title>", t)[:1], re.sub(r"\s+", " ", re.sub(r"(?s)<(script|style).*?</\1>|<[^>]+>", " ", t))[:n])
            L = [(urllib.parse.urljoin(u, h)[:130], re.sub(r"<[^>]+>|\s+", " ", x).strip()[:50]) for h, x in re.findall(r'(?is)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', t)]
            print("liens", len(L), [q for q in dict.fromkeys(L) if re.search(r"(?i)list|dataset|licen|名單|牌照|准照|商號|企業|公司|empres|xlsx|csv|cat/", q[0] + q[1])][:45])
        return b
    for u in ("https://data.gov.mo/", "https://data.gov.mo/Datasets", "https://api.data.gov.mo/", "https://dateno.io/registry/catalog/cdi00004953/", "https://www.io.gov.mo/cn/entities/priv/cat/industry", "https://www.io.gov.mo/cn/entities/priv/",
              "https://www.macaotourism.gov.mo/zh-hant/dining", "https://www.iam.gov.mo/", "https://www.dsscu.gov.mo/", "https://www.dsf.gov.mo/", "https://www.dsedt.gov.mo/", "https://www.ipim.gov.mo/", "https://www.dsal.gov.mo/", "https://www.ihm.gov.mo/", "https://www.amcm.gov.mo/", "https://www.dst.gov.mo/", "https://www.isaf.gov.mo/"):
        lis(u, 300)
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
    b = lis("https://www.gov.mo/zh-hant/wp-content/uploads/sites/4/2024/09/" + urllib.parse.quote("本澳持有私人保安執照之企業名單.pdf"))
    if b[:4] == b"%PDF":
        open("/tmp/a.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace"); print(t[:800])
