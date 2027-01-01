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
    U = "https://api.usaspending.gov/api/v2/search/spending_by_category/recipient/"
    import io, subprocess, time, zipfile
    subprocess.run("which pdftotext >/dev/null || sudo apt-get install -y -qq poppler-utils >/dev/null 2>&1", shell=True)
    def pdf(u, n=22):
        b = page(u); open("/tmp/a.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf8", "replace")
        L = [x for x in t.split("\n") if x.strip()]; print("  lignes", len(L), "pages", t.count("\f")); print("\n".join(x[:230] for x in L[:n] + L[len(L) // 2:len(L) // 2 + 8]))
    b = page("https://clb.guam.gov/contractors-listing/", 0).decode("utf8", "replace")
    K = [x.replace("&#038;", "&") for x in dict.fromkeys(re.findall(r'href=[\'"]([^\'"]+)[\'"]', b)) if re.search(r"\.(pdf|xlsx?|csv)|docs\.google|drive|202[67]", x, re.I)]; print(K)
    i = b.find("2027 CONTRACTOR"); print(b[i - 700:i + 300])
    for u in [x for x in K if re.search("list|contractor", x, re.I)][:3]:
        pdf(u)
    for u in ("https://www.guamtax.com/notices/TaxExemptforPublishingasofOct2026.pdf", "https://www.guamtax.com/rec/RealEstateDirectoryActiveExpiredInvalid_permanent.pdf", "https://www.investguam.com/wp-content/uploads/2025/docs/Website_Compliance%20Status%20Listing%202024%20UPDATE%2011.25.25.pdf", "https://www.cnmilicensing.gov.mp/wp-content/uploads/2026/08/BPL-COA-Corporation-List.pdf"):
        pdf(u)
    b = page("https://registrar.cnmi.gov/efs/", 0).decode("utf8", "replace"); print(re.findall(r'(?:iframe|script)[^>]+src=[\'"]([^\'"]+)', b)[:20], re.findall(r'https?://[^"\'\s<>]*(?:efs|portal|turnkey|search)[^"\'\s<>]*', b)[:15]); i = b.find("<body"); print(len(b), re.sub(r"\s+", " ", b[-3500:-500]))
    page("https://vessels.wcpfc.int/browse-rfv", motif="csv|export|xls|page=|flag")
    page("https://data.sba.gov/dataset", 60, "dataset|7a|504")
    b = page("https://www.dol.gov/sites/dolgov/files/ETA/oflc/pdfs/FY26Q4/CW-1_Disclosure_Data_FY2026_Q4.xlsx")
    d = R.pd.read_excel(io.BytesIO(b), dtype=str); print(len(d), list(d.columns)); k = [c for c in d.columns if "EMPLOYER" in c.upper()]; print({c: d[c].nunique() for c in k}); print(d[[c for c in k if re.search("NAME|CITY|FEIN|TRADE", c)][:5]].head(3).to_dict("records"))
    F = "https://datahub.transportation.gov/resource/kjg3-diqy.csv?" + urllib.parse.urlencode({"$select": "dot_number,legal_name,phy_city,phy_state,phy_zip", "$where": "phy_state in('GU','MP','AS','FM','TV')", "$limit": 50000})
    b = page(F); d = R.pd.read_csv(io.BytesIO(b), dtype=str); print(len(d), d["phy_state"].value_counts().to_dict())
    q = {"filters": {"recipient_locations": [{"country": "USA", "state": "GU"}], "time_period": [{"start_date": "2007-10-01", "end_date": "2026-12-31"}], "award_type_codes": ["A", "B", "C", "D", "02", "03", "04", "05", "07", "08", "09", "11"]}, "columns": [], "file_format": "csv"}
    b = page("https://api.usaspending.gov/api/v2/download/awards/", data=json.dumps(q).encode(), h={"Content-Type": "application/json"}); print(b[:1500])
    try:
        j = json.loads(b)
        for _ in range(25):
            time.sleep(20); s = json.loads(P.lire(j["status_url"])[2])
            if s["status"] in ("finished", "failed"): break
        print(s); b = page(j["file_url"]); z = zipfile.ZipFile(io.BytesIO(b))
        for i in z.infolist():
            if i.filename.endswith(".csv"):
                d = R.pd.read_csv(z.open(i), dtype=str, encoding_errors="replace", on_bad_lines="skip"); k = [c for c in d.columns if c.startswith("recipient")]; print(i.filename, len(d), {c: d[c].nunique() for c in k}, [c for c in d.columns if "business" in c])
    except Exception as x:
        print(type(x).__name__, str(x)[:300])
    n = 0
    for p in (20, 50, 90):
        q = {"filters": {"recipient_locations": [{"country": "USA", "state": "GU"}], "time_period": [{"start_date": "2007-10-01", "end_date": "2026-12-31"}]}, "limit": 100, "page": p}
        j = json.loads(P.lire(U, data=json.dumps(q).encode(), entetes={"Content-Type": "application/json"})[2]); print(p, len(j.get("results", [])), [x["name"] for x in j.get("results", [])[:12]], str(j)[:150] if "results" not in j else "")
