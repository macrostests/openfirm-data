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
    for cc in ("gu", "mp", "fm", "as", "tv"):
        print("base", cc, {k: v for k, v in (R.r2_json(f"{cc}/stats.json") or {}).items() if k in ("total", "actives", "source", "note", "lu_le")})
    # locaux
    for u in ("https://clb.guam.gov/", "https://clb.guam.gov/?p=115", "https://www.investguam.com/wp-content/uploads/2025/docs/Website_Compliance%20Status%20Listing%202024%20UPDATE%2011.25.25.pdf",
              "https://www.cnmilicensing.gov.mp/", "https://www.cnmilicensing.gov.mp/wp-content/uploads/2026/08/BPL-COA-Corporation-List.pdf", "https://www.registrar.cnmi.gov/", "https://doc.as.gov/", "https://www.guamtax.com/",
              "https://doj.gov.fm/registrar-of-corporations", "https://tvship.com/", "https://www.dol.gov/agencies/eta/foreign-labor/performance", "https://data.sba.gov/dataset/7-a-504-foia", "https://www.atf.gov/firearms/listing-federal-firearms-licensees", "https://www.epa.gov/frs/epa-state-combined-csv-download-files", "https://vessels.wcpfc.int/", "https://www.fns.usda.gov/snap/retailer/historical-data"):
        page(u)
    # fédéraux
    for u in ("https://ordsext.epa.gov/FLA/www3/state_files/state_combined_gu.zip", "https://registry.faa.gov/database/ReleasableAircraft.zip", "https://data.fcc.gov/download/pub/uls/complete/l_LMcomm.zip", "https://www.irs.gov/pub/irs-soi/eo_gu.csv", "https://www.irs.gov/pub/irs-soi/eo4.csv", "https://data.sba.gov/api/3/action/package_show?id=7-a-504-foia"):
        b = page(u, maxi=6000)
        if b[:1] in (b"{", b"E"): print(b[:6000].decode("utf8", "replace")[:300] if b[:1] == b"E" else re.findall(rb'"url": ?"([^"]+)"', b)[:12])
    U = "https://api.usaspending.gov/api/v2/search/spending_by_category/recipient/"
    for loc in ({"country": "USA", "state": "GU"}, {"country": "USA", "state": "MP"}, {"country": "USA", "state": "AS"}, {"country": "FSM"}, {"country": "USA", "state": "FM"}, {"country": "TUV"}):
        q = {"filters": {"recipient_locations": [loc], "time_period": [{"start_date": "2007-10-01", "end_date": "2026-12-31"}]}, "limit": 100, "page": 1}
        b = page(U, data=json.dumps(q).encode(), h={"Content-Type": "application/json"})
        try:
            j = json.loads(b); print(loc, len(j["results"]), j["page_metadata"], j.get("messages"), j["results"][:2])
        except Exception as x:
            print(loc, type(x).__name__, b[:300])
