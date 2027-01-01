"""Eswatini : listes officielles publiées."""
import html as H, io, json, re, urllib.parse

MOTS = re.compile(r"(?i)licen[sc]|regist|regulat|supplier|contractor|director|operator|compan|member|list|entit|accredit|vendor|award|dealer|agent|establish|approved|download|publication|search|open.?data")


def _lie(h, u):
    S = {}
    for a, t in re.findall(r"""(?is)<a[^>]+href\s*=\s*["']([^"']+)["'][^>]*>(.*?)</a>""", h):
        t = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", t))).strip()[:70]; a = urllib.parse.urljoin(u, H.unescape(a).strip()).split("#")[0]
        if a.startswith("http") and (MOTS.search(a) or MOTS.search(t)):
            S.setdefault(a, t)
    return S


def sonde(R):
    try:
        R.r2().download_file("openfirm-site", "_state/europe/sz/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet"); print("BASE", len(a), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict())
    except Exception as x:
        print("BASE", type(x).__name__, str(x)[:100])
    P = R.Poli()
    for u in """https://www.cic.co.sz/ https://cic.org.sz/ https://esppra.co.sz/ https://www.sppra.co.sz/ https://www.ers.org.sz/ https://www.fsra.co.sz/ https://www.esccom.org.sz/ https://investeswatini.org.sz/ https://www.ese.co.sz/ https://www.centralbank.org.sz/ https://www.sera.org.sz/ https://www.esera.org.sz/ https://www.gov.sz/ https://business.gov.sz/ https://online.gov.sz/ https://www.thekingdomofeswatini.com/ https://www.swasa.co.sz/ https://business-eswatini.co.sz/ https://compco.co.sz/ https://www.eswatinitradeportal.org.sz/ https://www.swazitrade.com/ https://eswatini.opendataforafrica.org/ https://www.sedco.co.sz/ https://www.sia.co.sz/""".split():
        try:
            c, e, b = P.lire(u, timeout=40); h = b.decode("utf-8", "replace"); L = _lie(h, u); t = re.search(r"(?is)<title[^>]*>(.*?)</title>", h)
            print("==", u, c, len(b), (t.group(1).strip()[:70] if t else ""), "| wp" if "wp-content" in h else "")
            for k, v in list(L.items())[:45]:
                print("   ", v, "->", k[:170])
        except Exception as x:
            print("==", u, type(x).__name__, str(x)[:110])
