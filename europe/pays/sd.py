"""Soudan : sources officielles publiées."""
import os, re, importlib.util


def _td():
    s = importlib.util.spec_from_file_location("pays_td_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "td.py")); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def sonde(R):
    T = _td(); P = R.Poli(); v = lambda *a: T.voir(R, P, *a)
    import urllib.parse
    b = v("https://cbos.gov.sd/en", 200, 200, r"bank|exchange|compan|licen|list")
    b = v("https://moj.gov.sd/files/index/28", 1200, 80, r"files|posts"); v("https://moj.gov.sd/files/index/33", 800, 60, r"download"); v("https://moj.gov.sd/posts/post/66", 1500, 5); v("https://moj.gov.sd/en", 300, 60)
    v("https://tax.gov.sd/wp-json/wp/v2/media?per_page=100&media_type=application&_fields=source_url", 5000)
    v("https://tpra.gov.sd/wp-json/wp/v2/media?per_page=100&media_type=application&_fields=source_url", 6000)
    v("https://nmpb.gov.sd/", 2500, 5); v("https://pro.nmpb.gov.sd/nmpb/nmpb/r/public-nmpb-registered-products/home", 2500, 40); v("https://pro.nmpb.gov.sd/nmpb/nmpb/r/pages/public", 1500, 40)
    v("https://ssmo.gov.sd/Content/Guides", 1500, 60)
