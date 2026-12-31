"""Ouganda : listes officielles publiées par l'Uganda Registration Services Bureau (URSB)."""
import collections, io, json, os, re, subprocess, urllib.parse

B = "https://ursb.go.ug/wp-content/uploads/"
PDF = {"2026-08-03": B + "2026/08/FInal-Deregistered-Company-Names.pdf", "2025-02-07": B + "2025/02/Deregistered_List_For_Publishing-07_02_2025.pdf",
       "2023-08-14": B + "2025/06/companies-struck-off-the-register-by-notice-on-14th-august-2023-1691997495.pdf"}
PAGES = {"2026-06-18": "https://ursb.go.ug/companies-deregistered-from-the-register-on-18th-june-2026/", "2025-12-30": "https://ursb.go.ug/companies-deregistered-from-the-register-on-30th-december-2025/",
         "restaurees": "https://ursb.go.ug/companies-restored-to-the-registry-by-notice-on-1st-september-2025/", "avis": "https://ursb.go.ug/public-notices/"}


def texte(b):
    open("/tmp/ug.pdf", "wb").write(b)
    subprocess.run("which pdftotext >/dev/null || (sudo apt-get -qq update && sudo apt-get -qq install -y poppler-utils) >/dev/null 2>&1; pdftotext -layout /tmp/ug.pdf /tmp/ug.txt", shell=True)
    return open("/tmp/ug.txt", encoding="utf8", errors="replace").read()


def sonde(R):
    P = R.Poli(); A = "https://obrs-api.ursb.go.ug/namesearch/names?status=De_Registered%2CStruck-off%2C&limit={}&page={}"
    for l, q in ((20, 0), (100, 0), (500, 3), (20, 13071)):
        try:
            c, e, b = P.lire(A.format(l, q)); x = json.loads(b); k = x.get("content") or []
            print(f"[ug] api limite {l} page {q} : {c} {len(b)} o, {len(k)} lignes, {x.get('pagination')}", flush=True)
            for f in ("type", "subType", "status", "brnSource"):
                print("    ", f, collections.Counter(str(v.get(f)) for v in k).most_common(8), flush=True)
            print("     no", collections.Counter(re.sub(r"9+", lambda m: f"9x{len(m[0])}", R.masque(v.get("no"))) for v in k).most_common(8), "dates", collections.Counter(str(v.get("updatedAt"))[:7] for v in k).most_common(5), "crees", sum(bool(v.get("createdAt")) for v in k), flush=True)
        except R.Refus as r:
            print("[ug] refus", r, flush=True); break
        except Exception as r:
            print(f"[ug] api {l} {q} {type(r).__name__} {str(r)[:120]}", flush=True)
    Z = dict(PDF)
    try:
        for d in ("2026-06-18", "2025-12-30", "restaurees"):
            h = P.lire(PAGES[d])[2].decode("utf8", "replace"); Z[d] = re.search(r"https://ursb[.]go[.]ug/wp-content/uploads/[^\"&<> ]+[.]pdf", h.replace("viewer.php?file=", " ")).group(0)
        for d, u in Z.items():
            c, e, b = P.lire(u); t = texte(b); L = [l for l in t.splitlines() if l.strip()]; print(f"[ug] {d} {len(b)} o, {t.count(chr(12))} pages, {len(L)} lignes ; titre {re.sub(r'\\s+', ' ', ' / '.join(L[:1]))[:200]!r} ; nombres {len(set(re.findall(r'8[0-9]{13}', t)))}", flush=True)
            for l in [l for l in L if re.search("(?i)company name|incorporat|BRN|S/?No", l) and not re.search("[0-9]{8}", l)][:2]:
                print("   colonnes", re.sub(r"\s+", " ", l)[:200], flush=True)
            print("   formes", [re.sub(r"[0-9]", "9", re.sub(r"[A-Za-z]", "a", re.sub(r"\s{2,}", " ~ ", l.strip()))).replace("9999999999", "10c") for l in L[50:56]], flush=True)
            print("   nombres", collections.Counter(len(x) for x in re.findall(r"(?<![0-9/-])[0-9]{4,}(?![0-9/-])", t)).most_common(8), "dates", collections.Counter(re.sub("[0-9]", "9", x) for x in re.findall(r"[0-9]{1,4}[/-][0-9]{1,2}[/-][0-9]{2,4}", t)).most_common(6), flush=True)
    except R.Refus as r:
        print("[ug] refus", r, flush=True)
    U = "https://eregistry.ursb.go.ug/name-search"; p, n, g = R._chrome()
    g.on("request", lambda r: "obrs-api" in r.url and print("   demande", r.method, r.url[:150], sorted(r.headers), flush=True))
    try:
        for U in ("https://eregistry.ursb.go.ug/deregistered-entities", U):
            g.goto(U, wait_until="domcontentloaded", timeout=90000); g.wait_for_timeout(9000); h = g.content()
            print(f"[ug] {U} : contrôle {sorted(set(x.lower() for x in re.findall('(?i)recaptcha|hcaptcha|turnstile|captcha', h)))} ; listes {g.evaluate('()=>[...document.querySelectorAll(String.fromCharCode(115)+`elect`)].map(s=>[...s.options].map(o=>o.text+`=`+o.value).join(`|`))')}", flush=True)
    except Exception as r:
        print(f"[ug] {type(r).__name__} {str(r)[:150]}", flush=True)
    n.close(); p.stop()
    for u in ("https://umra.go.ug/licensed-tier-4-microfinance-institutions-and-money-lenders-as-of-march-2022/", "https://umra.go.ug/", "https://qasystem.utb.go.ug/display-licenced/tour-operators", "https://egpuganda.go.ug/", "https://egpuganda.go.ug/suppliers", "https://gpp.ppda.go.ug/", "https://www.nda.or.ug/", "https://ngobureau.go.ug/en", "https://www.unbs.go.ug/", "https://www.ucc.co.ug/", "https://www.ugandainvest.go.ug/", "https://data.gov.ug/", "https://www.kcca.go.ug/", "https://portals.landfolio.com/uganda/", "https://eemis.mglsd.go.ug/companies"):
        try:
            c, e, b = P.lire(u, timeout=60); h = b.decode("utf8", "replace")
            print(f"[ug] {u} : {c} {len(b)} o ; tr {h.count('<tr')} ; titre {re.findall('(?s)<title>(.*?)</title>', h)[:1]} ; liens {sorted(set(x for x in re.findall(r'href=.([^\" >]+)', h) if re.search('(?i)licen[cs]ed|registe?r|supplier|provider|list|compan|[.]pdf|xlsx|csv', x)))[:25]}", flush=True)
        except Exception as r:
            print(f"[ug] {u} : {type(r).__name__} {str(r)[:100]}", flush=True)


def forme(j, n=0):
    if isinstance(j, dict):
        return {k: forme(v, n + 1) for k, v in list(j.items())[:30]} if n < 4 else "{}"
    if isinstance(j, list):
        return [len(j), forme(j[0], n + 1)] if j else []
    return j if isinstance(j, (int, bool)) and abs(j) < 10**7 else type(j).__name__
