"""Nauru : avis de la Gazette (licences commerciales), site du gouvernement. PacLII refuse (403) : ne pas le lire, sous aucune de ses adresses."""
import re


def voir(P, u, n=700, tous=False, m=60):
    try:
        c, e, b = P.lire(u, timeout=60); t = b.decode("utf8", "replace")
        print("==", u, c, len(b), e.get("Content-Type"), e.get("Last-Modified"))
        if b[:4] == b"%PDF":
            return b
        x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style|header|nav).*?</\1>", " ", t))); i = max(0, x.find("Skip to"))
        print("  ", x[i:i + n]); L = list(dict.fromkeys(re.findall(r'(?i)(?:href|src)="([^"#]+)"', t)))
        print("  ", len(L), "liens", [l for l in L if tous or re.search(r"(?i)\.pdf|xls|csv|docx|regist|licen|compan|member|director|gazet|notice|publication|accommod", l)][:m])
        return t
    except Exception as x:
        print("==", u, type(x).__name__, str(x)[:200])


def outil():
    import subprocess
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def texte(b):
    import subprocess
    open("/tmp/nr.pdf", "wb").write(b)
    return subprocess.run(["pdftotext", "-layout", "/tmp/nr.pdf", "-"], capture_output=True).stdout.decode("utf8", "replace")


G = "https://www.nauru.gov.nr/government-information-office/government-gazette/gazette-%d.aspx"


def liens(P, an):
    import html, urllib.parse
    c, e, b = P.lire(G % an, timeout=90); t = b.decode("utf8", "replace")
    return c, t, list(dict.fromkeys((urllib.parse.urljoin(G % an, html.unescape(u)), re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", html.unescape(x))).strip()) for u, x in re.findall(r'(?is)<a [^>]*href="([^"#]+)"[^>]*>(.*?)</a>', t) if re.search(r"(?i)\.(pdf|docx?)|/media/", u)))


GEN = set("""business name names proprietor licensee licence licences license item dated expiring expiry date district no number registration registered registrar corporation corporations company companies limited ltd inc incorporated trading enterprise enterprises services store shop the of for and to act notice public gazette under section new renewal renewed cancelled cancellation struck strike off dissolved dissolution deregistered deregistration register trust partnership association associations type address yaren boe aiwo meneng denigomodu nibok uaboe baitsi baiti ewa anetan anabar ijuw anibare buada location list following has have been is are that by pursuant hereby given approved granted holding holdings group pty status active foreign international nauru naoero renew late fee department justice secretary january february march april may june july august september october november december""".split())


def voile(l):   # journal d'essai : les mots hors du vocabulaire général sont remplacés par leur forme
    return re.sub(r"[^\W\d_]+", lambda m: m[0] if m[0].lower() in GEN else "x" * len(m[0]), l)


def sonde(R):
    import urllib.parse, collections
    outil(); P = R.Poli(); T = [(2026, x) for x in liens(P, 2026)[2]] + [(2024, x) for x in liens(P, 2024)[2][60:90]]; C = collections.Counter(); vus = 0
    for an, (u, nom) in T:
        try:
            c, e, b = P.lire(urllib.parse.quote(u, safe=":/%?=&(),'"), timeout=200)
        except R.Refus as x:
            print("REFUS", x); break
        except Exception as x:
            print("panne", nom, type(x).__name__); continue
        t = texte(b) if b[:4] == b"%PDF" else ""; C["lus"] += 1; C["vides"] += len(t.strip()) < 200
        A = re.findall(r"(?im)^.*(?:business licen[cs]|business name|corporations act|registrar of corp|registration of corp|partnership act|trusts act|associations act|beneficial).*$", t)
        if A:
            C["avis"] += 1; print("--", nom, len(t), [voile(re.sub(r"\s+", " ", a).strip())[:110] for a in A[:3]])
            if len(t) > 2500 and re.search(r"(?i)expir|proprietor|licensee|struck|registered", t) and vus < 14:
                vus += 1; print("\n".join(voile(l)[:190] for l in t.split("\n") if l.strip())[:3500])
    print(C)
