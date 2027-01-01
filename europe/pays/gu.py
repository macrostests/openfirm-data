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

    K = [x.replace("\\/", "/") for x in re.findall(r'"url":"([^"]+)"', b[b.find("et_link_options_data"):][:6000])]; print("liens CLB", K)
    for u in [x for x in K if re.search(r"pdf|xls|list", x, re.I)][:3]:
        pdf(u)
    b = page("https://efs.registrar.cnmi.gov/", motif="."); texte = lambda b, n: print(re.sub(r"<[^>]+>|\s+", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", b.decode("utf8", "replace")))[:n]); texte(b, 1500); print(b[:2500])
    js = re.findall(r'src="([^"]+\.js[^"]*)"', b.decode("utf8", "replace")); print(js)
    for x in js[:4]:
        s = page(urllib.parse.urljoin("https://efs.registrar.cnmi.gov/", x)).decode("utf8", "replace"); print(sorted(set(re.findall(r'["\'`](/?(?:api|public|search|business|entity|entities)[\w/\-.?=${}]*)["\'`]', s)))[:80]); print(sorted(set(re.findall(r'path:"([^"]+)"', s)))[:80])
    for x in ("covid-19-eidl", "covid-19-eidl-advance", "svog", "ppp-foia", "rrf-foia", "sba-foia-quarterly-reports"):
        page("https://data.sba.gov/dataset/" + x, 30, r"\.csv|\.xls|\.zip")
    page("https://data.sba.gov/oca-datasets", 40, "csv|xls|zip|foia|7|504")
    try:
        R.r2().download_file("openfirm-site", "_state/europe/us/complements/us-transport.parquet", "/tmp/fm.parquet"); d = R.pd.read_parquet("/tmp/fm.parquet"); print(list(d.columns), {e: int((d["etat"].fillna("").str.strip().str.upper() == e).sum()) for e in ("GU", "MP", "AS", "FM", "TV")})
    except Exception as x:
        print(type(x).__name__, str(x)[:200])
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
