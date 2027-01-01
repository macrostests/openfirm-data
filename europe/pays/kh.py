"""Cambodge : essais de sources officielles ou libres."""
import re, json, html as H, urllib.parse

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()


def liens(b, base):
    x = b.decode("utf-8", "replace"); return [(urllib.parse.urljoin(base, H.unescape(u).strip()), txt(t)[:80]) for u, t in re.findall(r"""(?is)<a\b[^>]*?href=["']([^"']+)["'][^>]*>(.*?)</a>""", x)]


def voir(P, R, u, n=60, mot=None):
    try:
        c, e, b = P.lire(u, timeout=40)
    except R.Refus as x:
        print("##", u, "REFUS", x); return None
    except Exception as x:
        print("##", u, type(x).__name__, str(x)[:100]); return None
    t = b.decode("utf-8", "replace"); m = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
    L = list(dict.fromkeys(liens(b, u))); L = [l for l in L if not mot or re.search(mot, l[0] + " " + l[1])]
    print("##", u, c, len(b), e.get("Content-Type"), "|", (m.group(1).strip()[:90] if m else ""), "|", len(L), "liens")
    if "html" in (e.get("Content-Type") or "") and len(L) < 8:
        print("  texte", txt(t)[:200], "scripts", re.findall(r'src="([^"]+\.js[^"]*)"', t)[:6])
    for l in L[:n]:
        print("  ", l[0][:170], "|", l[1])
    return b


def sonde(R):
    import io
    P = R.Poli(); vus = set()
    for start in range(0, 1700, 100):
        try:
            c, e, b = P.lire("https://data.opendevelopmentcambodia.net/api/3/action/package_search?" + urllib.parse.urlencode({"q": "company", "rows": 100, "start": start, "sort": "name asc"}), timeout=90)
            for d in json.loads(b)["result"]["results"]:
                f = [(r.get("format"), r.get("url", "")[-60:]) for r in d["resources"] if re.search(r"(?i)csv|xls|geojson", str(r.get("format")))]
                k = str(d.get("extras", "")) + d["name"] + str(d.get("notes", "")) + str(d.get("odm_spatial_range", ""))
                if f and re.search(r"(?i)cambod|khm|'kh'", k):
                    print("  odc", d["name"][:80], "|", d.get("license_id"), "|", d.get("metadata_modified", "")[:10], f[:1])
        except Exception as x:
            print("ODC", start, type(x).__name__, str(x)[:150]); break
    for u in ("https://data.opendevelopmentcambodia.net/api/3/action/package_show?id=business-garment-factories-in-cambodia", "https://data.opendevelopmentcambodia.net/api/3/action/package_show?id=sme-dataset",
              "https://data.opendevelopmentcambodia.net/api/3/action/package_show?id=list-of-corporate-social-responsibility-csr-companies-in-cambodia", "https://data.opendevelopmentcambodia.net/api/3/action/package_show?id=regis",
              "https://data.opendevelopmentcambodia.net/api/3/action/package_show?id=yeac-directory-book-2023"):
        try:
            j = json.loads(P.lire(u)[2])["result"]; print("##", j["name"], j.get("license_id"), str(j.get("notes"))[:400])
            for r in j["resources"]:
                print("  res", r.get("name"), r.get("format"), r["url"], r.get("size"))
                if re.search(r"(?i)csv|xls", r["format"]):
                    b = P.lire(r["url"])[2]
                    d = R.pd.read_excel(io.BytesIO(b), dtype=str, header=None) if b[:2] == b"PK" else R.pd.read_csv(io.BytesIO(b), dtype=str, encoding_errors="replace", header=None)
                    print("   ", d.shape); print(d.head(4).to_string()[:900])
        except Exception as x:
            print("ODC", u[-40:], type(x).__name__, str(x)[:200])

    for u, m in (("https://www.ccc.org.kh/en/member-directory", "(?i)member|page"), ("https://members.ccc.org.kh/", None), ("https://sd2.cdc.gov.kh/supplier", "(?i)supplier"), ("https://afid.cib-cdc.gov.kh", None), ("https://www.tax.gov.kh/en", None),
                 ("https://ecommercelicensing.moc.gov.kh", None), ("https://www.moc.gov.kh/kh/document-category/official-document?page=1&select=notice", "(?i)document|pdf|page"), ("https://ipm.cdc.gov.kh/", None), ("https://co.moc.gov.kh", None),
                 ("https://cambodiatrade.com/", None), ("https://cdc.gov.kh/sez-smart-search/", None), ("https://cdc.gov.kh/documents/", None), ("https://gs1cambodia.org", None), ("https://cccbic.org", None), ("https://www.taftac-cambodia.org/about-us/", None),
                 ("https://www.mme.gov.kh/", "(?i)compan|licen|list"), ("https://trc.gov.kh/en/", "(?i)licen|operator"), ("https://eurocham-cambodia.org/members", "(?i)member"), ("https://owp.tax.gov.kh/", None), ("https://camdx.gov.kh/docs/open-api/ekyb", None)):
        b = voir(P, R, u, 50, m)
    b = P.lire("https://www.ccc.org.kh/en/member-directory")[2].decode("utf-8", "replace"); i = b.lower().find("<body"); t = txt(b)
    print("CCC", len(t), t[600:2500]); print(re.findall(r"(?i)<(?:form|select|input)[^>]*>", b)[:20]); print(re.findall(r"""(?i)(?:url|fetch|ajax)[^\n]{0,150}""", b)[:15])
    b = P.lire("https://betterwork.org/wp-content/uploads/BFC-Active-factory-list-16Jul2026.pdf")[2]; open("/tmp/bfc.pdf", "wb").write(b)
    import subprocess
    try:
        t = subprocess.run(["pdftotext", "-layout", "/tmp/bfc.pdf", "-"], capture_output=True, text=True).stdout; print("BFC", len(t), t.count("\f")); print(t[:3000])
    except Exception as x:
        print("pdftotext", x)
