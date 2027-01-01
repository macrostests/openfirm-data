"""Groenland : essais de sources."""
import io, json, re


def sonde(R):
    pd = R.pd
    try:
        R.r2().download_file("openfirm-site", "_state/europe/gl/entreprises.parquet", "/tmp/a.parquet"); a = pd.read_parquet("/tmp/a.parquet")
        print("base", len(a), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict()); print(a["numero"].str.replace(r"\d", "9", regex=True).str.replace(r"[A-Z]", "A", regex=True).value_counts().head(6).to_dict())
    except Exception as x:
        print("base", type(x).__name__, str(x)[:100])
    try:
        R.r2().download_file("openfirm-site", "_state/europe/dk/entreprises.parquet", "/tmp/d.parquet"); d = pd.read_parquet("/tmp/d.parquet")
        m = d["code_postal"].fillna("").str.fullmatch(r"39\d\d"); print("dk", len(d), "codes 39xx", m.sum(), d.loc[m, "source"].value_counts().to_dict(), d.loc[m, "ville"].value_counts().head(20).to_dict())
    except Exception as x:
        print("dk", type(x).__name__, str(x)[:100])
    P = R.Poli()
    for u in ("https://aka.gl/", "https://aka.gl/da/erhverv/ger", "https://ger.aka.gl/", "https://www.sullissivik.gl/", "https://bank.stat.gl/api/v1/da/Greenland/", "https://govmin.gl/", "https://portal.govmin.gl/", "https://data.geus.dk/geonetwork/srv/api/records/00fcb7fa-757c-4b76-9cdd-6b42f64c1d24/formatters/xml",
              "https://www.nunagis.gl/", "https://www.ga.gl/", "https://www.visitgreenland.com/", "https://traveltrade.visitgreenland.com/", "https://www.udbud.gl/", "https://www.businessingreenland.gl/", "https://gfl.gl/", "https://naalakkersuisut.gl/"):
        try:
            k, en, b = P.lire(u, timeout=40); t = b.decode("utf-8", "replace")
            print("==", k, len(b), en.get("Content-Type"), u, re.findall(r"<title[^>]*>([^<]*)", t)[:1])
            if "html" in (en.get("Content-Type") or ""): print("   ", sorted({x for x in re.findall(r'href="([^"]+)"', t) if re.search(r"(?i)virksom|erhverv|regist|ger\b|licen|list|udbud|member|medlem|partner|xls|csv|compan", x)})[:45])
            else: print("   ", t[:2500])
        except Exception as x:
            print("==", u, type(x).__name__, str(x)[:120])
