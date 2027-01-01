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


def medias(P, R, b, pages=40, mots=None):
    n = 0
    try:
        for p in range(1, pages + 1):
            c, e, o = P.lire(f"{b}/wp-json/wp/v2/media?per_page=100&page={p}&media_type=application&_fields=source_url,date")
            if c != 200 or o[:1] != b"[":
                print(f"[{b}] médias p{p} : HTTP {c}, {len(o)} o", flush=True); break
            L = json.loads(o); n += len(L)
            for x in L:
                if not mots or mots.search(x["source_url"]):
                    print("   ", x["source_url"][:190], flush=True)
            if len(L) < 100:
                break
        print(f"[{b}] {n} documents", flush=True)
    except R.Refus as x:
        print("REFUS", x, flush=True)
    except Exception as x:
        print("ERR", b, type(x).__name__, str(x)[:120], flush=True)


def regle(R, h, u="/"):   # pourquoi un site est écarté : règle écrite ou fichier illisible (aucune demande en plus)
    ok = R.permis(f"https://{h}{u}"); r = R.permis.__defaults__[0].get(f"https://{h}")
    print(f"ROBOTS {h} : permis {ok} ; illisible {getattr(r, 'disallow_all', None)} ; règles {str(r)[:500]!r}", flush=True)


def sonde(R):
    P = R.Poli()
    for h in ("archive.gazettes.africa", "data.govmu.org", "cidb.govmu.org", "publicprocurement.govmu.org", "registrarassociations.govmu.org", "www.bom.mu", "ncsr.mu", "africanlii.org", "mauritiuslii.org", "www.fscmauritius.org", "insolvency.govmu.org", "gpo.govmu.org"):
        regle(R, h)
    GZ = re.compile("(?i)gazette|/mu")
    page(P, R, "https://africanlii.org/en/gazettes/mu/", 80, GZ); page(P, R, "https://africanlii.org/en/gazettes/mu/2020/", 30, GZ)
    medias(P, R, "https://companies.govmu.org/cbrd"); medias(P, R, "https://tourismauthority.mu", 20, MOTS); medias(P, R, "https://edbmauritius.org", 20, re.compile("(?i)direct|list|export|regist"))
    for u in ("https://www.mra.mu/", "https://edbmauritius.org/newsroom/mauritius-e-export-directory", "https://ppo.govmu.org/Pages/ICTCompany.aspx", "https://cooperatives.govmu.org/pages/directory/product-category.aspx", "https://mdpa.govmu.org/mdpa/index.php/ict-directory/", "https://www.mcci.org/en/membership/members-directory/", "https://insolvency.govmu.org/", "https://gpo.govmu.org/", "https://www.icta.mu/", "https://www.gra.govmu.org/", "https://www.cebmauritius.com/", "https://labour.govmu.org/", "https://ncss.govmu.org/", "https://health.govmu.org/", "https://business.govmu.org/", "https://industry.govmu.org/", "https://www.sme.mu/", "https://www.smemu.mu/", "https://www.eprocurement.govmu.org/", "https://eproc.publicprocurement.govmu.org/", "https://attorneygeneral.govmu.org/", "https://www.freeport.mu/"):
        page(P, R, u, 45)
