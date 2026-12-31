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
    R.permis_chaine("https://www.data.gov.qa/api/")
    import urllib.request
    print("[qa] robots data.gov.qa, règles", [l.strip() for l in urllib.request.urlopen(urllib.request.Request("https://www.data.gov.qa/robots.txt", headers=R.UA), timeout=60).read().decode().splitlines() if l.strip()][:60])
    B = {}
    for k, u in (("km", "https://www.km.qa/Consultant/Pages/AuthorizedElectricalContractors.aspx"), ("qdb", "https://www.qdb.qa/en/develop-your-business/access-to-global-markets/exporters-directory"), ("qstp", "https://qstp.qa/directory/"), ("qfcra", "https://www.qfcra.com/public_registers/search-authorised-firms"),
                 ("dnfbp", "https://www.qfcra.com/public_registers/search-dnfbp-firms"), ("fonds", "https://www.qfcra.com/public_registers/search-registered-funds"), ("qe", "https://www.qe.com.qa/en/listed-companies"), ("moph", "https://www.moph.gov.qa/english/OurServices/eservices/Pages/default.aspx"),
                 ("mol", "https://www.mol.gov.qa/"), ("mm", "https://mm.gov.qa/"), ("qcb", "https://www.qcb.gov.qa/en/"), ("dgeo", "https://services.gisqatar.org.qa/server/rest/services/Vector?f=json"), ("dgeo2", "https://services.gisqatar.org.qa/server/rest/services/Vectors?f=json"), ("jeux", "https://www.data.gov.qa/explore/?q=companies"), ("cra", "https://www.cra.gov.qa/"), ("qfma", "https://www.qfma.org.qa/"), ("moj", "https://www.moj.gov.qa/")):
        c, e, b = essai(R, P, u, timeout=60); x = b.decode("utf-8", "replace"); B[k] = x
        cl = collections.Counter(re.findall(r'class="([^"]{3,80})"', x)); print("  ", k, "classes", [(a, n) for a, n in cl.most_common(400) if n >= 15][:25], "| lignes", x.count("<tr"))
        if k in ("moph", "mol", "mm", "qcb", "cra", "qfma", "moj"):
            print("   liens", sorted({h[:140] for h in re.findall(r'href="([^"]+)"', x) if re.search(r"(?i)compan|regist|licen|contractor|supplier|list|agenc|office|facilit|open-?data|broker|\.pdf|\.xls", h)})[:40])
        if k.startswith("dgeo"):
            print("  ", x[:600])
        if k == "jeux":
            print("   jeux", sorted(set(re.findall(r'/explore/dataset/([\w-]+)', x)))[:60], "| titre", re.findall(r"<title>(.*?)</title>", x)[:1], [t[:80] for t in re.findall(r'ods-catalog-card__title[^>]*>\s*([^<]+)', x)][:40])
    squelette(R, B["km"], r'(?i)accordion', 6, 900)
    squelette(R, B["qdb"], r'exporters-directory/exporter/', 2, 2500)
    squelette(R, B["qstp"], r'qstp\.qa/directory/[a-z]', 1, 1500)
    for k in ("qfcra", "dnfbp", "fonds"):
        squelette(R, B[k], r"(?i)<form|<table", 2, 1500)
    i = B["qe"].find("companiesJSON"); print("   qe", [m.start() for m in re.finditer("companiesJSON", B["qe"])][:10], re.findall(r"""companiesJSON\s*=\s*(.{0,60})""", B["qe"])[:3], re.findall(r"""["'](/[^"'\s]*(?:json|\.txt|wps)[^"'\s]*)["']""", B["qe"])[:10])


def recolte(R):
    raise RuntimeError("pas encore écrit")
