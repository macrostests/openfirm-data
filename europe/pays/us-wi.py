"""Wisconsin : listes officielles gratuites de l'État, réunies à la base fédérale. Le registre du DFI est sous captcha (fichier complet payant)."""
import io, json, re


def sonde(R):
    P = R.Poli(); pd = R.pd
    def voir(u, maxi=None, **k):
        try:
            c, e, b = P.lire(u, maxi=maxi, **k); print("==", u[:150], c, e.get("content-type"), e.get("content-length"), len(b), flush=True); return b
        except Exception as x:
            print("==", u[:150], type(x).__name__, str(x)[:150], flush=True); return b""
    b = voir("https://revenue.wi.gov/Pages/OnlineServices/WAI-Search.aspx").decode("utf-8", "replace")
    print([x for x in re.findall(r'(?:src|href)="([^"]+)"', b) if re.search(r"(?i)wai|grant|\.json|\.csv", x)][:20])
    for s in re.findall(r"(?s)<script[^>]*>(.*?)</script>", b):
        if re.search(r"(?i)grantee|sub-?recipient|\.json|\.csv", s):
            print("SCRIPT", len(s), re.sub(r"\s+", " ", s)[:2500])
    print(re.findall(r"""["'][^"' ]*\.(?:json|csv|txt)[^"' ]*["']""", b)[:10])
    for u in ("https://datcp.wi.gov/Documents/LicensedFacilitiesRetail.csv", "https://data.milwaukee.gov/api/3/action/package_show?id=liquorlicenses"):
        print(voir(u, 2500).decode("utf-8", "replace")[:1500])
    for u in ("https://www.revenue.wi.gov/DORReports/prmitlst.xlsx", "https://www.revenue.wi.gov/DORReports/beer-permit-list.xlsx"):
        b = voir(u)
        if b[:2] == b"PK":
            for n, d in pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str).items():
                print(n, d.shape, d.head(4).values.tolist())
    print(voir("https://openbook.wi.gov/")[:1500])
    b = voir("https://dfi.wi.gov/Documents/BusinessServices/BusinessEntities/20261130EndOfMonthEntityCounts.pdf")
    if b[:4] == b"%PDF":
        try:
            import pypdf; print("\n".join(p.extract_text() for p in pypdf.PdfReader(io.BytesIO(b)).pages)[:1800])
        except Exception as x:
            print(type(x).__name__, x)
    for u in ("https://www.sco.wisc.edu/parcels/data/", "https://services3.arcgis.com/n6uYoouQZW75n5WI/arcgis/rest/services/Wisconsin_Statewide_Parcels/FeatureServer/0?f=json"):
        b = voir(u).decode("utf-8", "replace"); print(re.findall(r'href="([^"]+(?:zip|csv|FeatureServer)[^"]*)"', b)[:15], re.sub(r"<[^>]+>|\s+", " ", b)[:1200])
