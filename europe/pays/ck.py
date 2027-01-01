"""Îles Cook : listes officielles d'entreprises (tourisme, place financière)."""
import re


def voir(P, u, n=700, motif="", m=60):
    try:
        c, e, b = P.lire(u, timeout=60); t = b.decode("utf8", "replace")
        print("==", u, c, len(b), e.get("Content-Type"), e.get("Last-Modified"))
        if b[:4] == b"%PDF":
            return b
        x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style|header|nav|svg).*?</\1>", " ", t)))
        print("  ", x[:n]); L = list(dict.fromkeys(re.findall(r'(?i)(?:href)="([^"#]+)"', t)))
        print("  ", len(L), "liens", [l for l in L if re.search(motif or r"(?i)\.pdf|xls|csv|docx|regist|licen|compan|member|director|gazet|notice|publication|accommod", l)][:m])
        return t
    except Exception as x:
        print("==", u, type(x).__name__, str(x)[:200])


net = lambda v: re.sub(r"\s+", " ", __import__("html").unescape(re.sub(r"<[^>]+>", " ", v)).replace("\xa0", " ").replace("’", "'")).strip()
SOC = re.compile(r"(?i)\b(limited|ltd|inc|corporation|company|partnership|bank)\b")


OFFRE = re.compile(r"(?i)\b(?:at|with|by)\b|island night|buffet|guided tour$|\bclass(?:es)?$|\blessons?$|conservation area|cross.island|\btrail$|\bmarket$|church")   # une visite ou une soirée, pas un prestataire


def tourisme(P):
    S, ecartees = {}, 0
    for chemin, act in (("where-to-stay", "Accommodation"), ("things-to-do", "Activities")):
        for page in ("", "?page=1", "?page=2"):
            c, e, b = P.lire(f"https://cookislands.travel/{chemin}{page}"); t = b.decode("utf8", "replace"); n = 0; avant = len(S)
            if c != 200 or len(t) < 50000:
                raise RuntimeError(f"{chemin}{page} : HTTP {c}, {len(t)} car.")
            for m in re.finditer(r'(?s)<a class="views-row" href="/supplier/([\w%-]+)">(.*?)</a>', t):
                nom = re.search(r'(?s)views-field-title"><span class="field-content">(.*?)</span>', m[2]); ile = re.search(r'(?s)class="island">(.*?)</div>', m[2]); n += 1
                if nom and act == "Activities" and OFFRE.search(net(nom[1])):
                    ecartees += 1; continue
                if nom and net(nom[1]):
                    x = S.setdefault(m[1], [net(nom[1]), net(ile[1]) if ile else "", set()]); x[2].add(act)
            print(chemin, page, "cartes", n, "nouvelles", len(S) - avant, flush=True)
            if len(S) == avant:
                break
    print("offres qui ne sont pas des entreprises, écartées :", ecartees, flush=True); return S


def agrements(P):
    S = []
    for cn, act in (("Banks", "Bank"), ("Insurers", "Insurance"), ("MoneyChanging", "Money-changing and remittance"), ("TrusteeCompanies", "Trustee company")):
        c, e, b = P.lire("https://www.fsc.gov.ck/public/content.aspx?cn=" + cn); t = net(re.sub(r"(?is)<(script|style).*?</\1>", " ", re.sub(r"(?i)<br\s*/?>|</(p|div|li)>", " ¶ ", b.decode("utf8", "replace")))); t = re.split(r"Supervision of ", t)[0]
        L = [re.sub(r"\s*\(trading as.*", "", x).strip() for x in re.findall(r"\*\s*([^*¶]+)", t)]; L = [x for x in L if SOC.search(x) and len(x) < 90 and not re.search(r"New Zealand|\bNZ\b", x)]; print(cn, c, len(L), flush=True); S += [(x, act) for x in L]
    return S


def table(R, P):
    import hashlib, time
    T, F = tourisme(P), agrements(P); pd = R.pd; cle = lambda v: re.sub(r"\W", "", v.upper()); L = []
    for k, (nom, ile, act) in T.items():
        L.append({"numero": "T-" + k, "nom": nom, "ville": ile or None, "activite_brute": " ; ".join(sorted(act)), "statut": "autre", "individuelle": False if SOC.search(nom) else None, "source": "Cook Islands Tourism Corporation, annuaire des prestataires"})
    G = {}
    for nom, act in F:
        G.setdefault(cle(nom), [nom, set()])[1].add(act)
    for k, (nom, act) in G.items():
        L.append({"numero": "F-" + hashlib.sha1(k.encode()).hexdigest()[:12], "nom": nom, "ville": None, "activite_brute": " ; ".join(sorted(act)), "statut": "actif", "individuelle": False, "source": "Cook Islands Financial Supervisory Commission, établissements agréés"})
    d = pd.DataFrame(L); d["id"] = "ck:" + d["numero"]; d["pays"] = "ck"; d["licence"] = "licence non précisée (site public officiel)"
    print("total", len(d), "; sources", d["source"].value_counts().to_dict(), "; îles", d["ville"].value_counts().to_dict(), "; noms vides", int(d["nom"].eq("").sum()), "; doubles de nom", int(d["nom"].map(cle).duplicated().sum()), flush=True)
    return d, time.strftime("%Y-%m-%d")


def sonde(R):
    P = R.Poli(); d, lu = table(R, P); print(d[["numero", "nom", "ville", "activite_brute"]].iloc[::18].to_string()); t = P.lire("https://cookislands.travel/")[2].decode("utf8", "replace"); i = t.find("<footer"); print(net(t[i:])[:1500], re.findall(r'href="([^"]+)"', t[i:])[:40])


def recolte(R):
    P = R.Poli(); d, lu = table(R, P)
    if len(d) < 250:
        raise RuntimeError("liste incomplète")
    R.ecrire("ck", R.avec_ancienne("ck", d), {"source": "Cook Islands Tourism Corporation ; Financial Supervisory Commission", "licence": "licence non précisée (sites publics officiels)", "lu_le": lu, "registre": False, "partiel": True, "note": "prestataires touristiques et établissements financiers agréés seulement ; le registre des sociétés a un captcha"})
