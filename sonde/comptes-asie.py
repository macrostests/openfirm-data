"""Sonde du lot comptes-asie : statut HTTP, taille, colonnes, licence. Aucune ligne de données dans le journal (public)."""
import io, json, re, sys, time, urllib.error, urllib.parse, urllib.request, urllib.robotparser
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
R = {}


def permis(u):
    h = "/".join(u.split("/")[:3])
    if h not in R:
        p = urllib.robotparser.RobotFileParser()
        try:
            p.parse(urllib.request.urlopen(urllib.request.Request(h + "/robots.txt", headers=UA), timeout=30).read().decode("utf-8", "replace").splitlines())
        except Exception:
            p.allow_all = True
        R[h] = p
    return R[h].can_fetch("open-data-reader", u)


def lire(u, n=3_000_000, data=None, h=None):
    if not permis(u):
        print("ROBOTS interdit", u[:150], flush=True); return b""
    time.sleep(1.5)
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={**UA, **(h or {})}, data=data), timeout=90) as r:
            b = r.read(n); print(r.status, len(b), "sur", r.headers.get("Content-Length"), r.headers.get("Content-Type"), r.geturl()[:170], flush=True); return b
    except Exception as e:
        print("ÉCHEC", getattr(e, "code", ""), type(e).__name__, str(getattr(e, "reason", ""))[:80], u[:150], flush=True); return b""


txt = lambda b: re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", b.decode("utf-8", "replace"), flags=re.S))


def liens(b, m, n=40):
    L = list(dict.fromkeys(re.findall(r"""(?:href|src|action)=["']([^"']+)""", b.decode("utf-8", "replace")))); L = [x for x in L if re.search(m, x, re.I)]
    print("  liens", len(L), [x[:160] for x in L[:n]], flush=True); return L


def extrait(b, m, avant=100, apres=500):
    t = txt(b); x = re.search(m, t, re.I); print("  extrait :", t[max(0, x.start() - avant):x.end() + apres] if x else "motif absent", flush=True)


def ckan(base, q=None, i=None):
    u = f"{base}/api/3/action/" + (f"package_show?id={i}" if i else "package_search?rows=12&q=" + urllib.parse.quote(q))
    b = lire(u)
    try:
        r = json.loads(b)["result"]
    except Exception:
        return
    for p in [r] if i else r["results"]:
        print("  *", p.get("name"), "|", (p.get("title") or "")[:100] if isinstance(p.get("title"), str) else "", "|", p.get("license_title") or p.get("license_id"), flush=True)
        if i or "-r" in q:
            for x in p["resources"]:
                print("     ", x.get("format"), x.get("size"), str(x.get("name"))[:80], x.get("url"), x.get("last_modified"), flush=True)


def au():
    for b in ("https://data.gov.au/data", "https://www.data.gov.au/data"):
        ckan(b, i="corporate-transparency"); ckan(b, q="ACNC annual information statement")
        for an in (2024, 2023, 2022):
            ckan(b, i=f"acnc-{an}-annual-information-statement-ais-data")
    b = lire("https://www.apra.gov.au/monthly-authorised-deposit-taking-institution-statistics"); liens(b, r"xlsx|csv")
    for u in ("https://www.apra.gov.au/annual-fund-level-superannuation-statistics", "https://www.apra.gov.au/life-insurance-institution-level-statistics", "https://www.apra.gov.au/general-insurance-institution-level-statistics", "https://www.apra.gov.au/copyright"):
        b = lire(u); liens(b, r"xlsx|csv")
    extrait(b, "creative commons")


def tw():
    b = lire("https://openapi.twse.com.tw/v1/swagger.json", 9_000_000)
    try:
        for k, v in json.loads(b)["paths"].items():
            if re.search("t187ap(03|06|07|17|14|05|29|46)", k):
                print("  ", k, list(v.values())[0].get("summary"))
    except Exception as e:
        print(type(e).__name__)
    b = lire("https://www.tpex.org.tw/openapi/swagger.json", 9_000_000)
    try:
        for k, v in json.loads(b)["paths"].items():
            if re.search("t187ap|mopsfin", k):
                print("  ", k, list(v.values())[0].get("summary"))
    except Exception as e:
        print(type(e).__name__)
    for s in ("L_ci", "O_ci", "R_ci", "X_ci", "L_fh", "X_basi"):
        for n in ("06", "07"):
            b = lire(f"https://mopsfin.twse.com.tw/opendata/t187ap{n}_{s}.csv"); t = b.decode("utf-8-sig", "replace").splitlines(); print("  ", len(t), "lignes", t[:1])


