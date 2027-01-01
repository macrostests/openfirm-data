"""Soudan : sources officielles publiées."""
import os, re, importlib.util


def _td():
    s = importlib.util.spec_from_file_location("pays_td_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "td.py")); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def sonde(R):
    T = _td(); P = R.Poli(); v = lambda *a: T.voir(R, P, *a)
    for u in ("https://cbos.gov.sd/", "https://kse.com.sd/", "https://www.kse.com.sd/", "https://www.minerals.gov.sd/", "https://minerals.gov.sd/", "https://smrc.sd/", "https://smrc.gov.sd/", "https://sudanchamber.org/", "https://tax.gov.sd/", "https://www.tax.gov.sd/", "https://crd.gov.sd/", "https://crd.moj.gov.sd/", "https://moj.gov.sd/", "https://www.moj.gov.sd/", "https://ssmo.gov.sd/", "https://nmpb.gov.sd/", "https://www.nmpb.gov.sd/", "https://mot.gov.sd/", "https://tpra.gov.sd/", "https://isc.gov.sd/", "https://www.isra.gov.sd/", "https://nira.sd/", "https://cbs.gov.sd/", "https://mof.gov.sd/", "https://customs.gov.sd/", "https://esudan.gov.sd/", "https://data.gov.sd/", "https://sudan.opendataforafrica.org/robots.txt"):
        v(u, 250, 45)
    for q in ("sudan companies", "south sudan companies", "chad companies", "central african republic companies", "sudan private sector", "south sudan traders"):
        import urllib.parse, json
        try:
            c, e, b = P.lire("https://data.humdata.org/api/3/action/package_search?rows=12&q=" + urllib.parse.quote(q)); j = json.loads(b)["result"]; print(q, j["count"], [(d["title"][:80], d.get("license_title")) for d in j["results"]])
        except Exception as x:
            print("HDX", q, str(x)[:100])
