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
# listes du registre, de la plus récente à la plus ancienne : (date de la liste, fichier)
LISTES = (("2026-12", "2026/12/Reg_Fees_2027_DOM.pdf"), ("2026-12", "2026/12/Reg_Fees_2027_GBC_GBCF.pdf"), ("2026-12", "2026/12/Reg_Fees_2027_GLB_GLBF.pdf"), ("2026-12", "2026/12/Reg_Fees_2027_AUTH.pdf"),
          ("2025-12", "2025/12/List-of-Companies-with-Registration-Fees-Due-2026-as-at-16-December-2025.pdf"), ("2024-12", "2025/08/List-of-Companies-with-respective-registration-fee-for-year-2025.pdf"),
          ("2024-12n", "2025/08/List-of-companies-with-NO-yearly-registration-fees-2025.pdf"))
COMP = "2025/12/List-of-Compounding-fees-due-as-at-15.12.2025-website.pdf"
TAXES = ("2025/09/Trade-Fees-Payable-for-Installment-July-2023-to-Dec-2023-Due-By-20.01.2024.pdf", "2025/09/Trade-Fees-Payable-for-Installment-July-2023-to-Dec-2023-Due-By-20.01.2024-part-2.pdf", "2025/09/Trade-Fees-Payable-for-Installment-January-2023-to-June-2023-Due-By-30.06.2023.pdf")
AVIS = (("2020-10-20", "2025/09/NOTICE-UNDER-SECTION-311.-G-GAZ-20-oct.pdf"), ("2020-10-05", "2025/09/NOTICE-UNDER-SECTION-311.-G-GAZ-05-oct.pdf"), ("2020-03-02", "2025/09/NOTICE-UNDER-SECTION-311-dated-02-03-2020.pdf"), ("2020-09-02", "2025/09/NOTICE-UNDER-SECTION-311-1-CA.pdf"),
        ("2021-03", "2025/09/NOTICE-march-21.pdf"), ("2021-01", "2025/09/notice-jan-2021.pdf"))
CODES = "2025/09/Trade_code_NSIC_Active_Full-List-28-MAY-2024-12.09.24-updated.pdf"
TVA = "https://www.mra.mu/download/ListofVATRegPersons.pdf"
MOTIF = re.compile(r"^\s*([A-Z]{1,3}) ?(\d{1,7})\s+(\S.*)$")


def norme(l, n):   # numéro de dossier du registre, sans zéros de tête
    return f"{l}{int(n)}"


def brn(x):   # numéro BRN (lettre, année sur 2 chiffres, dossier sur 6 chiffres) -> numéro de dossier
    return norme(x[0], x[3:]) if re.fullmatch(r"[A-Z]\d{8}", x) else None


def lit(P, u, cache={}):
    if u not in cache:
        c, e, b = P.lire(u if u[:4] == "http" else B + u, timeout=600)
        if c != 200 or b[:4] != b"%PDF":
            raise RuntimeError(f"mu : {u[-60:]} : HTTP {c}, {len(b)} o")
        cache[u] = textes(b)
    return cache[u]


def simple(t):   # numéro, nom, catégorie, nature
    D, rate = {}, 0
    for l in t.replace(chr(12), "\n").split("\n"):
        m = MOTIF.match(l)
        if not m:
            rate += bool(re.match(r"^\s*[A-Z]{1,3}\d{2,}", l)); continue
        r = re.sub(r"\s+[\d,]+(?:\.\d\d)?(?:\s+20\d\d)?\s*$", "", m[3]).rstrip()
        k = re.search(r"\s+(DOMF?|GBCF?|GLBF?|AUTHF?|GBC ?[12])(?:\s+([A-Z]{3}))?$", r)
        nom = re.sub(r"\s+", " ", r[:k.start()] if k else r).strip()
        D.setdefault(norme(m[1], m[2]), (nom, k[1] if k else "", (k[2] or "") if k else ""))
    return D, rate


def tva(t):
    L = {}
    for l in t.replace(chr(12), "\n").split("\n"):
        m = re.match(r"^\s*(?:VAT)?(\d{7,8})\s+([A-Z]\d{6,9}[A-Z]?)\s+(\S.*)$", l)
        if m and m[2][0] != "I":
            p = re.split(r"\s{2,}", m[3].strip()); L[m[2]] = (p[0], p[1] if len(p) > 1 else "")
    return L


