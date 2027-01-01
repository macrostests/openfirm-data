"""Soudan du Sud : sources officielles publiées."""
import os, re, importlib.util


def _td():
    s = importlib.util.spec_from_file_location("pays_td_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "td.py")); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def sonde(R):
    T = _td(); P = R.Poli(); v = lambda *a: T.voir(R, P, *a)
    v("https://dr.211check.org/wp-content/uploads/2021/08/LCs-FINAL-AG-SUMARY-REPORT-TO-NLA-02-10-2015.pdf", 300); v("https://dr.211check.org/", 400, 60, r"list|compan|pdf|categ")
    v("https://mojca.gov.ss/wp-json/wp/v2/media?per_page=100&media_type=application&_fields=source_url", 6000)
    v("https://nac.gov.ss/wp-json/wp/v2/media?per_page=100&media_type=application&_fields=source_url", 6000)
    v("https://boss.gov.ss/wp-json/wp/v2/media?per_page=100&media_type=application&_fields=source_url", 9000)
    for s in ("bureau", "insurance", "companies", "licensed"):
        v("https://boss.gov.ss/wp-json/wp/v2/search?per_page=50&_fields=title,url&search=" + s, 2500)
    for u in ("https://brs.eservices.gov.ss/", "https://eservices.gov.ss/", "https://nra.gov.ss/", "https://ssra.gov.ss/", "https://ssccia.org/", "https://ssccia.com/", "https://mop.gov.ss/", "https://mom.gov.ss/", "https://portals.landfolio.com/southsudan/", "https://portals.landfolio.com/SouthSudan/", "https://mofp.gov.ss/", "https://ppdaa.gov.ss/", "https://nca.gov.ss/", "https://dfca.gov.ss/", "https://jubachamber.org/"):
        v(u, 300, 50)
