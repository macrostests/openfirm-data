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
    refus = set()
    def essai(n, u):
        h = urllib.parse.urlsplit(u).netloc
        if h in refus:
            print(f"[ng] {n} : site déjà refusé", flush=True); return
        f = prendre(R, u, f"/tmp/ng_{n}")
        if not f:
            return
        if u.endswith("csv"):
            t = open(f, encoding="utf8", errors="replace").read(); L = t.splitlines(); print(f"[ng] {n} {len(L)} lignes ; tête {L[0][:200]} ; {[masque(x) for x in L[1:4]]}", flush=True)
        elif u.endswith("xlsx"):
            subprocess.run(["python3", "-m", "pip", "install", "-q", "openpyxl"], check=True)
            for k, d in R.pd.read_excel(f, sheet_name=None, header=None, dtype=str).items():
                print(f"[ng] {n} feuille {len(d)} lignes ; {[masque(x) for x in d.iloc[3:6].values.tolist()]} ; tête {d.iloc[0].tolist()[:8]}", flush=True)
        else:
            i, t = texte(f); L = [x for x in t.splitlines() if x.strip()]
            print(f"[ng] {n} {re.findall('Pages: +([0-9]+)', i)} pages, {len(L)} lignes ; avec numéro {sum(bool(re.search('[0-9]{3,}', x)) for x in L)}", flush=True)
            for a in L[:7] + L[len(L) // 2:len(L) // 2 + 7]:
                print(f"[ng] {n} | {a[:200] if re.search('(?i)s/?n|name of|list of', a) and not re.search('[0-9]', a) else masque(a)[:200]}", flush=True)
    L = "https://thenigerialawyer.com/wp-content/uploads/"
    for n, u in (("4", W + "2024/12/List-of-Companies.xlsx"), ("3", W + "2024/07/AR-DEFAULT-JUL-16-2024-1.csv"), ("1l", L + "2023/07/strikeoff-list-batch-001-July-2023_tHENIGERIAlAWYER.pdf"),
                 ("nov24", L + "2024/11/ANNUAL_RETURNS-Complied-Defaulters-CAC-TheNigeriaLawyer.pdf"), ("unc", P + "2026/04/UNCREDITED-CONTIBUTION-EMPLOYERS-LIST-2026.xlsx"),
                 ("gs5.xlsx", "https://docs.google.com/spreadsheets/d/1BLS7Khm3MOcT5uy6Lk4Z4ApHgXJv3Dxf/export?format=xlsx"),
                 ("firs", "https://www.firs.gov.ng/sites/Authoring/contentLibrary/e3683c47-98ea-4c8a-e2da-6f7fc91fec8dCONSOLIDATED%20TAX%20DEFAULTERS-.pdf")):
        try:
            essai(n, u)
        except Exception as e:
            print(f"[ng] {n} {type(e).__name__} {str(e)[:150]}", flush=True)
    for u in ("https://thenigerialawyer.com/?p=404030", "https://thenigerialawyer.com/?p=392364", "https://thenigerialawyer.com/cac-issues-90-day-ultimatum-to-over-91000-dormant-companies-to-file-annual-returns-or-face-delisting/",
              "https://thenigerialawyer.com/?s=strike+off+companies+list", "https://businessday.ng/?p=865882", "https://www.legit.ng/business-economy/industry/1568169-action-cac-moves-delete-names-91000-companies-database",
              "https://www.legit.ng/business-economy/industry/1626498-cac-delist-companies-warns-nigerians-business-them", "https://reubenabati.com.ng/news/full-list-chisco-transport-zenon-petroleum-cac-to-delist-companies-dormant-for-10-years",
              "https://legit.ng/business-economy/industry/1745435-cac-moves-delist-100000-firms-deadline-expires-how-check-business-affected", "https://businesspost.ng/?p=178693", "https://businesspost.ng/?p=207009",
              "https://leadership.ng/?p=645031", "https://www.cac.gov.ng/resources", "https://www.cac.gov.ng/news"):
        f = prendre(R, u, "/tmp/ng_x")
        if f:
            t = open(f, encoding="utf8", errors="replace").read().replace(chr(92), ""); print(f"[ng] fichiers {sorted(set(re.findall(r'https?:[^\"<> ]+?[.](?:pdf|xlsx?|csv)|https?://(?:docs|drive)[.]google[^\"<> ]+', t)))[:30]} ; {sorted(set(re.findall(r'(?<=href=.)/(?:news|resources|api)/[^\"<> ]+', t)))[:30]}", flush=True)
