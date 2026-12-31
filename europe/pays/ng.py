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
        if u.endswith("xlsx"):
            subprocess.run(["python3", "-m", "pip", "install", "-q", "openpyxl"], check=True)
            for k, d in R.pd.read_excel(f, sheet_name=None, header=None, dtype=str).items():
                print(f"[ng] {n} feuille {len(d)} lignes ; {[masque(x) for x in d.iloc[3:6].values.tolist()]} ; tête {d.iloc[0].tolist()[:8]}", flush=True)
        else:
            i, t = texte(f); L = [x for x in t.splitlines() if x.strip()]
            print(f"[ng] {n} {re.findall('Pages: +([0-9]+)', i)} pages, {len(L)} lignes ; avec numéro {sum(bool(re.search('[0-9]{3,}', x)) for x in L)}", flush=True)
            for a in L[:7] + L[len(L) // 2:len(L) // 2 + 7]:
                print(f"[ng] {n} | {a[:200] if re.search('(?i)s/?n|name of|list of', a) and not re.search('[0-9]', a) else masque(a)[:200]}", flush=True)
    for n, u in CAC:
        essai(n, u)
    for a, u in PCC.items():
        essai(a, P + u)
    for u in ("https://www.cac.gov.ng/wp-json/wp/v2/media?search=companies&per_page=100&_fields=source_url", "https://www.cac.gov.ng/wp-json/wp/v2/media?search=strike&per_page=100&_fields=source_url",
              "https://www.cac.gov.ng/wp-json/wp/v2/media?search=batch&per_page=100&_fields=source_url",
              "https://www.pencom.gov.ng/wp-json/wp/v2/media?search=2025&per_page=100&_fields=source_url", "https://www.pencom.gov.ng/wp-json/wp/v2/media?search=certificate&per_page=100&_fields=source_url",
              "https://www.cac.gov.ng/news/6104"):
        f = prendre(R, u, "/tmp/ng_x")
        if f:
            t = open(f, encoding="utf8", errors="replace").read(); print(f"[ng] fichiers {sorted(set(x for x in re.findall(r'https?:[^\"<> ]+?[.](?:pdf|xlsx?|csv)', t.replace(chr(92), ''))))[:60]}", flush=True)
