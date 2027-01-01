import re, html, json, urllib.parse


def montre(P, R, u, motif=None, n=40, maxi=3_000_000, data=None, entetes=None, txt=300):
    try:
        c, e, b = P.lire(u, data=data, entetes=entetes, timeout=60, maxi=maxi)
    except Exception as x:
        print(f"## {u} : {type(x).__name__} {str(x)[:150]}", flush=True); return b""
    t = b.decode("utf-8", "replace"); k = re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", t))
    print(f"## {u} : {c} {e.get('Content-Type')} {len(b)} o ; {html.unescape(k[:txt])}", flush=True)
    H = [urllib.parse.urljoin(u, html.unescape(h)) for h in re.findall(r'(?i)(?:href|src|action)=["\']([^"\'#]+)', t)]
    H = [h for h in dict.fromkeys(H) if not re.search(r"(?i)\.(css|js|png|jpe?g|svg|woff2?|ico|webp)(\?|$)|facebook|twitter|linkedin|youtube|/feed/|wp-json|oembed", h)]
    if motif:
        H = [h for h in H if re.search(motif, h)]
    print("   liens", len(H), [h[:140] for h in H[:n]], flush=True)
    return b


def sonde(R):
    P = R.Poli()
    for c in ("ml", "mr"):
        try:
            R.r2().download_file("openfirm-site", f"_state/europe/{c}/entreprises.parquet", "/tmp/a.parquet"); d = R.pd.read_parquet("/tmp/a.parquet")
            print(c, len(d), d["source"].value_counts().head(12).to_dict(), d["statut"].value_counts().to_dict(), flush=True)
        except Exception as e:
            print(c, type(e).__name__, str(e)[:100])
    for u in ("https://www.dgi.gouv.ml/", "https://apimali.gov.ml/", "https://www.instat-mali.org/", "https://instat-mali.org/", "https://www.dgmp.gouv.ml/", "https://dgmp.gouv.ml/", "https://www.armds.gouv.ml/", "https://armds.ml/", "https://sgg-mali.ml/", "https://www.ccim.ml/", "https://www.ccimmali.org/", "https://amrtp.ml/", "https://data.gouv.ml/",
              "https://mali.revenuedev.org/", "https://portals.landfolio.com/mali/", "https://itie.ml/", "https://www.ohada.com/", "https://www.fichiernationalrccm.ml/",
              "https://creationentreprise.mr/", "https://www.guichetunique.mr/", "https://impots.gov.mr/", "https://www.impots.gov.mr/", "https://armp.mr/", "https://www.armp.mr/", "https://cncmp.mr/", "https://cnmp.mr/", "https://marchespublics.gov.mr/", "https://portals.landfolio.com/mauritania/", "https://itie.mr/", "https://ansade.mr/", "https://www.cciam.mr/", "https://chambredecommerce.mr/", "https://www.bcm.mr/", "https://are.mr/", "https://apim.gov.mr/", "https://www.investmauritania.gov.mr/", "https://commerce.gov.mr/", "https://registrecommerce.mr/", "https://msgg.gov.mr/", "https://justice.gov.mr/",
              "https://www.oapi.int/", "https://oapi.int/bopi/"):
        montre(P, R, u, n=45)
