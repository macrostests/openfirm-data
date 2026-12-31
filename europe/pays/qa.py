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


def sonde(R):
    P = R.Poli()
    try:
        R.r2().download_file("openfirm-site", "_state/europe/qa/entreprises.parquet", "/tmp/qa.parquet"); a = R.pd.read_parquet("/tmp/qa.parquet")
        print("[qa] base actuelle", len(a), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict())
    except Exception as x:
        print("[qa] base actuelle :", type(x).__name__, str(x)[:100])
    k = 0; tot = 1; L = []
    while k < tot:
        c, e, b = essai(R, P, f"https://www.data.gov.qa/api/explore/v2.1/catalog/datasets?limit=100&offset={k}&select=dataset_id,metas,fields")
        try:
            j = json.loads(b)
        except Exception:
            break
        tot = j.get("total_count", 0); L += j.get("results", []); k += 100
        if not j.get("results"):
            break
    print("[qa] jeux", len(L), "/", tot)
    for d in sorted(L, key=lambda d: -(((d.get("metas") or {}).get("default") or {}).get("records_count") or 0)):
        m = (d.get("metas") or {}).get("default") or {}; f = [x["name"] for x in d.get("fields") or []]; t = m.get("title") or ""
        if (m.get("records_count") or 0) > 3000 or re.search(r"(?i)compan|establish|licen|contractor|supplier|hotel|clinic|pharmac|school|factor|restaurant|director|registr|شرك|منش|ترخيص", t) or re.search(r"(?i)company_?name|name_of|^name|establishment|trade_?name|facility", " ".join(f)):
            print("[qa]", d["dataset_id"], "|", t[:90], "|", m.get("records_count"), "|", m.get("publisher"), "|", m.get("license"), "|", str(m.get("modified"))[:10], "|", ",".join(f)[:180])
    for u in ("https://qfz.gov.qa/", "https://qstp.org.qa/", "https://www.moci.gov.qa/", "https://www.moph.gov.qa/", "https://www.qatarchamber.com/", "https://www.km.qa/", "https://www.ashghal.gov.qa/en/", "https://www.mme.gov.qa/", "https://www.qdb.qa/", "https://www.qcb.gov.qa/en/", "https://www.qe.com.qa/", "https://monaqasat.mof.gov.qa/", "https://www.qatartourism.com/", "https://www.qfcra.com/", "https://www.mm.gov.qa/", "https://hukoomi.gov.qa/en/", "https://geoportal.gisqatar.org.qa/", "https://services.gisqatar.org.qa/server/rest/services?f=json", "https://www.qatarfactories.com/"):
        c, e, b = essai(R, P, u, timeout=40)
        if b:
            x = b.decode("utf-8", "replace"); t = re.search(r"(?is)<title[^>]*>(.*?)</title>", x)
            print("   titre", (t.group(1).strip()[:80] if t else None)); H = sorted({h for h in re.findall(r'href="([^"]+)"', x) if re.search(r"(?i)compan|director|regist|licen|contractor|supplier|tenant|factor|\.pdf|\.xls|member", h)})
            print("   liens", H[:15])


def recolte(R):
    raise RuntimeError("pas encore écrit")
