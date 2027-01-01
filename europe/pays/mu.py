"""Maurice : liste des assujettis à la TVA (MRA, éditions actuelle et anciennes), Government Gazette (avis du Registrar of Companies), listes officielles."""
import json, re, subprocess, html as H, urllib.parse

MOTS = re.compile(r"(?i)list|regist|licen[cs]|gazette|compan|strik|struck|remov|defunct|contractor|consultant|supplier|operator|export|member|director|xls|csv|award|dataset|download")


def textes(b, n="/tmp/mu_s.pdf"):
    subprocess.run("which pdftotext >/dev/null || (sudo apt-get update -qq && sudo apt-get install -y -qq poppler-utils)", shell=True, check=True, stdout=subprocess.DEVNULL)
    open(n, "wb").write(b)
    return subprocess.run(["pdftotext", "-layout", n, "-"], capture_output=True).stdout.decode("utf-8", "replace")


def page(P, R, u, maxi=40, mots=MOTS):
    try:
        c, e, b = P.lire(u, timeout=60)
        t = b.decode("utf-8", "replace"); ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
        print(f"== {u} : HTTP {c}, {len(b)} o, {e.get('Content-Type')} ; {ti.group(1).strip()[:80] if ti else ''}", flush=True)
        L = {}
        for h, x in re.findall(r"(?is)<a\b[^>]*href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", t):
            x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", H.unescape(x))).strip()
            if mots.search(h + " " + x):
                L[urllib.parse.urljoin(u, h)] = x
        for h, x in list(L.items())[:maxi]:
            print(f"   {h[:170]} | {x[:80]}", flush=True)
        return t
    except R.Refus as x:
        print("REFUS", u[:80], x, flush=True)
    except Exception as x:
        print("ERR", u[:100], type(x).__name__, str(x)[:120], flush=True)


def voir(P, R, u, n=6, cle=None):
    try:
        c, e, b = P.lire(u, timeout=200)
        if b[:4] != b"%PDF":
            print("PDF ?", u[-80:], c, len(b), b[:60], flush=True); return ""
        t = textes(b); L = [l for l in t.splitlines() if l.strip()]
        print(f"PDF {u[-80:]} : {len(b)} o, {t.count(chr(12))} p, {len(L)} lignes ; numéros C {len(set(re.findall(r'C ?[0-9]{4,9}', t)))} ; sociétés {len(re.findall(r'(?i)ltd|limited|ltee|ltée', t))}", flush=True)
        for l in L[:3] + L[len(L) // 2:len(L) // 2 + n]:
            print("   ", l[:190], flush=True)
        return t
    except R.Refus as x:
        print("REFUS", u[:80], x, flush=True)
    except Exception as x:
        print("ERR", u[:100], type(x).__name__, str(x)[:120], flush=True)
    return ""


def sonde(R):
    P = R.Poli()
    for u in ("https://archive.gazettes.africa/", "https://archive.gazettes.africa/robots.txt", "https://gazettes.africa/robots.txt", "https://gazettes.africa/gazettes/mu/", "https://gazettes.africa/en/gazettes/mu/", "https://gazettes.africa/gazettes/mu/2020", "https://gazettes.africa/about/", "https://gazettes.africa/terms/"):
        page(P, R, u, 60, re.compile("(?i)mu|terms|licen|about|20[0-9][0-9]"))
    t = voir(P, R, "https://archive.gazettes.africa/archive/mu/2020/mu-government-gazette-dated-2020-05-23-no-63.pdf")
    k = t.find("File No"); print(t[max(0, k - 1500):k + 1500])
    t = voir(P, R, "https://archive.gazettes.africa/archive/mu/2016/mu-government-gazette-dated-2016-12-10-no-107.pdf")
    k = t.find("File No"); print(t[max(0, k - 600):k + 900])
    for u in ("ListofVATRegistereredPersonsQ311223.pdf", "ListofVATRegistereredPersonsQuarterMar23.pdf", "ListofVATRegistereredPersonsPNov2022.pdf", "LstofVATRegPersons-Ju26.pdf", "ListofVATRegPersons.pdf"):
        voir(P, R, "https://www.mra.mu/download/" + u)
    for u in ("https://companies.govmu.org/", "https://companies.govmu.org/cbrd/", "https://data.govmu.org/", "https://data.govmu.org/dkan/data.json", "https://data.govmu.org/data.json", "https://www.fscmauritius.org/en/supervision/register-of-licensees", "https://www.cidb.mu/", "https://cidb.govmu.org/", "https://edbmauritius.org/", "https://ppo.govmu.org/", "https://publicprocurement.govmu.org/", "https://tourismauthority.mu/", "https://www.tourismauthority.mu/licences/", "https://smemu.org/", "https://www.stockexchangeofmauritius.com/", "https://www.bom.mu/financial-stability/supervision/licensees/list-of-licensees", "https://www.mcci.org/", "https://ncb.govmu.org/", "https://mauritiustrade.mu/", "https://cooperatives.govmu.org/", "https://registrarassociations.govmu.org/", "https://ncsr.mu/", "https://pmo.govmu.org/"):
        page(P, R, u, 30)
