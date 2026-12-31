"""Qatar : portail national de données ouvertes (Opendatasoft) et listes officielles."""
import json, re, urllib.parse


def essai(R, P, u, n=0, **k):
    try:
        c, e, b = P.lire(u, **k)
        print(f"[qa] {u[:150]} : {c} {e.get('Content-Type')} {len(b)} octets", flush=True)
        return c, e, b
    except Exception as x:
        print(f"[qa] {u[:150]} : {type(x).__name__} {str(x)[:160]}", flush=True)
        return 0, {}, b""


def squelette(R, x, mot, n=2, l=1800):
    for m in list(re.finditer(mot, x))[:n]:
        s = x[max(0, m.start() - 200):m.start() + l]
        s = re.sub(r">([^<]+)<", lambda q: ">" + (R.masque(q.group(1).strip()) if q.group(1).strip() else "") + "<", s)
        s = re.sub(r'((?:href|src|alt|title|value|data-[\w-]+|onclick)=")([^"]*)"', lambda q: q.group(1) + R.masque(q.group(2)) + '"', s)
        s = s[s.find("<"):s.rfind(">") + 1]
        print("   squelette", re.sub(r"\s+", " ", s)[:850], flush=True)


def sonde(R):
    import collections
    P = R.Poli()
    c, e, b = essai(R, P, "https://www.km.qa/Consultant/Pages/AuthorizedElectricalContractors.aspx"); x = b.decode("utf-8", "replace")
    print("   km scripts", sorted(set(re.findall(r'src="([^"]*(?:ontractor|cript[Ss]ervice)[^"]*)"', x))), re.findall(r"""(?i)url\s*:\s*([^,\n]{1,200})""", x)[:10], "| svc", sorted(set(re.findall(r"""[\w./:%-]+\.(?:asmx|svc|ashx)[^"'\s<]*""", x)))[:10])
    for m in list(re.finditer(r"ScriptServices|issue\.[A-Za-z]+", x))[:1] + list(re.finditer(r"issue\.ELGrade", x))[:1]:
        print("   km code", re.sub(r"\s+", " ", x[max(0, m.start() - 1800):m.start() + 700]))
    print("   km champs", collections.Counter(re.findall(r"(?:issue|result\[\w\]|item)\.([A-Za-z]\w+)", x)), collections.Counter(re.findall(r"function (\w+)\(", x)).most_common(40))
    c, e, b = essai(R, P, "https://www.qdb.qa/en/develop-your-business/access-to-global-markets/exporters-directory"); x = b.decode("utf-8", "replace")
    print("   qdb liens", len(set(re.findall(r'exporters-directory/exporter/([\w%.-]+)', x))), "| titres", len(re.findall(r"qdb-fbhqik-title", x)), "| scripts json", [(m.group(1)[:80], len(m.group(2))) for m in re.finditer(r'(?s)<script([^>]*)>(.*?)</script>', x) if len(m.group(2)) > 20000])
    m = re.search(r'(?s)<script[^>]*(?:__NEXT_DATA__|application/json)[^>]*>(.*?)</script>', x)
    if m:
        try:
            def forme(o, p="", n=[0]):
                if isinstance(o, dict):
                    for k, v in o.items(): forme(v, p + "." + k)
                elif isinstance(o, list):
                    if len(o) >= 20:
                        print("   liste", p[-150:], len(o), [k for k in o[0]][:20] if isinstance(o[0], dict) else type(o[0]).__name__, [k for k in (o[0].get("fields") or {})][:30] if isinstance(o[0], dict) else "")
                    for v in o[:1]: forme(v, p + "[]")
            forme(json.loads(m.group(1)))
        except Exception as z:
            print("   json", type(z).__name__, str(z)[:100])
    c, e, b = essai(R, P, "https://qstp.qa/wp-json/wp/v2/types"); 
    try: print("   types", {k: v.get("rest_base") for k, v in json.loads(b).items()})
    except Exception: pass
    c, e, b = essai(R, P, "https://qstp.qa/directory/"); x = b.decode("utf-8", "replace"); print("   qstp fiches", len(set(re.findall(r'qstp\.qa/directory/([a-z0-9-]+)/"', x))), "pages", sorted(set(re.findall(r'e-page-\w+=(\d+)', x))))
    for u in ("https://www.cra.gov.qa/en/Services/ICT-Business/ICT-Business-List", "https://www.cra.gov.qa/en/Services/Postal-Services/List-of-Licensees", "https://www.cra.gov.qa/en/Services/Telecommunications/Licensing/Individual-Licenses", "https://www.cra.gov.qa/en/Services/Telecommunications/Licensing/Class-Licenses", "https://www.qfma.org.qa/Arabic/LicensedCompanies/FinancialServicesCompanies/Pages/default.aspx", "https://www.qfma.org.qa/Arabic/LicensedCompanies/RegisteredExternalAuditors/Pages/default.aspx",
              "https://www.moph.gov.qa/english/OurServices/eservices/Pages/Health-Facilities.aspx", "https://www.moph.gov.qa/english/OurServices/Companies/Pages/default.aspx", "https://www.ashghal.gov.qa/en/Services/Pages/ApprovedMaterialList.aspx?AID=6", "https://www.qe.com.qa/en/companymoreinformationsearch", "https://www.qatartourism.com/en/travel-trade/destination-management-companies", "https://qfz.gov.qa/sitemap.xml"):
        c, e, b = essai(R, P, u, timeout=60); x = b.decode("utf-8", "replace")
        print("   lignes", x.count("<tr"), "cellules", x.count("<td"), "th", [re.sub(r"<[^>]+>|\s+", " ", h).strip()[:40] for h in re.findall(r"(?is)<th[^>]*>(.*?)</th>", x)][:15], "| liens", sorted({h[:130] for h in re.findall(r'(?:href="|<loc>)([^"<]+)', x) if re.search(r"(?i)\.pdf|\.xls|page=|facilit|list|director|tenant", h)})[:15], "| classes", [(a, n) for a, n in collections.Counter(re.findall(r'class="([^"]{3,60})"', x)).most_common(12)], "| url js", sorted(set(re.findall(r"""["'](/[^"'\s]{3,120}(?:ashx|asmx|svc|/api/)[^"'\s]*)["']""", x)))[:8])
        squelette(R, x, r"(?i)<td", 1, 1500)


def recolte(R):
    raise RuntimeError("pas encore écrit")
