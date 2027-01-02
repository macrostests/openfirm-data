import re


def voir(P, R, u, maxi=None, n=300, liens=None):
    try:
        c, e, b = P.lire(u, maxi=maxi)
    except Exception as x:
        print("--", u, type(x).__name__, str(x)[:160]); return b""
    t = b.decode("utf-8", "replace"); print("--", u, c, len(b), e.get("Content-Type"), re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", t, flags=re.S))[:n])
    if liens:
        L = list(dict.fromkeys(x for x in re.findall(r"""(?:href|src|action)=["']([^"']+)""", t) if re.search(liens, x, re.I))); print("   liens", len(L), L[:45])
    return b


def sonde(R):
    P = R.Poli()
    voir(P, R, "https://www.nebraska.gov/government/open-data", n=100, liens="^http|csv|xls|data|download")
    voir(P, R, "https://dol.nebraska.gov/conreg", n=600, liens="search|export|list|report")
    voir(P, R, "https://www.nebraska.gov/hhs/lists/", n=900, liens=".")
    voir(P, R, "https://nda.nebraska.gov/records/index.html", n=300, liens="xls|csv|pdf|list|record")
    voir(P, R, "https://lcc.nebraska.gov/node/52", n=500, liens="xls|csv|search|roster|lookup")
    voir(P, R, "https://nadc-e.nebraska.gov/PublicSite/DataDownload.aspx", n=500, liens="zip|csv")
    voir(P, R, "https://statecontracts.nebraska.gov/", n=400, liens="download|search|csv|xls")
    voir(P, R, "https://statespending.nebraska.gov/", n=400, liens="download|csv|xls|zip|vendor")
    for h in ("https://dol.nebraska.gov/conreg/Search", "https://www.nebraska.gov/sos/corp/corpsearch.cgi", "https://business.nebraska.gov/"):
        try:
            print(h, "permis", R.permis(h))
        except Exception as x:
            print(h, type(x).__name__)
    voir(P, R, "https://catalog.data.gov/api/3/action/package_search?rows=0&q=nebraska+business+license", n=300)
