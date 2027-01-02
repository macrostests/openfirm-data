"""Indiana : fichiers de l'impôt foncier et mobilier des entreprises (Indiana Gateway), dépenses de l'État (Indiana Data Hub), débits d'alcool (ATC)."""
import io, re


def sonde(R):
    P = R.Poli()
    def page(u, **k):
        try:
            c, e, b = P.lire(u, **k); print("##", u[-90:], c, e.get("Content-Type"), e.get("Content-Length"), len(b)); return b
        except Exception as x:
            print("##", u[-90:], type(x).__name__, str(x)[:200])
    G = "https://gateway.ifionline.org/"
    b = page(G + "public/download.aspx")
    if b:
        h = b.decode("utf-8", "replace")
        for m in re.findall(r"(?s)<(?:form|input|select|button)[^>]*>", h):
            if "__VIEWSTATE\"" not in m and "VALIDATION" not in m: print("  ", m[:230])
        print("  liens", [x for x in re.findall(r'href="([^"]+)"', h) if re.search(r"(?i)download|zip|terms|disclaim|priv", x)][:30])
        print("  postback", sorted(set(re.findall(r"__doPostBack\([^)]*\)", h)))[:20])
        print("  options", re.findall(r'<option[^>]*value="([^"]*)"[^>]*>([^<]*)', h)[:45])
    b = page(G + "guides/downloads/property-file-documentation.xlsx")
    if b and b[:2] == b"PK":
        for n, d in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str).items():
            print("  feuille", n, d.shape)
            if re.search(r"(?i)pers|real|parcel", n): print("\n".join(" | ".join(str(v)[:45] for v in r if str(v) != "nan") for r in d.values.tolist()[:70]))
    b = page("https://secure.in.gov/ai/appfiles/atc-license-bulk/")
    if b: print("  ", re.sub(r"\s+", " ", re.sub(r"(?s)<(script|style).*?</\1>|<[^>]+>", " ", b.decode("utf-8", "replace")))[:1200], re.findall(r'href="([^"]+\.(?:csv|zip|xlsx?|txt)[^"]*)"', b.decode("utf-8", "replace"))[:20])
    D = "https://hub.mph.in.gov/"
    b = page(D + "api/3/action/package_list")
    if b: print(b.decode("utf-8", "replace")[:9000])
    b = page(D + "dataset/ae7baff7-69ec-410e-8554-7b5dbb712aa7/resource/fba6d6a1-a268-4cbe-9b27-77b3748c8485/download/vendor_2026q4.csv", maxi=3000)
    if b: print(b.decode("utf-8", "replace")[:900])
