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


def pdf_formes(R, b, nom):
    import subprocess
    open("/tmp/g.pdf", "wb").write(b); subprocess.run("which pdftotext >/dev/null || (sudo apt-get -qq update && sudo apt-get -qq install -y poppler-utils) >/dev/null 2>&1; pdftotext -layout /tmp/g.pdf /tmp/g.txt", shell=True)
    t = open("/tmp/g.txt", encoding="utf8", errors="replace").read(); p = t.split("\f"); l = [q for q in t.split("\n") if q.strip()]
    print("   ", nom, "pages", len(p), "lignes", len(l), "lignes numérotées", sum(bool(re.match(r"\s*\d{1,4}[.\s]", q)) for q in l))
    for k in (1, len(p) // 3, len(p) // 2, 2 * len(p) // 3):
        if k < len(p):
            for q in [q for q in p[k].split("\n") if q.strip()][:9]: print("      ", k, re.sub(r"[^\W\d_]", "a", re.sub(r"\d", "9", q))[:210])
    print("    mots de titre", R.pd.Series(re.findall(r"(?m)^\s*((?:Licen[sc]ed|List of|Registered|Status|Name|Facility|License)[A-Za-z ()&/-]{3,60})$", t)).value_counts().head(25).to_dict(), flush=True)


def sonde(R):
    P = R.Poli()
    for u in ("https://www.dha.gov.ae/uploads/022025/List%20of%20Licensed%20Clinic2025233856.pdf", "https://centralbank.ae/media/4azoit5n/cb-register-august-of-2026.pdf"):
        b = lire(R, P, u)
        if b: pdf_formes(R, b, u[-40:])
    for u in ("https://www.uaecma.gov.ae/en/open-data/licensed-companies",):
        b = lire(R, P, u)
        if b:
            x = b.decode("utf-8", "replace"); i = x.find("GeIntegrationResult"); print("    appel", re.sub(r"\s+", " ", x[max(0, i - 1800):i + 900]))
    for u in ("https://www.growth.gov.ae/G2C/", "https://www.moiat.gov.ae/en/open-data/notified-bodies", "https://www.moiat.gov.ae/en/open-data/open-data-policy", "https://www.dubaisouth.ae/en/terms-of-use", "https://www.moet.gov.ae/en/open-data-policy", "https://www.dm.gov.ae/municipality-business/consultants-contractors-and-suppliers-data/", "https://dubailand.gov.ae/en/", "https://mohap.gov.ae/en/w/licensed-medical-facilities-data_2022"):
        b = lire(R, P, u)
        if b:
            x = b.decode("utf-8", "replace"); t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x))); print("    captcha", len(re.findall("(?i)captcha", x)), liens(b, r"(?i)\.(xlsx?|csv|pdf)|Export")[:20])
            print("    licence", [t[max(0, m.start() - 150):m.end() + 250] for m in re.finditer(r"(?i)creative commons|re-?use|licen[sc]e to use|reproduc", t)][:4])


def recolte(R):
    raise RuntimeError("ae : aucune récolte définie")
