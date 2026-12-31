"""Maroc : recherche de listes officielles d'entreprises."""
import re, json, urllib.parse


def lire(R, P, u, **k):
    try:
        c, e, b = P.lire(u, **k); print(f"[ma] {c} {e.get('Content-Type')} {len(b)} {e.get('Content-Length')} {u[:150]}", flush=True); return b if c == 200 else b""
    except Exception as x:
        print(f"[ma] {type(x).__name__} {str(x)[:150]} {u[:150]}", flush=True); return b""


GEN = set("""sarl sarlau au sa sas snc société societe societé sociéte à a responsabilité limitée limite limitee responsabilite associé associe unique constitution constituée dissolution anticipée
liquidation clôture cloture de la du des d le les l et en un une est capital siège siege social sociale objet durée duree dénomination denomination registre commerce n° numéro numero ice rc r.c i.c.e forme juridique
pour avis extrait mention cession parts sociales tribunal dépôt depot légal legal a été ete effectué effectue greffe dirhams dhs dh anonyme transfert modification modifié statuts gérant gerant gérance par acte sous sous-seing seing privé prive date
il établi etabli ayant caractéristiques caracteristiques suivantes suite aux termes assemblée assemblee générale generale extraordinaire associés associes ont décidé decide décidé qui précède l'original annonce légale immatriculé immatriculée
immatriculation première premiere instance commercial i ii iii iv v été rédigé redige réalisé fait ans années nouvelle nouveau augmentation changement avenant procès-verbal pv tenue siégeant siège: gérants liquidateur nommé démission désignation
fiduciaire adresse tél tel fax cabinet comptable avis partie parties soussigné succursale fonds donation continuation activité fermeture nomination president conseil d'administration administrateur approuvé ratifié bis immatriculées désignées
que the du d'une d'un sera à: sur son sa ses dont comme suit suit: est: porté montant divisé actuel ancien procédé procédée cadre sis""".split())


def masq(R, l):
    return " ".join(w if w.lower().strip(".,:;()«»-_/\"") in GEN or w.lower().replace("’", "'").split("'")[-1].strip(".,:;") in GEN else R.masque(w) for w in l.split())[:130]


def sonde(R):
    import subprocess, collections
    P = R.Poli(); S = "https://www.sgg.gov.ma"
    for p in ("/BulletinOfficiel.aspx", "/arabe/BulletinOfficiel.aspx"):
        try:
            c, e, b = P.lire(S + p)
        except Exception as x:
            print(type(x).__name__, x); continue
        t = b.decode("utf-8", "replace"); ck = "; ".join(x.split(";")[0] for x in e.get_all("Set-Cookie") or [])
        jet = (re.findall(r'name="__RequestVerificationToken"[^>]*value="([^"]+)"', t) or [""])[0]
        J = [x for x in re.findall(r"(?s)<script[^>]*>(.*?)</script>", t) if "TableListBO" in x]
        print(p, len(J), "modules", re.findall(r"var ModuleId = (\d+)", t), "menus", sorted({x for x in re.findall(r">([^<>]*(?:nnonces|dition|قضائية|نشرة)[^<>]*)<", t)})[:25], flush=True)
        for j in J[:1]:
            print("   js", re.sub(r"\s+", " ", j)[600:4500], flush=True)
        for j in J:
            m, tab = re.search(r"ModuleId = (\d+)", j).group(1), re.search(r"TabId = (\d+)", j).group(1)
            try:
                c, e2, b = P.lire(S + "/DesktopModules/MVC/TableListBO/BO/AjaxMethod", entetes={"ModuleId": m, "TabId": tab, "RequestVerificationToken": jet, "Cookie": ck, "X-Requested-With": "XMLHttpRequest"})
                print("   liste", m, tab, c, len(b), e2.get("Content-Type"), flush=True); r = json.loads(b); r = json.loads(r) if isinstance(r, str) else r
                print("   ", len(r), {k: str(v)[:90] for k, v in r[0].items()}, {k: str(v)[:90] for k, v in r[-1].items()}); s = json.dumps(r)
                print("   ", collections.Counter(re.sub(r"\d+", "9", x) for x in re.findall(r"[\w/%. -]+\.pdf", s, re.I)).most_common(25), flush=True)
            except Exception as x:
                print("   liste", m, tab, type(x).__name__, str(x)[:200], flush=True)
    b = lire(R, P, S + "/BO/AR/3111/2026/BOAL_5954.pdf", timeout=900)
    open("/tmp/a.pdf", "wb").write(b)
    for a, z in ((60, 60), (330, 331), (600, 600)):
        t = subprocess.run(["pdftotext", "-f", str(a), "-l", str(z), "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf8", "replace")
        print("== page", a, len(t)); print("\n".join("|" + masq(R, l) for l in t.splitlines() if l.strip())[:9000], flush=True)


def recolte(R):
    raise RuntimeError("pas encore de source")
