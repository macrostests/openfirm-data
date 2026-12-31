"""Nigeria : listes officielles de sociétés (radiations du CAC, certificats de conformité PenCom)."""
import json, os, re, subprocess, time, urllib.error, urllib.parse, urllib.request

W = "https://www.cac.gov.ng/wp-content/uploads/"
P = "https://www.pencom.gov.ng/wp-content/uploads/"
CAC = [("5", W + "2025/07/List-of-100k-Companies-5th-Batch.xlsx"), ("5b", "https://cdn.nairametrics.com/wp-content/uploads/2025/07/List-of-100k-Companies-5th-Batch.xlsx"),
       ("1", W + "2023/12/STRIKE-OFF-LIST-UPDATED-NOV-23-2023.pdf"), ("1b", "https://cdn.nairametrics.com/wp-content/uploads/2023/12/STRIKE-OFF-LIST-UPDATED-NOV-23-2023.pdf"),
       ("6b", "https://thenigerialawyer.com/wp-content/uploads/2026/07/CAC_100000_Companies_Batch_6.pdf")]
PCC = {2025: "2025/04/15-MAY-2025.pdf", 2024: "2024/12/23-DECEMBER-2024.pdf", 2023: "2023/01/27-DECEMBER-2023.pdf", 2022: "2022/01/21-DECEMBER-2022-3.pdf", 2021: "2021/01/24-DECEMBER-2021.pdf",
       2020: "2020/01/30-December-2020.pdf", 2019: "2019/01/2019-B.pdf", 2018: "2018/01/27-DECEMBER-2018.pdf", 2017: "2017/05/2017.pdf", 2016: "2017/04/List_of_Organisations_Issued_Compliance_Certificates2016.pdf",
       2015: "2017/04/List_of_Organisations_Issued_Compliance_Certificate2015.pdf", 2014: "2017/04/List_of_Organisations_Issued_Compliance_Certificate2014.pdf",
       2013: "2017/04/List_of_Organisations_Issued_Compliance_Certificate2013.pdf", 2012: "2017/04/List_of_Organisations_Issued_Compliance_Certificate2012.pdf"}


def masque(t):
    return re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t)))


def prendre(R, url, f):
    if not R.permis(url):
        print(f"[ng] robots.txt refuse {url}", flush=True); return None
    time.sleep(2)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=R.UA), timeout=600) as r, open(f, "wb") as s:
            t = r.headers.get("Content-Type")
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                s.write(b)
        print(f"[ng] {url} {r.status} {t} {os.path.getsize(f)} octets", flush=True); return f
    except urllib.error.HTTPError as e:
        print(f"[ng] {url} HTTP {e.code}", flush=True)
    except Exception as e:
        print(f"[ng] {url} {type(e).__name__} {str(e)[:150]}", flush=True)


def texte(f):
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, check=True, stdout=subprocess.DEVNULL)
    i = subprocess.run(["pdfinfo", f], capture_output=True, text=True).stdout
    t = subprocess.run(["pdftotext", "-layout", f, "-"], capture_output=True).stdout.decode("utf-8", "replace")
    return i, t


