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
    P = R.Poli(); Z = dict(PDF)
    try:
        for q in ("deregist", "struck", "restored", "list", "companies", "names"):
            c, e, b = P.lire(f"https://ursb.go.ug/wp-json/wp/v2/media?per_page=100&search={q}"); x = json.loads(b) if c == 200 else []
            print(f"[ug] médias {q} : {c} {len(x)} ; {[v['source_url'].split('uploads/')[-1] for v in x if re.search('(?i)[.](pdf|xlsx?|csv|docx?)$', v['source_url'])][:40]}", flush=True)
        for d in ("2026-06-18", "2025-12-30", "restaurees"):
            h = P.lire(PAGES[d])[2].decode("utf8", "replace"); Z[d] = re.search(r"https://ursb[.]go[.]ug/wp-content/uploads/[^\"&<> ]+[.]pdf", h.replace("viewer.php?file=", " ")).group(0)
        N = {}
        for d, u in Z.items():
            t = texte(P.lire(u)[2]); L = [l for l in t.splitlines() if l.strip()]; anc = [bool(re.search(r"(?<![0-9])[0-9]{13,14}(?![0-9])", l)) for l in L]
            nus = sum(1 for l, a in zip(L, anc) if a and not re.search(r"[A-Za-z]{2}", l)); av = ap = 0
            for k, (l, a) in enumerate(zip(L, anc)):
                if not a:
                    av += k > 0 and anc[k - 1] and bool(re.search(r"[A-Za-z]{2}", L[k - 1])); ap += k + 1 < len(L) and anc[k + 1] and bool(re.search(r"[A-Za-z]{2}", L[k + 1]))
            N[d] = set(re.findall(r"(?<![0-9])[0-9]{14}(?![0-9])", t))
            print(f"[ug] {d} : {sum(anc)} lignes à numéro ({len(N[d])} distincts), dont sans nom {nus} ; {len(anc) - sum(anc)} autres lignes, précédées d'un nom {av}, suivies d'un nom {ap} ; débuts des numéros {collections.Counter(x[:4] for x in N[d]).most_common(6)}", flush=True)
            D = collections.Counter(); 
            for a, s1, b1, c1 in re.findall(r"(?<![0-9])([0-9]{1,4})([/.-])([0-9]{1,2})[/.-]([0-9]{2,4})(?![0-9])", t):
                D[("a" * len(a) if len(a) == 4 else ">12" if int(a) > 12 else "<=12") + s1 + (">12" if int(b1) > 12 else "<=12") + s1 + str(len(c1))] += 1
            print("   dates", D.most_common(10), flush=True)
            au = [re.sub(r"[0-9]", "9", re.sub(r"[A-Za-z]", "a", re.sub(r"\s{2,}", " ~ ", l.rstrip()))) for l, a in zip(L, anc) if not a]; print("   autres", au[5:12], au[len(au) // 2:len(au) // 2 + 4], flush=True)
        for a in N:
            print("   communs", a, {b: len(N[a] & N[b]) for b in N if b != a}, flush=True)
        print("   total distinct", len(set().union(*N.values())), flush=True)
    except R.Refus as r:
        print("[ug] refus", r, flush=True)
    for u in ("https://www.ppdaproviders.ug/providers?sl=2", "https://ngobureau.go.ug/en/updated-national-ngo-register", "https://registry.ucc.co.ug/", "https://qasystem.utb.go.ug/display-licenced/accommodation", "https://umra.go.ug/wp-json/wp/v2/media?per_page=100&search=licen", "https://umra.go.ug/wp-json/wp/v2/media?per_page=100&search=list", "https://ngobureau.go.ug/en/publications", "https://umra.go.ug/wp-content/uploads/2023/06/MFI.pdf"):
        try:
            c, e, b = P.lire(u, timeout=60); h = b.decode("utf8", "replace")
            print(f"[ug] {u} : {c} {e.get('Content-Type')} {len(b)} o ; tr {h.count('<tr')} ; th {[re.sub('<[^>]+>', '', x).strip()[:30] for x in re.findall('(?s)<th[ >].*?</th>', h)][:12]} ; fichiers {sorted(set(re.findall(r'https?:[^\" <>]+?[.](?:pdf|xlsx?|csv)', h)))[:30]} ; pages {sorted(set(re.findall(r'page(?:_num)?=[0-9]+', h)))[-6:]} ; liens {sorted(set(x for x in re.findall(r'href=.([^\" >]+)', h) if re.search('(?i)licen[cs]e|registe?r|supplier|provider|list|export|api', x)))[:14]}", flush=True)
        except Exception as r:
            print(f"[ug] {u} : {type(r).__name__} {str(r)[:100]}", flush=True)


def forme(j, n=0):
    if isinstance(j, dict):
        return {k: forme(v, n + 1) for k, v in list(j.items())[:30]} if n < 4 else "{}"
    if isinstance(j, list):
        return [len(j), forme(j[0], n + 1)] if j else []
    return j if isinstance(j, (int, bool)) and abs(j) < 10**7 else type(j).__name__
