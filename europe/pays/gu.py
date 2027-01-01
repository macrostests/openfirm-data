# Guam (et essais communs aux territoires américains du Pacifique) : listes fédérales du domaine public


def sonde(R):
    import re, json, urllib.parse
    P = R.Poli()
    def page(u, n=60, motif=r"list|licens|contractor|corpor|business|regist|search|csv|xls|pdf|zip", data=None, h=None, maxi=None):
        try:
            c, e, b = P.lire(u, data=data, entetes=h, timeout=90, maxi=maxi)
        except Exception as x:
            print("##", u[:140], "|", type(x).__name__, str(x)[:150]); return b""
        print("##", u[:140], "|", c, e.get("Content-Type"), e.get("Content-Length"), len(b), b[:5])
        if b[:5].lower().startswith(b"<") or b"<html" in b[:3000].lower():
            t = b.decode("utf-8", "replace"); k = []
            for h_, x in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t, re.S):
                x = re.sub(r"<[^>]+>|\s+", " ", x).strip()[:60]
                if re.search(motif, h_ + x, re.I) and (h_, x) not in k:
                    k.append((h_, x))
            for q in k[:n]:
                print("   ", q[0][:170], "|", q[1])
        return b
    import io
    def pdf(u, n=25):
        b = page(u)
        try:
            import subprocess; open("/tmp/a.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf8", "replace")
        except Exception as x:
            print("pdftotext", type(x).__name__); return
        L = [x for x in t.split("\n") if x.strip()]; print("  lignes", len(L)); print("\n".join(x[:200] for x in L[:n]))
    def texte(b, n=1500):
        t = re.sub(r"(?s)<(script|style).*?</\1>", "", b.decode("utf8", "replace")); print(re.sub(r"<[^>]+>|\s+", " ", t).replace("  ", " ")[:n])
    b = page("https://clb.guam.gov/contractors-listing/", motif="."); texte(b, 3000); print(re.findall(r'(?:iframe|src)[^>]+(?:google|docs|airtable|pdf)[^>]+', b.decode("utf8", "replace"))[:8], b.count(b"<tr"))
    for u in ("https://www.guamtax.com/notices/TaxExemptforPublishingasofOct2026.pdf", "https://www.guamtax.com/rec/RealEstateDirectoryActiveExpiredInvalid_permanent.pdf", "https://www.investguam.com/wp-content/uploads/2025/docs/Website_Compliance%20Status%20Listing%202024%20UPDATE%2011.25.25.pdf", "https://www.cnmilicensing.gov.mp/wp-content/uploads/2026/08/BPL-COA-Corporation-List.pdf", "http://clb.guam.gov/wp-content/uploads/2025/08/Suspended-Contractors.pdf"):
        pdf(u)
    page("https://www.cnmilicensing.gov.mp/board-of-professional-licensing/", motif="list|coa|firm|corp")
    b = page("https://registrar.cnmi.gov/terms-and-conditions/", 0); texte(b, 7000); b = page("https://registrar.cnmi.gov/acceptable-use-policy/", 0); texte(b, 5000)
    b = page("https://registrar.cnmi.gov/efs/", motif="."); texte(b, 2500); page("https://registrar.cnmi.gov/resources/", motif="pdf|list|search")
    b = page("https://tvship.com/verifyreg"); texte(b, 1500); page("https://tor.tvship.com/")
    b = page("https://vessels.wcpfc.int/", motif="."); texte(b, 2500); print(re.findall(r"<(?:form|select|input)[^>]+>", b.decode("utf8", "replace"))[:25])
    b = page("https://data.sba.gov/", 40, "foia|7a|504|dataset|loan"); page("https://data.sba.gov/en/dataset/7-a-504-foia"); page("https://data.sba.gov/en/dataset/?q=504")
    b = page("https://www.dol.gov/agencies/eta/foreign-labor/performance", 0).decode("utf8", "replace")
    print("\n".join(sorted(set(re.findall(r'href="([^"]*(?:CW-?1|H-?2B|LCA|H-1B)[^"]*\.xlsx?)"', b)))))
    b = page("https://ordsext.epa.gov/FLA/www3/state_files/state_combined_gu.zip")
    import zipfile; z = zipfile.ZipFile(io.BytesIO(b))
    for i in z.infolist():
        d = R.pd.read_csv(z.open(i), dtype=str, encoding_errors="replace", on_bad_lines="skip"); print(i.filename, len(d), list(d.columns)); print(d.head(2).to_dict("records") if "ORGANIZ" in i.filename.upper() else "")