def taxes(t):   # BRN, nom (s'il tient sur la ligne), code d'activité ; jamais les particuliers
    L = {}
    for l in t.replace(chr(12), "\n").split("\n"):
        m = re.match(r"^\s*([A-HJ-Z]\d{8})\s+(.*?)\s*\b(\d{5})\b", l)
        if m:
            n = L.setdefault(m[1], ["", []]); n[0] = n[0] or re.sub(r"\s+", " ", m[2]).strip(); m[3] in n[1] or n[1].append(m[3])
    return L


def comp(t):
    return {norme(m[1], m[2]): (m[4], m[5], re.sub(r"\s+", " ", m[3]).strip()) for m in re.finditer(r"(?m)^\s*([A-Z]{1,3})(\d{1,7})\b(.*?)\b([A-Z]{2,5})\s+((?:19|20|18)\d\d-\d\d-\d\d)", t)}


def sonde(R):
    import collections
    P = R.Poli(); S = {}; C = collections.Counter
    cle = lambda x: re.sub(r"\W", "", x.upper())
    for d, u in LISTES:
        D, rate = simple(lit(P, u)); S[u] = D
        print(u[-60:], len(D), "ratées", rate, "lettres", C(re.sub(r"\d", "", k) for k in D).most_common(6), "cat", C(v[1:] for v in D.values()).most_common(8), "vides", sum(not v[0] for v in D.values()), "long", max(len(v[0]) for v in D.values()), flush=True)
    K = list(S); tout = {}
    for a in K:
        for k, v in S[a].items():
            tout.setdefault(k, v)
        print(a[-50:], "communs", [len(S[a].keys() & S[b].keys()) for b in K], "cumul", len(tout), flush=True)
    V = tva(lit(P, TVA)); print("TVA", len(V), C(k[0] + str(len(k)) for k in V).most_common(9)); m = {brn(k): v for k, v in V.items() if brn(k)}
    q = [k for k in m if k in tout]; print("TVA trouvés", len(q), "sur", len(m), "; même nom", sum(cle(m[k][0])[:12] == cle(tout[k][0])[:12] for k in q), "; lettres absentes", C(k[0] for k in m if k not in tout), flush=True)
    for k in [k for k in q if cle(m[k][0])[:12] != cle(tout[k][0])[:12]][:12]:
        print("   ", k, m[k][0][:50], "|", tout[k][0][:50])
    print("   absents", [(k, v[0][:40]) for k, v in m.items() if k not in tout and k[0] == "C"][:8])
    E = comp(lit(P, COMP)); print("COMP", len(E), C(v[0] for v in E.values()).most_common(8), "dans tout", len(E.keys() & tout.keys()), flush=True)
    for s in C(v[0] for v in E.values()):
        k = [x for x in E if E[x][0] == s]; print("    ", s, len(k), "dans liste 2025-12", len(set(k) & S[K[4]].keys()), "dates", min(E[x][1] for x in k), max(E[x][1] for x in k))
    X = {}
    for u in TAXES:
        t = taxes(lit(P, u)); X.update(t); print("TAXES", len(t), C(k[0] for k in t).most_common(6), "sans nom", sum(not v[0] for v in t.values()), flush=True)
    b = {brn(k): v for k, v in X.items() if brn(k)}; print("TAXES dans tout", len(b.keys() & tout.keys()), "sur", len(b), C(k[0] for k in b if k not in tout), "codes", C(c for v in b.values() for c in v[1]).most_common(5))
    for d, u in AVIS:
        D, rate = simple(lit(P, u)); print("AVIS", d, len(D), rate, "dans tout", len(D.keys() & tout.keys()), "dans 2024-12+", flush=True)
    voir(P, R, B + CODES, 25)
    n = [int(k[1:]) for k in tout if k[0] == "C"]; print("dossiers par tranche de 10 000", sorted(C(x // 10000 for x in n).items()))
    for h in ("https://mauritiuslii.org/gazettes/", "https://mauritiuslii.org/en/gazettes/", "https://labour.govmu.org/Pages/Registry-of-Associations.aspx"):
        page(P, R, h, 40, re.compile("(?i)gazette|list|regist"))
