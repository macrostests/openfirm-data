"""Californie (us-ca) : essais des sources ouvertes."""


def sonde(R):
    import re
    P = R.Poli()

    def voir(u, n=600, maxi=None, **k):
        try:
            c, e, b = P.lire(u, maxi=maxi, **k); print("##", u[:150], c, e.get("Content-Type"), e.get("Content-Length"), e.get("Last-Modified"), len(b)); print(b[:n].decode("utf-8", "replace")); return b
        except Exception as x:
            print("##", u[:150], type(x).__name__, str(x)[:200]); return b""
    G = "https://raw.githubusercontent.com/datadesk/california-business-entities/master/"
    voir(G + "README.md", 4000); voir(G + "LICENSE", 1200); voir(G + "unzip.sh", 800)
    for f in ("corporations.tar.bz2.partaa", "corporations.tar.bz2partaa", "llcs.tar.bz2.partaa", "llcs.tar.bz2partaa"):
        voir(G + f, 0, maxi=1000)
    h = voir("https://github.com/datadesk/california-business-entities", 0).decode("utf-8", "replace"); print(sorted(set(re.findall(r'"path":"([^"]+)"', h)))[:30], re.findall(r'"defaultBranch":"[^"]+"', h)[:1])
    voir("https://www.ftb.ca.gov/file/business/types/charities-nonprofits/Revoked-list-combined.csv", 400, maxi=3000)
    voir("https://oag.ca.gov/sites/all/files/agweb/pdfs/charities/reports/charities-may-not-operate.csv", 800, maxi=3000)
    for u in ("https://oag.ca.gov/conditions", "https://www.cslb.ca.gov/OnlineServices/DataPortal/ContractorList", "https://www.abc.ca.gov/licensing/licensing-reports/", "https://dca.ca.gov/data"):
        t = voir(u, 0).decode("utf-8", "replace"); print(re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", t, flags=re.S))[:900]); print(re.findall(r'href="([^"]+\.(?:csv|zip|xlsx?))"', t)[:15])
