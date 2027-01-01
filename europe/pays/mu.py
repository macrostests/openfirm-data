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


B = "https://companies.govmu.org/cbrd/wp-content/uploads/"


def sonde(R):
    P = R.Poli()
    for u in ("2026/12/Reg_Fees_2027_DOM.pdf", "2026/12/Reg_Fees_2027_GBC_GBCF.pdf", "2026/12/Reg_Fees_2027_GLB_GLBF.pdf", "2026/12/Reg_Fees_2027_AUTH.pdf", "2025/12/List-of-Companies-with-Registration-Fees-Due-2026-as-at-16-December-2025.pdf", "2025/12/List-of-Compounding-fees-due-as-at-15.12.2025-website.pdf",
              "2025/08/List-of-Companies-with-respective-registration-fee-for-year-2025.pdf", "2025/08/List-of-companies-with-NO-yearly-registration-fees-2025.pdf", "2025/09/Trade-Fees-Payable-for-Installment-July-2023-to-Dec-2023-Due-By-20.01.2024.pdf", "2025/09/Trade-Fees-Payable-for-Installment-July-2023-to-Dec-2023-Due-By-20.01.2024-part-2.pdf",
              "2025/09/Trade-Fees-Payable-for-Installment-January-2023-to-June-2023-Due-By-30.06.2023.pdf", "2026/07/CBRD-Payment-of-Trade-Fees-2026-2027_-1.pdf", "2025/09/NOTICE-UNDER-SECTION-311.-G-GAZ-20-oct.pdf", "2025/09/NOTICE-UNDER-SECTION-311.-G-GAZ-05-oct.pdf", "2025/09/NOTICE-UNDER-SECTION-311-dated-02-03-2020.pdf",
              "2025/09/NOTICE-UNDER-SECTION-311-1-CA.pdf", "2025/09/NOTICE-march-21.pdf", "2025/09/notice-jan-2021.pdf", "2025/09/GN766.pdf", "2025/09/GENERAL-NOTICE-N1.pdf", "2025/09/GENERAL-NOTICE-N2.pdf", "2025/09/GENERAL-NOTICE-N3.pdf", "2025/09/Main_061021_pg-4260.pdf"):
        t = voir(P, R, B + u, 8); print("    numéros", len(set(re.findall(r"(?m)^\s*(\S*\d\S*)", t))), "pages sans texte", sum(len(p.strip()) < 20 for p in t.split(chr(12))) - 1, flush=True)
    for u in ("2026/05/updated-2026-Statistical-Highlights-April-2026.pdf", "2025/09/STATS-AS-AT-29.01.2023.pdf"):
        print(voir(P, R, B + u, 1)[:3500], flush=True)