def sonde(R):
    f = prendre(R, "https://thenigerialawyer.com/wp-content/uploads/2024/11/ANNUAL_RETURNS-Complied-Defaulters-CAC-TheNigeriaLawyer.pdf", "/tmp/a.pdf"); i, t = texte(f); print("[ng]", masque(i)[:300], flush=True)
    P = t.split(chr(12)); types = [("n" if re.search("(?i)name", p.split(chr(10))[0]) else "s" if re.search("(?i)status|_", p.split(chr(10))[0]) else "?") for p in P]
    print(f"[ng] pages {len(P)} ; suites {[(k, len(v)) for k, v in __import__('itertools').groupby(types) for v in [list(v)]][:20]}", flush=True)
    for k in sorted({0, 1, len(P) // 2 - 1, len(P) // 2, len(P) - 3, len(P) - 2}):
        L = [x for x in P[k].splitlines() if x.strip()]; print(f"[ng] page {k} : {len(L)} lignes ; {[masque(x) for x in L[:5]]}", flush=True)
    T = re.findall(r"(?m)^ *[0-9]+ +(?=\S)(.+?)$", t); st = re.findall(r"(?m)^ *[0-9]+ +([A-Za-z]+(?: [A-Za-z]+)?) +([0-9/]*)$", t); print(f"[ng] {len(T)} lignes ; états {R.pd.Series([a for a, _ in st]).value_counts().head(12).to_dict()}", flush=True)
    entete = [x for x in t.splitlines() if "_" in x][:3]; print(f"[ng] en-têtes {entete}", flush=True)
    f = prendre(R, "https://businesspost.ng/wp-content/uploads/2026/07/List-of-100k-Companies-6th-Batch.xlsx", "/tmp/b.xlsx")
    if f:
        subprocess.run(["python3", "-m", "pip", "install", "-q", "openpyxl"], check=True)
        for k, d in R.pd.read_excel(f, sheet_name=None, header=None, dtype=str).items():
            print(f"[ng] lot 6 {len(d)} lignes ; {[[y if j < 0 else masque(y) for y in x] for j, x in enumerate(d.iloc[:6].values.tolist())]} ; valeurs {[d[c].value_counts().head(4).to_dict() for c in d.columns if 1 < d[c].nunique() < 30]} ; tête {[x for x in d.iloc[0].tolist()]}", flush=True)
    f = prendre(R, "https://thenigerialawyer.com/wp-content/uploads/2026/07/CAC_100000_Companies_Batch_6.pdf", "/tmp/c.pdf"); i, t = texte(f); print("[ng] lot 6 pdf", [x.strip() for x in t.splitlines() if x.strip()][:18][6:9] and [re.sub(" +", " ", x) for x in t.splitlines() if re.search("(?i)company name|status|reg", x)][:6], flush=True)
    for u in ("https://businesspost.ng/?s=CAC+100%2C000+companies", "https://thenigerialawyer.com/?s=CAC+100%2C000+companies", "https://nationaldailyng.com/cac-to-delist-100000-dormant-companies-over-non-compliance-with-cama-regulations/", "https://nationaldailyng.com/?p=339283",
              "https://www.legit.ng/business-economy/industry/1666779-90-days-cac-delist-100000-inactive-companies-business-register", "https://www.newsexpressngr.com/news/211541/cac-to-delist-over-91000-companies-over-infractions", "https://economicconfidential.com/cac-delist-companies/",
              "https://businessday.ng/?p=1162507", "https://businessday.ng/?p=1162241", "https://businessday.ng/?p=790224", "https://businessday.ng/?p=909325", "https://leadership.ng/?p=285824", "https://leadership.ng/?p=538781", "https://leadership.ng/?p=444906", "https://thenigerialawyer.com/?p=356397",
              "https://www.mondaq.com/nigeria/directors-and-officers/1502494/striking-off-of-companies-from-the-register-insights-into-the-cacs-public-notice", "https://www.legit.ng/business-economy/industry/1568169-action-cac-moves-delete-names-91000-companies-database"):
        f = prendre(R, u, "/tmp/ng_x")
        if f:
            t = open(f, encoding="utf8", errors="replace").read().replace(chr(92), ""); print(f"[ng] fichiers {sorted(set(re.findall(r'https?:[^\"<> ]+?[.](?:pdf|xlsx?|csv)|https?://(?:docs|drive)[.]google[^\"<> ]+', t)))[:30]} ; articles {sorted(set(re.findall(r'https?://[^\"<> ]*cac-[^\"<> ]*(?:list|strike|compan)[^\"<> ]*', t)))[:25] if '?s=' in u else ''}", flush=True)
