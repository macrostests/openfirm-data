"""Afghanistan : sources officielles (registre, licences, listes ministérielles)."""
import json, re, urllib.parse


def _txt(b):
    import html
    t = b.decode("utf-8", "replace")
    t = re.sub(r"(?s)<(script|style)[ >].*?</\1>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))).strip()


def _voir(P, R, u, motif=None, n=400, liens=40):
    try:
        c, e, b = P.lire(u, timeout=60, maxi=3000000)
    except R.Refus as x:
        print("REFUS", u, x); return b""
    except Exception as x:
        print("ERREUR", u, type(x).__name__, str(x)[:150]); return b""
    print("==", c, len(b), e.get("Content-Type"), u)
    if "html" in (e.get("Content-Type") or ""):
        print("   ", _txt(b)[:n])
        h = b.decode("utf-8", "replace")
        for m in re.findall(r"(?s)<form.*?</form>", h)[:4]:
            print("   FORM", re.findall(r"(?:action|method|name)=[\"']([^\"']*)", m)[:20])
        if motif:
            L = []
            for a, t in re.findall(r"(?s)<a [^>]*href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", h):
                t = re.sub(r"<[^>]+>", " ", t).strip()
                if re.search(motif, a + " " + t, re.I) and a not in [x[0] for x in L]:
                    L.append((a, t[:90]))
            for x in L[:liens]:
                print("   ", *x)
    return b


def sonde(R):
    try:
        R.r2().download_file("openfirm-site", "_state/europe/af/entreprises.parquet", "/tmp/a.parquet")
        a = R.pd.read_parquet("/tmp/a.parquet"); print("base actuelle", len(a), a["source"].value_counts().to_dict())
    except Exception as x:
        print("pas de base", x)
    P = R.Poli()
    M = r"compan|licen|list|regist|شرکت|لست|لیست|pdf|xls|search|verif"
    for u in ["https://www.acbrip.gov.af/companyverification/", "https://acbrip.gov.af/", "https://acbr.gov.af/", "https://moci.gov.af/", "https://afghanistan.revenuedev.org/",
              "https://afghanistan.revenuedev.org/owner", "https://dab.gov.af/node/14910", "https://dab.gov.af/node/14912", "https://momp.gov.af/node/804", "https://moph.gov.af/",
              "https://atra.gov.af/", "https://acci.org.af/", "https://npa.gov.af/", "https://ageops.net/", "https://aop.gov.af/", "https://mof.gov.af/", "https://ard.gov.af/", "https://afda.gov.af/"]:
        _voir(P, R, u, M)
    for q in ("afghanistan companies", "afghanistan business", "afghanistan procurement contracts", "afghan company"):
        for base in ("https://huggingface.co/api/datasets?limit=30&search=", "https://api.github.com/search/repositories?per_page=30&q=", "https://data.humdata.org/api/3/action/package_search?rows=30&q=", "https://zenodo.org/api/records?size=20&q="):
            try:
                c, e, b = P.lire(base + urllib.parse.quote(q), timeout=60); j = json.loads(b)
                r = j if isinstance(j, list) else j.get("items") or (j.get("result") or {}).get("results") or (j.get("hits") or {}).get("hits") or []
                print("##", base[:40], q, [str(x.get("full_name") or x.get("title") or x.get("id"))[:70] for x in r])
            except Exception as x:
                print("##", base[:40], q, type(x).__name__, str(x)[:100])
