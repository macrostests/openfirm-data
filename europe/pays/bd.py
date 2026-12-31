"""Bangladesh : essais des listes officielles d'entreprises."""
import html, json, re, urllib.parse


def voir(R, P, u, liens=r"(?i)\.(?:pdf|xlsx?|csv|zip|docx?)\b", n=12, menu=0, **k):
    try:
        c, e, b = P.lire(u, timeout=60, maxi=5000000, **k)
    except R.Refus as x:
        print(f"[bd] {u} : REFUS {x}", flush=True); return ""
    except Exception as x:
        print(f"[bd] {u} : {type(x).__name__} {str(x)[:110]}", flush=True); return ""
    t = b.decode("utf8", "replace"); ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
    print(f"[bd] {u} : {c} {e.get('Content-Type')} {len(b)} o ; {html.unescape(ti.group(1)).strip()[:80] if ti else ''} ; tr {len(re.findall('(?i)<tr', t))} table {len(re.findall('(?i)<table', t))} captcha {len(re.findall('(?i)captcha', t))}", flush=True)
    L = list(dict.fromkeys(re.findall(r"""(?:href|src|action|url)\s*[=:]\s*["']([^"' ]+)""", t)))
    d = [x for x in L if re.search(liens, x)]
    if d:
        print(f"     {len(d)} liens : " + " | ".join(x[-130:] for x in d[:n]), flush=True)
    if menu:
        print("     tous : " + " | ".join(x[-90:] for x in L if not re.search(r"(?i)\.(css|png|jpe?g|svg|ico|woff2?)", x))[:menu], flush=True)
    return t


def sonde(R):
    P = R.Poli()
    M = 1500
    for u in ("https://nbr.gov.bd/information-library/e-bin-report/eng", "https://nbr.gov.bd/information-library/publicnotice-details/vat/240/eng", "https://vat.gov.bd/", "https://lima.dife.gov.bd/", "http://lima.dife.gov.bd/public-report", "https://database.dife.gov.bd/", "https://dife.gov.bd/",
              "https://www.bgmea.com.bd/page/member-list", "https://www.bgmea.com.bd/member-list", "https://member.bkmea.com/", "https://www.bkmea.com/member-list", "https://basis.org.bd/member-list", "https://www.fbcci.org/", "https://www.dhakachamber.com/member-directory", "https://www.dhakachamber.com/", "https://www.chittagongchamber.com/", "https://epb.gov.bd/", "http://edirectory.epb.gov.bd/",
              "https://www.eprocure.gov.bd/", "https://www.eprocure.gov.bd/resources/common/AdvContractListing.jsp", "https://www.eprocure.gov.bd/resources/common/eContracts.jsp", "https://cptu.gov.bd/", "https://bppa.gov.bd/", "http://dgdagov.info/", "https://dgda.gov.bd/", "https://www.btrc.gov.bd/", "https://idra.org.bd/", "https://mra.gov.bd/", "https://www.dsebd.org/company_listing.php", "https://www.cse.com.bd/company/listedcompanies",
              "https://ngoab.gov.bd/", "https://map.rmg.org.bd/", "https://mappedinbangladesh.org/", "https://bscic.gov.bd/", "https://bida.gov.bd/", "https://bidaquickserv.org/", "https://olm.ccie.gov.bd/", "https://ccie.gov.bd/", "https://data.gov.bd/", "http://data.gov.bd/dataset", "https://opendata.gov.bd/", "https://app.roc.gov.bd/", "https://www.roc.gov.bd/", "https://www.btma.net/", "https://www.bcci.org.bd/", "https://reb.gov.bd/", "https://esheba.rjsc.gov.bd/"):
        voir(R, P, u, menu=M)
