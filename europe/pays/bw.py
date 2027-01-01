"""Botswana : listes officielles publiées."""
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
    for u in """https://ipms.ppadb.co.bw/
https://www.burs.org.bw/images/img/Award Decision Published on 20th November 2025.pdf
https://www.burs.org.bw/index.php/customsexcisemain/customs-clearance/licencing-of-customs-clearance-agents
https://www.bse.co.bw/companies/
https://www.bse.co.bw/list-of-members-and-participants/
https://www.bse.co.bw/registered-advisors/
https://www.bocra.org.bw/licensing
https://customerportal.bocra.org.bw/OnlineLicenseVerification/verify
http://customerportal.bocra.org.bw/licenseverification/
https://botswanatourism.co.bw/sites/default/files/2025-08/Accomodation%20Directory%202024%20-%202025.pdf
https://www.botswanatourism.co.bw/index.php/publications
http://www.hatab.bw/index.php/members-listings/tour-operators
https://www.statsbots.org.bw/other-publications
https://www.bitc.co.bw/
https://www.competitionauthority.co.bw/
https://www.erb.org.bw/registered-members/
https://registration.erb.org.bw/
https://nic.net.bw/
https://www.lea.co.bw/
https://www.ceda.co.bw/
https://www.bpc.bw/
https://www.wuc.bw/
https://www.debswana.com/
https://eregulations.gov.bw/
https://www.botswanatradeportal.org.bw/
https://www.maz.co.bw/
https://www.reac.co.bw/
https://archive.gazettes.africa/archive/bw/
https://archive.gazettes.africa/archive/sz/""".split("\n"):
        try:
            c, e, b = P.lire(urllib.parse.quote(u, safe=":/?=&%"), timeout=90)
            if b[:4] == b"%PDF":
                t = [l for l in _pdf(b).split("\n") if l.strip()]; print("== PDF", u, len(b), len(t), "lignes"); print("\n".join("    " + l[:170] for l in t[:12] + t[len(t) // 2:len(t) // 2 + 14])); continue
            h = b.decode("utf-8", "replace"); x = re.sub(r"(?is)<(script|style|nav|header|footer)[ >].*?</\1>", " ", h); T = re.findall(r"(?is)<tr.*?</tr>", x)
            print("==", u, c, len(b), "tr", len(T), "| form", [re.sub(r"\s+", " ", q)[:200] for q in re.findall(r"(?is)<form[^>]*>", h)][:3], "| champs", re.findall(r"""(?i)<(?:input|select)[^>]*name=["']([^"']+)""", h)[:25], "| api", sorted(set(re.findall(r"""["']([^"'\s]*(?:api/|ajax|\.json|\.php\?)[^"'\s]*)["']""", h)))[:12], "| captcha" if re.search("(?i)captcha|turnstile", h) else "")
            for q in T[:3] + T[len(T) // 2:len(T) // 2 + 2]:
                print("   tr", [f(k)[:40] for k in re.findall(r"(?is)<t[dh].*?</t[dh]>", q)])
            print("   texte", len(f(x)), f(x)[:500]); L = {a: t for a, t in _lie(h, u).items() if re.search(r"(?i)\.pdf|\.xls|\.csv|page=|/page/|term|condition|disclaim|direct|licens|member|award|list", a)}
            for a, t in list(L.items())[:30]:
                print("    ", t, "->", a[:170])
        except Exception as x:
            print("==", u, type(x).__name__, str(x)[:110])
