"""Sonde : ce que Companies House et Bolagsverket offrent en ce moment en téléchargement de masse. Statuts, tailles et liens seulement."""
import re, sys, time, urllib.error, urllib.request
UA = {"User-Agent": "OpenFirm/1.0 (+https://openfirm.ch; contact@openfirm.ch)"}
GB = "https://download.companieshouse.gov.uk/"


def voir(u, methode="GET"):
    time.sleep(2)
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA, method=methode), timeout=60) as r:
            return r.status, r.headers, r.read(400000).decode("utf-8", "replace") if methode == "GET" else ""
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read(3000).decode("utf-8", "replace") if methode == "GET" else ""
    except OSError as e:
        return type(e).__name__, {}, ""


liens = []
for p in ("robots.txt", "en_accountsdata.html", "en_monthlyaccountsdata.html", "historicmonthlyaccountsdata.html"):
    s, h, t = voir(GB + p)
    z = re.findall(r'href="([^"]+\.zip)"', t)
    liens += z
    texte = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", " ", t)))
    print("==", p, s, len(t), z, "\n", texte[:2500], flush=True)
for n in [x.split("/")[-1] for x in liens] + ["Accounts_Monthly_Data-December2026.zip"]:
    s, h, _ = voir(GB + n, "HEAD")
    print(n, s, h.get("Content-Length"), flush=True)
    if s in (403, 429):
        break
S = "https://vardefulla-datamangder.bolagsverket.se/"
for u in (S + "robots.txt", S + "arsredovisningar-bulkfiler?prefix=arsredovisningar%2F"):
    s, h, t = voir(u)
    print("==", u, s, h.get("Content-Type"), len(t), "clés", t.count("<Key>"), "captcha" in t.lower(), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))[:300], flush=True)
