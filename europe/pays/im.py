"""Île de Man : essais et récolte (sources officielles ouvertes)."""
import io, json, re, sys, urllib.parse


def texte(b):
    x = re.sub(r"(?s)<(script|style)[ >].*?</\1>", " ", b.decode("utf-8", "replace"))
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x)).strip()


def sonde(R):
    P = R.Poli()
    def voir(n, u, m=500, liens=None, **k):
        try:
            c, e, b = P.lire(u, **k); x = b.decode("utf-8", "replace")
            print(f"[{n}] {c} {len(b)} o {e.get('Content-Type')} cl={e.get('Content-Length')} {e.get('Last-Modified')} {u}\n    {texte(b)[:m]}")
            if liens:
                print("    liens", sorted(set(h for h in re.findall(r'href=["\']([^"\']+)', x) if re.search(liens, h)))[:60])
            return b
        except Exception as x:
            print(f"[{n}] {type(x).__name__} {str(x)[:200]} {u}")
    for cc in ("im", "je"):
        try:
            R.r2().download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet")
            print(f"[{cc}] base {len(a)}", a["source"].value_counts().to_dict(), a["licence"].value_counts().to_dict(), a["statut"].value_counts().to_dict(), a["numero"].head(5).tolist(), list(a.columns))
        except Exception as x:
            print(cc, type(x).__name__, str(x)[:200])
    voir("psc", "https://download.companieshouse.gov.uk/en_pscdata.html", 1500, r"zip")
    voir("gb", "https://download.companieshouse.gov.uk/en_output.html", 300, r"OneFile")
    voir("irs", "https://apps.irs.gov/app/fatcaFfiList/flu.jsf", 800, r".")
    voir("irs2", "https://www.irs.gov/businesses/corporations/fatca-foreign-financial-institution-list-search-and-download-tool", 800, r"(?i)ffi|csv|xml|fatca")
    voir("sec", "https://www.sec.gov/Archives/edgar/daily-index/bulkdata/submissions.zip", 50, maxi=1000)
    voir("im-open", "https://www.gov.im/about-the-government/government/open-data/", 1500, r"(?i)open-data|csv|media")
    voir("im-reg", "https://www.gov.im/about-the-government/departments/enterprise/central-registry/companies-registry/", 2500, r"(?i)compan|regist|media")
    voir("im-char", "https://www.gov.im/about-the-government/offices/attorney-generals-chambers/crown-office/charities/index-of-charities-registered-in-the-isle-of-man/", 1500, r"(?i)media|chari")
    voir("im-air", "https://iomaircraftregistry.com/about-us/registered-aircraft", 1000, r"(?i)regist|pdf|xls")
    voir("im-fsa", "https://www.iomfsa.im/register-search/", 1500, r"(?i)regist|xls|csv|pdf")
    voir("im-ico", "https://www.inforights.im/", 1000, r"(?i)regist")
    voir("im-dissous", "https://www.gov.im/media/1348673/industrial_register.pdf", 30, maxi=1000)
    for u in ("action/package_list", "action/package_search?rows=1000&fl=name"):
        b = voir("je-open", "https://opendata.gov.je/api/3/" + u, 50)
        try:
            print("   ", json.dumps(json.loads(b)["result"] if "list" in u else [r["title"] for r in json.loads(b)["result"]["results"]])[:5000])
        except Exception as x:
            print("   ", type(x).__name__)
    voir("je-gaz", "https://www.gov.je/gazette/pages/default.aspx", 2500, r"(?i)gazette")
    voir("je-char", "https://charitycommissioner.je/", 600, r"(?i)regist|search")
    voir("je-oic", "https://jerseyoic.org/", 400, r"(?i)regist|search")
    voir("je-oic2", "https://jerseyoic.org/resource-room/registration-charges-faqs", 300, r"(?i)regist|search")
