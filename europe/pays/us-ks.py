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
    P = R.Poli(); B = "https://sos.ks.gov/publications/"
    for h in ("https://sos.ks.gov", "https://www.sos.ks.gov", "https://kssos.org"):
        r = R.robots(h + "/robots.txt"); print(h, "refus", r.refus, "délai", r.delai, [(ok, m.pattern) for _, ok, m in r.regles][:25], R.permis(h + "/publications/Register/Volume-43/Issues/Issue-43/10-24-24-52590.html"), R.permis(h + "/eforms/BusinessEntity/Search.aspx"))
    b = voir(P, R, B + "Register/Volume-43/Issues/Issue-43/10-24-24-52590.html", n=100).decode("utf-8", "replace")
    i = b.find("Domestic"); print(b[i - 300:i + 1500]); print("balises", {k: b.count(k) for k in ("<p", "<br", "<li", "<td")})
    voir(P, R, B + "kansas-register.html", liens="register|volume")
    voir(P, R, B + "Register/Volume-43/Issues/Issue-43.html", n=300, liens="issue")
    voir(P, R, B + "Register/Volume-43/Volume-43.html", n=300, liens="issue")
    voir(P, R, B + "Register/Volume-43/Issues/Issue-43/", n=300, liens="html")
    voir(P, R, "https://www.kdor.ks.gov/Apps/LiquorLicensee/Active.aspx", liens="xls|csv|export|aspx")
    voir(P, R, "https://kanview.ks.gov/", liens="download|vendor|data")
    voir(P, R, "https://data-wichita.opendata.arcgis.com/api/feed/dcat-us/1.1.json", n=50)