def jp():
    b = lire("https://info.gbiz.go.jp/hojin/DownloadTop"); liens(b, "down|csv|zip|policy|terms"); print(re.findall(r"(?i)download[A-Za-z]*\([^)]*\)|name=\"[^\"]+\"|value=\"[^\"]{1,40}\"", b.decode("utf-8", "replace"))[:80]); extrait(b, "財務", 200, 800)
    b = lire("https://info.gbiz.go.jp/"); liens(b, "down|csv|policy|terms|riyou|api")
    b = lire("https://disclosure2dl.edinet-fsa.go.jp/searchdocument/codelist/Edinetcode.zip")
    if b:
        import zipfile
        z = zipfile.ZipFile(io.BytesIO(b)); t = z.read(z.namelist()[0]).decode("cp932", "replace").splitlines(); print("  ", z.namelist(), len(t), t[1])


def kr():
    b = lire("https://opendart.fss.or.kr/disclosureinfo/fnltt/dwld/main.do"); liens(b, "down|zip|dwld"); print(re.findall(r"[a-zA-Z_]*[dD]own[a-zA-Z_]*\([^)]{0,120}\)|url\s*[:=]\s*[\"'][^\"']+", b.decode("utf-8", "replace"))[:40]); extrait(b, "일괄다운로드", 100, 1200)
    b = lire("https://opendart.fss.or.kr/disclosureinfo/fnltt/dwld/list.do", data=b"", h={"Content-Type": "application/x-www-form-urlencoded"}); print(re.findall(r"[\w]+\.zip", b.decode("utf-8", "replace"))[:80])
    b = lire("https://opendart.fss.or.kr/intro/terms.do"); extrait(b, "저작권|상업", 300, 900)


def pk():
    b = lire("https://fbr.gov.pk/Categ/income-tax-directory/742"); liens(b, "Docs|directory")
    for u in ("https://www.sbp.org.pk/our-operations/publications/financial-statements-analysis-non-financial-companies-listed-on-pakistan-stock-exchange/428/financial-statements-analysis-non-financial-companies-listed-on-pakistan-stock-exchange-cy2018-cy2023",
              "https://www.sbp.org.pk/departments/stats/FSA-2024.htm", "https://www.sbp.org.pk/reports/annual/FSANFC/Years.htm", "https://archive.sbp.org.pk/reports/annual/FSANFC/Years.htm"):
        b = lire(u); liens(b, "pdf|xls|csv|20\\d\\d")


def divers():
    for i in ("bank-financial-strength-dashboard",):
        b = lire("https://bankdashboard.rbnz.govt.nz/summary"); liens(b, "csv|xls|data")
    b = lire("https://www.nrb.org.np/category/monthly-statistics/?department=bfr"); liens(b, "xls|monthly")
    b = lire("https://www.bot.or.th/en/statistics/financial-institutions.html"); liens(b, "xls|csv|stat", 20)
    b = lire("https://opendata.dbd.go.th/api/3/action/package_search?rows=60")
    try:
        print([(p["name"], p.get("title"), p.get("license_id")) for p in json.loads(b)["result"]["results"]])
    except Exception:
        pass
    ckan("https://data.go.th", q="งบการเงิน นิติบุคคล")
    b = lire("https://www.bsp.gov.ph/SitePages/Statistics/FinancialSystemAccounts.aspx"); liens(b, "xls|pdf", 20)
    b = lire("https://api-production.data.gov.sg/v2/public/api/datasets?query=financial"); print(txt(b)[:300])
    b = lire("https://dbie.rbi.org.in/"); b = lire("https://www.rbi.org.in/Scripts/AnnualPublications.aspx?head=Statistical%20Tables%20Relating%20to%20Banks%20in%20India"); liens(b, "xls|Publications", 20)
    b = lire("https://www.csr.gov.in/content/csr/global/master/home/ExploreCsrData/company-wise.html"); liens(b, "csv|xls|json", 20)
    b = lire("https://www.data.gov.in/catalogs?title=csr"); print(len(b))
    b = lire("https://dps.psx.com.pk/"); extrait(b, "terms|copyright", 50, 300)
    b = lire("https://www.nseindia.com/"); b = lire("https://www.bseindia.com/"); b = lire("https://www.idx.co.id/")
    b = lire("https://opendata.1212.mn/"); b = lire("https://mse.mn/"); liens(b, "report|tailan|term", 20)


for f in sys.argv[1:] or ["au", "tw", "jp", "kr", "pk", "divers"]:
    print("=====", f, flush=True)
    try:
        globals()[f]()
    except Exception as e:
        print("ERREUR", type(e).__name__, str(e)[:120], flush=True)
