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
    P = R.Poli()
    for q in ("company", "companies", "factories", "enterprise", "list of", "directory"):
        try:
            c, e, b = P.lire("https://data.opendevelopmentcambodia.net/api/3/action/package_search?" + urllib.parse.urlencode({"q": q, "rows": 100}), timeout=60)
            j = json.loads(b)["result"]; print("## ODC", q, j["count"])
            for d in j["results"]:
                f = [(r.get("format"), r.get("url", "")[-70:]) for r in d["resources"] if re.search(r"(?i)csv|xls|geojson|json", str(r.get("format")))]
                if f:
                    print("  ", d["name"][:80], "|", d.get("license_id"), "|", d.get("metadata_modified", "")[:10], f[:2])
        except Exception as x:
            print("ODC", q, type(x).__name__, str(x)[:150])
    for u in ("https://www.moc.gov.kh/", "https://mocwebsite.production.moc.gov.kh/", "https://www.tax.gov.kh/en/gdtnotification", "https://www.tax.gov.kh/en/announcement", "https://data.mef.gov.kh/", "https://data.mef.gov.kh/datasets",
              "https://sd2.cdc.gov.kh/", "https://cdc.gov.kh/", "https://www.taftac-cambodia.org/", "https://www.misti.gov.kh/", "https://csx.com.kh/", "https://www.nbc.gov.kh/", "https://www.serc.gov.kh/", "https://www.nbfsa.gov.kh/",
              "https://www.tourismcambodia.org/", "https://mot.gov.kh/", "https://www.acar.gov.kh/", "https://www.mpwt.gov.kh/", "https://camdx.gov.kh/", "https://www.registrationservices.gov.kh/", "https://www.ccc.org.kh/", "https://www.ccc.gov.kh/",
              "https://www.gdpp.gov.kh/", "https://trc.gov.kh/", "https://www.mlvt.gov.kh/", "https://www.cambodiaip.gov.kh/", "https://cambodiantr.gov.kh/", "https://www.mme.gov.kh/", "https://www.customs.gov.kh/", "https://eurocham-cambodia.org/members", "https://www.gs1cambodia.org.kh/"):
        voir(P, R, u, 45)
    voir(P, R, "https://betterwork.org/wp-content/uploads/BFC-Active-factory-list-16Jul2026.pdf")
