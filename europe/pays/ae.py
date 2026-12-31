"""Émirats arabes unis : sources officielles publiées (portails de données ouvertes, registres de zones franches)."""
import json, re, urllib.parse

Q = urllib.parse.quote


def lire(R, P, u, **k):
    try:
        c, h, b = P.lire(u, timeout=60, **k)
        print(f"[ae] {u[:150]} : {c} {h.get('Content-Type')} {len(b)} o", flush=True); return b if c == 200 else None
    except R.Refus as e:
        print(f"[ae] REFUS {e}", flush=True)
    except Exception as e:
        print(f"[ae] {u[:110]} : {type(e).__name__} {str(e)[:120]}", flush=True)


def liens(b, m):
    x = b.decode("utf-8", "replace")
    return list(dict.fromkeys(h[:170] for h in re.findall(r'(?:href|src|action)="([^"]+)"', x) if re.search(m, h)))


def forme(b, n=1500):   # balises de formulaire, noms de champs, adresses de scripts : aucune donnée
    x = b.decode("utf-8", "replace")
    t = [re.sub(r"\s+", " ", re.sub(r'value="[^"]{40,}"', 'value="…"', q))[:200] for q in re.findall(r"(?s)<(?:form|input|select|iframe|script|table|th)\b[^>]*>", x)]
    print("    balises", t[:45]); print("    appels", list(dict.fromkeys(re.findall(r"""["'](?:https?:)?[/\w.:-]*(?:api|search|director|regist|remot)[\w./?=&-]*["']""", x, re.I)))[:30], "lignes", len(re.findall("<tr", x)), "options", len(re.findall("<option", x)), flush=True)


def tableur(R, f, nom, n=3):   # feuilles : taille, en-têtes (textes communs des 14 premières lignes), formes masquées
    import io
    try:
        o = R.pd.read_excel(io.BytesIO(f), sheet_name=None, header=None)
    except Exception as e:
        print("    ", nom, type(e).__name__, str(e)[:100]); return
    for k, v in list(o.items())[:14]:
        if len(v) < 40 and "ata" in k and "eta" in k: continue
        lig = next((i for i in range(min(14, len(v))) if v.iloc[i].notna().sum() >= max(2, .7 * v.shape[1])), 0)
        print("    ", nom[:50], "|", k[:30], v.shape, "titres", [str(q)[:40] for q in v.iloc[lig]][:18], "| formes", [R.masque(q)[:22] for q in v.iloc[min(lig + 2, len(v) - 1)]][:18], flush=True)


def sonde(R):
    P = R.Poli(); import html as H
    b = lire(R, P, "https://www.dhcc.ae/community_all_pagination?page=1", entetes={"X-Requested-With": "XMLHttpRequest"})
    if b:
        x = b.decode("utf-8", "replace"); print("    pages", max([int(q) for q in re.findall(r"page=(\d+)", x)] or [0])); print("    squelette", re.sub(r">[^<]+<", lambda m: ">" + R.masque(m.group(0)[1:-1].strip())[:20] + "<", re.sub(r"\s+", " ", re.sub(r'(href|src|alt|title)="[^"]*"', "", x)))[:1800])
    b = lire(R, P, "https://www.moiat.gov.ae/api/OpenDataDocumentLibrary/ICVSupplierExportToExcel/?icvsupplierscompany=&icvsupplierscategory=")
    if b: print("    signature", b[:4]); tableur(R, b, "ICV")
    vus = {}
    for i in range(1, 27):
        b = lire(R, P, f"https://www.moiat.gov.ae/en/open-data?page={i}")
        if not b: break
        x = b.decode("utf-8", "replace"); n0 = len(vus)
        for h, t in re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', x):
            if re.search(r"(?i)\.(xlsx?|csv)|/open-data/[a-z]|ExportTo", h): vus.setdefault(H.unescape(h), re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", t)).strip()[:80])
        if i > 1 and len(vus) == n0: break
    print("    MOIAT", len(vus)); [print("      ", h[-130:], "|", t) for h, t in vus.items()]
    b = lire(R, P, "https://www.moet.gov.ae/en/moec-opendata?delta=60")
    if b:
        for u in dict.fromkeys(H.unescape(q) for q in re.findall(r'href="([^"]*documents/[^"]+)"', b.decode("utf-8", "replace"))):
            nom = urllib.parse.unquote(u)
            if re.search("final%20lists|final lists|2025.xlsx.*|2024.xlsx", nom) and re.search("final|فروع الشركات|الوكالات|المساهمة", nom):
                f = lire(R, P, urllib.parse.quote(urllib.parse.unquote(urllib.parse.urljoin("https://www.moet.gov.ae/", u)), safe=":/?&=%"))
                if f: tableur(R, f, nom.split("/")[-2])
    for u in ("https://www.dha.gov.ae/en/open-data", "https://mohap.gov.ae/en/w/licensed-medical-facilities-data_2022", "https://mohap.gov.ae/en/open-data/mohap-open-data?page=1", "https://dubailand.gov.ae/en/eservices/all-services?id=17769", "https://centralbank.ae/media/4azoit5n/cb-register-august-of-2026.pdf"):
        b = lire(R, P, u)
        if b: print("   ", liens(b, r"(?i)\.(xlsx?|csv|pdf)|open-?data|licens|search-for|page=")[:60])


def recolte(R):
    raise RuntimeError("ae : aucune récolte définie")
