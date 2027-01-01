"""Eswatini : listes officielles publiées."""
import html as H, io, json, re, subprocess, urllib.parse

MOTS = re.compile(r"(?i)licen[sc]|regist|regulat|supplier|contractor|director|operator|compan|member|list|entit|accredit|vendor|award|dealer|agent|establish|approved|download|publication|search|open.?data")


def _lie(h, u):
    S = {}
    for a, t in re.findall(r"""(?is)<a[^>]+href\s*=\s*["']([^"']+)["'][^>]*>(.*?)</a>""", h):
        t = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", t))).strip()[:70]; a = urllib.parse.urljoin(u, H.unescape(a).strip()).split("#")[0]
        if a.startswith("http") and (MOTS.search(a) or MOTS.search(t)):
            S.setdefault(a, t)
    return S


def _pdf(b, k="x"):
    subprocess.run("which pdftotext >/dev/null || (sudo apt-get update -qq && sudo apt-get install -y -qq poppler-utils)", shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    open(f"/tmp/{k}.pdf", "wb").write(b)
    return subprocess.run(["pdftotext", "-layout", f"/tmp/{k}.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")


def sonde(R):
    P = R.Poli(); S = {}
    f = lambda k: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", k))).strip()
    for u in """https://online.gov.sz/e-companysearch.aspx
https://online.gov.sz/robots.txt
https://www.cic.co.sz/contractors/contractors-directory/
https://www.cic.co.sz/contractors/verify/
https://www.cic.co.sz/media/publications/
https://www.cic.co.sz/contractors/
https://esppra.co.sz/award_intention.php
https://esppra.co.sz/suspended.php
https://esppra.co.sz/entitydirectory.php
https://esppra.co.sz/supplier_registration.php
https://www.fsra.co.sz/credit-savings-institutions-licensed/
https://www.fsra.co.sz/credit-savings-institutions-deregistered/
https://www.fsra.co.sz/insurance-licensed/
https://www.fsra.co.sz/insurance-deregistered/
https://www.fsra.co.sz/retirement-funds-licensed/
https://www.fsra.co.sz/capital-markets-licensed/
https://esccom.org.sz/esccom-licensees/
https://www.ese.co.sz/trade/securities/
https://www.ese.co.sz/members/stockbrokers/
https://www.centralbank.org.sz/financial-regulation/
https://business-eswatini.co.sz/business-directory-2/
https://business-eswatini.co.sz/terms-and-conditions/
https://www.eswacaa.co.sz/tenders/
https://swsc.co.sz/about/tenders/
https://www.sec.co.sz/
https://investeswatini.org.sz/wp-json/wp/v2/types
https://www.thekingdomofeswatini.com/wp-json/wp/v2/types""".split("\n"):
        try:
            c, e, b = P.lire(urllib.parse.quote(u, safe=":/?=&%"), timeout=90)
            if b[:4] == b"%PDF":
                t = [l for l in _pdf(b).split("\n") if l.strip()]; print("== PDF", u, len(b), len(t), "lignes"); print("\n".join("    " + l[:170] for l in t[:12] + t[len(t) // 2:len(t) // 2 + 14])); continue
            h = b.decode("utf-8", "replace"); x = re.sub(r"(?is)<(script|style|nav|header|footer)[ >].*?</\1>", " ", h); T = re.findall(r"(?is)<tr.*?</tr>", x)
            print("==", u, c, len(b), "tr", len(T), "| form", [re.sub(r"\s+", " ", q)[:200] for q in re.findall(r"(?is)<form[^>]*>", h)][:3], "| champs", re.findall(r"""(?i)<(?:input|select)[^>]*name=["']([^"']+)""", h)[:25], "| api", sorted(set(re.findall(r"""["']([^"'\s]*(?:api/|ajax|\.json|\.php\?)[^"'\s]*)["']""", h)))[:12], "| captcha" if re.search("(?i)captcha|turnstile", h) else "")
            for q in T[:3] + T[len(T) // 2:len(T) // 2 + 2]:
                print("   tr", [f(k)[:40] for k in re.findall(r"(?is)<t[dh].*?</t[dh]>", q)])
            print("   texte", len(f(x)), f(x)[:700]); L = {a: t for a, t in _lie(h, u).items() if re.search(r"(?i)\.pdf|\.xls|\.csv|page=|/page/|term|condition|disclaim|direct|licens|member|award|list", a)}
            for a, t in list(L.items())[:30]:
                print("    ", t, "->", a[:170])
        except Exception as x:
            print("==", u, type(x).__name__, str(x)[:110])
