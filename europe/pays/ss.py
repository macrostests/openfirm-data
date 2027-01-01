"""Soudan du Sud : sources officielles publiées."""
import os, re, importlib.util


def _td():
    s = importlib.util.spec_from_file_location("pays_td_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "td.py")); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def sonde(R):
    T = _td(); P = R.Poli(); v = lambda *a: T.voir(R, P, *a)
    v("https://tenderportal.ppdaa.gov.ss/", 1200, 80); v("https://tenderportal.ppdaa.gov.ss/contract-awards", 1500, 60); v("https://tenderportal.ppdaa.gov.ss/awarded-contracts", 1500, 60)
    v("https://boss.gov.ss/list-of-banks/", 3000, 5); v("https://boss.gov.ss/list-of-forex-bureaus/", 3000, 5)
    v("https://boss.gov.ss/december-11th-2023-boss-public-announcement-for-foreign-exchange-auction-eligibility-for-commercial-banks-and-forex-bureaus-only/", 3000, 30, "uploads")
    v("https://boss.gov.ss/wp-json/wp/v2/media?per_page=100&page=2&media_type=application&_fields=source_url", 9000)
    v("https://boss.gov.ss/wp-content/uploads/2026/12/S07_Pa_FX_Auction_29122026.pdf", 2500)
    v("https://www.nca.gov.ss/our-services/licensing", 2500, 60, r"pdf|licen|oper"); v("https://mop.gov.ss/partners", 1500, 5); v("https://mop.gov.ss/publications/audit-reports", 600, 40, "pdf|report|static|media")
    v("https://nca.eservices.gov.ss/", 500, 20); v("https://accounts.eservices.gov.ss/", 500, 20)
