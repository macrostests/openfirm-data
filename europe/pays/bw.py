"""Botswana : listes officielles publiées."""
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
        R.r2().download_file("openfirm-site", "_state/europe/bw/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet"); print("BASE", len(a), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict())
    except Exception as x:
        print("BASE", type(x).__name__, str(x)[:100])
    P = R.Poli()
    for u in """https://www.ppra.co.bw/ https://ppra.org.bw/ https://www.ppadb.co.bw/ https://ipms.ppadb.co.bw/ https://www.burs.org.bw/ https://www.bse.co.bw/ https://nbfira.org.bw/node/359 https://www.bankofbotswana.bw/ https://www.bocra.org.bw/ https://www.bera.co.bw/ https://www.statsbots.org.bw/ https://www.botswanatourism.co.bw/ https://www.bitc.co.bw/ https://www.bomra.co.bw/ https://www.bqa.org.bw/ https://www.hrdc.org.bw/ https://www.bica.org.bw/ https://www.competitionauthority.co.bw/ https://www.lea.co.bw/ https://www.bobstandards.bw/ https://www.erb.org.bw/ https://www.bb.org.bw/ https://botswana.opendataforafrica.org/ https://portals.landfolio.com/botswana/ https://gov.bw/parastatals""".split():
        try:
            c, e, b = P.lire(u, timeout=40); h = b.decode("utf-8", "replace"); L = _lie(h, u); t = re.search(r"(?is)<title[^>]*>(.*?)</title>", h)
            print("==", u, c, len(b), (t.group(1).strip()[:70] if t else ""), "| wp" if "wp-content" in h else "")
            for k, v in list(L.items())[:45]:
                print("   ", v, "->", k[:170])
        except Exception as x:
            print("==", u, type(x).__name__, str(x)[:110])
