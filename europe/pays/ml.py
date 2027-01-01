import re, html, json, subprocess, urllib.parse
from collections import Counter

DGI = "https://www.dgi.gouv.ml/"
FORME = [(r"\bSARL\s?U\b|\bSARLU\b|\bSURL\b|\bSARL UNIP", "SARL unipersonnelle"), (r"\bSARL\b", "SARL"), (r"\bSASU?\b", "SAS"), (r"\bSA\b", "SA"), (r"\bGIE\b|INTERET ECONOMIQUE", "GIE"), (r"\bSCI\b", "SCI"), (r"\bSNC\b", "SNC"), (r"\bCOOPERATIVE|\bCOOP\b|\bSCOOPS?\b", "Coopérative"), (r"\bASSOCIATION\b|\bASSO\b|\bONG\b", "Association")]
MOT = r"\b(?:SOCIETE|STE|COMPAGNIE|COMPANY|BANQUE|GROUPE?|AGENCE|OFFICE|CENTRE|CLINIQUE|HOTEL|CABINET|BUREAU|PROJET|MINISTERE|INSTITUT|ECOLE|LTD|LIMITED|INTERNATIONAL|CORPORATION|HOLDING|INDUSTRIES?|MINING|TRADING|SERVICES)\b"


def net(n):
    n = re.sub(r"\s+", " ", html.unescape(str(n or ""))).strip(' "\'«»<>*;:.,_')
    n = re.sub(r'(?<=\w)\s*"\s*(?=-?\s*S\.?A)', " ", n) if n.count('"') % 2 else n
    return n if len(re.findall(r"[^\W\d_]", n)) >= 2 and not re.fullmatch(r"\d{6,}[A-Z]?", n) else None


def forme(n):
    f = re.sub(r"\.", "", n.upper())
    return next((v for r, v in FORME if re.search(r, f)), None)


def sure(n):   # le nom dit lui-même qu'il s'agit d'une société ou d'un organisme
    return bool(forme(n) or re.search(MOT, n.upper().replace(".", "")))


class Tri:   # un contribuable inscrit « NOM, PRENOM » est un particulier ; les mots de ces noms servent à écarter les particuliers inscrits sans virgule
    def __init__(self, noms):
        self.T = Counter(w for n in noms if "," in n for w in set(re.findall(r"[^\W\d_]{2,}", n.upper())))

    def societe(self, n):
        if not isinstance(n, str) or not n:
            return False
        if forme(n) or (re.search(MOT, n.upper().replace(".", "")) and "," not in n):
            return True
        w = re.findall(r"[^\W\d_]{2,}", n.upper())
        return "," not in n and bool(w) and not all(self.T[a] >= 3 for a in w) and not re.match(r"(?i)(?:mr|mme|mlle|monsieur|madame|el ?hadji?)\b", n)


def dgi(P, R):
    D = []; total = {}
    for p in ("reel", "synth_1", "synt_2", "synth_3", "s2", "s2_2", "synthe2"):
        x = P.lire(DGI + p + "/", timeout=300)[2].decode("utf-8", "replace")
        L = [l for l in R._lignes_html(x) if len(l) >= 6 and re.fullmatch(r"\d{9}[A-Z]", l[0])]; total[p] = len(L)
        D += [(p, l[0], l[1], l[5]) for l in L]
    d = R.pd.DataFrame(D, columns=["page", "numero", "nom", "centre"]).drop_duplicates("numero"); print("[ml] lignes par page", total, "; numéros", len(d), flush=True)
    if total["reel"] < 35000:
        raise RuntimeError("ml : liste du régime réel incomplète")
    T = Tri(d["nom"].tolist()); d["nom"] = d["nom"].map(net); ok = d["nom"].map(lambda n: T.societe(n)); print("[ml] retenus par page", d[ok].groupby("page").size().to_dict(), "; particuliers ou sans nom, écartés", int((~ok).sum()), flush=True)
    d = d[ok].copy(); r = d["page"] == "reel"
    d["source"] = r.map({True: "Mali, Direction Générale des Impôts, contribuables au régime réel (page du 2023-03-08)", False: "Mali, Direction Générale des Impôts, contribuables à l'impôt synthétique (pages du 2023-03-08)"})
    d["x_regime"] = r.map({True: "réel (TVA)", False: "impôt synthétique"}); d["x_centre_impots"] = d["centre"]
    return d.drop(columns=["page", "centre"]), T


def cime(P, R, T):   # contribuables des deux centres des moyennes entreprises de Bamako (janvier 2021), avec adresse
    o = []
    for f in ("RIVE-DROITE-", "RIVE-GAUCHE"):
        t = R._pdf_texte(P.lire(f"{DGI}wp-content/uploads/2021/01/CONTRIBUABLES-{f}.pdf", timeout=180)[2])
        for l in t.split("\n"):
            m = re.match(r"\s*\d+\s+(\d{9}[A-Z])\s+(\S.*)", l)
            if m:
                c = re.split(r"\s{2,}", m.group(2).strip()); n = net(c[0])
                if n and T.societe(n):
                    a = ", ".join(c[1:]); o.append({"numero": m.group(1), "nom": n, "x_adresse": a or None, "ville": "Bamako" if re.match(r"COMMUNE [IV]+\b", a) else None, "x_centre_impots": "Centre des moyennes entreprises"})
    d = R.pd.DataFrame(o).drop_duplicates("numero"); d["source"] = "Mali, Direction Générale des Impôts, contribuables des moyennes entreprises (janvier 2021)"; print("[ml] moyennes entreprises", len(d), "avec adresse", int(d["x_adresse"].notna().sum()), flush=True)
    return d


def itie(P, R, T):   # annexes des rapports : sociétés minières, fournisseurs et sous-traitants, avec leur NIF
    o = []
    for an, u in ((2025, "2026/12/Annexes-ITIE-2025.xlsx"), (2024, "2026/04/Annexes-ITIE-2024_Version-Definitive.xlsx"), (2023, "2024/06/Annexes-ITIE-2023-_-Version-Definitive.xlsx"), (2022, "2024/06/Annexes-ITIE-2022-_-Version-Definitive.xlsx")):
        try:
            b = P.lire("https://itie.ml/wp-content/uploads/" + u, timeout=180)[2]; open("/tmp/itie.xlsx", "wb").write(b); n0 = len(o)
            for v in R.pd.read_excel("/tmp/itie.xlsx", sheet_name=None, header=None, dtype=str).values():
                for l in v.values.tolist():
                    c = [str(q).strip() if isinstance(q, str) else "" for q in l]
                    for k, q in enumerate(c):
                        if re.fullmatch(r"\d{9}[A-Z]", q.upper().replace(" ", "")):
                            g = c[k - 1] if k and len(re.findall(r"[^\W\d_]", c[k - 1])) >= 2 else (c[k + 1] if k + 1 < len(c) else ""); n = net(g)
                            if n and T.societe(n) and not re.match(r"(?i)(?:soci[eé]t[eé]s? mini|sous-trait|fournisseur|comptoir|total)", n):
                                o.append({"numero": q.upper().replace(" ", ""), "nom": n, "source": f"ITIE Mali, annexes du rapport {an}"})
                            break
            print("[ml] ITIE", an, len(o) - n0, "mentions", flush=True)
        except R.Refus:
            raise
        except Exception as e:
            print("[ml] ITIE", an, type(e).__name__, flush=True)
    d = R.pd.DataFrame(o, columns=["numero", "nom", "source"]).drop_duplicates("numero"); print("[ml] ITIE, numéros", len(d), flush=True)
    return d


def bulletins(P):   # bulletins officiels des noms commerciaux de l'OAPI
    V = []
    for p in range(1, 9):
        b = P.lire(f"https://oapi.int/wp-json/wp/v2/media?per_page=100&page={p}&search=NC&mime_type=application/pdf&_fields=source_url")[2]
        j = json.loads(b)
        if not isinstance(j, list) or not j:
            break
        V += [z["source_url"] for z in j if re.search(r"(?i)(?:BOPI[_-]?\d\d_?NC|NC_?\d{2}_?)\d*_?20\d\d", z["source_url"])]
        if len(j) < 100:
            break
    return list(dict.fromkeys(V))


def noms_commerciaux(P, R, cc, T, muet=True):
    """OAPI, noms commerciaux déposés : la société déposante si elle est une société, sinon l'enseigne (commerçant) ; jamais le nom du commerçant."""
    o = []; B = bulletins(P); print(f"[{cc}] bulletins OAPI", len(B), flush=True); tot = 0
    for u in B:
        try:
            b = P.lire(u, timeout=180)[2]
        except R.Refus:
            raise
        except Exception as e:
            print(f"[{cc}] bulletin {type(e).__name__}", flush=True); continue
        open("/tmp/nc.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "/tmp/nc.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")
        t = re.sub(r"(?:\d+\s+)?BOPI\s*0?\s*\d+\s*N\s*C\s*/\s*2\s*\d\s*\d\s*\d|NOMS COMMERCIAUX", " ", t.replace("\f", "\n")); M = list(re.finditer(r"D[ée]p\.?\s+le\s+(\d\d)/(\d\d)/(\d{4})\s+sous\s+le\s+n\s*°\s*(\d[\d ]{6,12})\s+par\s+", t)); tot += len(M)
        for k, m in enumerate(M):
            s = t[m.end():M[k + 1].start() if k + 1 < len(M) else m.end() + 1500]; z = re.search(r"\(\s*([A-Z]{2})\s*\)", s[:600])
            if not z or z.group(1) != cc.upper():
                continue
            av = [q.strip() for q in t[max(0, m.start() - 400):m.start()].split("\n")]; e = []
            for q in reversed(av):
                if not q and not e:
                    continue
                if not q or re.match(r"(?i)\(?\d{3}\)?$|genre|lieu|BOPI|OAPI", q):
                    break
                e.insert(0, q)
            w = re.sub(r"\s+", " ", s[:z.start()]).strip(" ,"); g = re.split(r",\s*", w); n = net(g[0]); ens = net(re.sub(r"(?i)^.*n\s*°\s*d.enregistrement\s*:?\s*\d*", "", " ".join(e[-3:])))
            if len(g) > 1 and re.fullmatch(r"(?i)s\.?a\.?(?:r\.?l\.?|s\.?)?u?\.?", g[1].strip()):
                n = net(g[0] + " " + g[1]); g.pop(1)
            a = re.search(r"(?is)genre\s+d.activit[ée]s\s*:?\s*(.+?)(?:\n\s*\n|$)", s); ville = g[-1].strip().title() if len(g) > 1 and re.fullmatch(r"[^\W\d_]+(?:[ '-][^\W\d_]+){0,2}", g[-1].strip()) and not re.match(r"(?i)rue|imm|bp|quartier|av|lot|face", g[-1].strip()) else None
            soc = T(n) and sure(n); nom = n if soc else ens if T(ens) else None
            if nom:
                o.append({"numero": "NC" + re.sub(r"\D", "", m.group(4)), "nom": nom, "ville": ville, "individuelle": False if sure(nom) else None, "activite_brute": re.split(r"(?i)\s*n\s*°\s*d.enreg", re.sub(r"\s+", " ", a.group(1)))[0].strip()[:300] if a else None, "x_adresse": ", ".join(g[1:]) or None, "x_enseigne": ens if soc and ens and ens.upper() != nom.upper() else None,
                          "x_depot_nom": f"{m.group(3)}-{m.group(2)}-{m.group(1)}", "source": "OAPI, bulletins officiels des noms commerciaux"})
    d = R.pd.DataFrame(o, columns=["numero", "nom", "ville", "individuelle", "activite_brute", "x_adresse", "x_enseigne", "x_depot_nom", "source"]).sort_values("numero")
    print(f"[{cc}] OAPI : {tot} dépôts tous pays, {len(d)} pour le pays, {d['numero'].nunique()} numéros, sociétés {int((d['individuelle'] == False).sum())}", flush=True)
    return d.drop_duplicates("numero")


def cle(s):
    return s.fillna("").str.upper().str.replace(r"[^\w]|_", "", regex=True)


def reunir(R, P):
    pd = R.pd; d, T = dgi(P, R); m = cime(P, R, T)
    a = m.drop_duplicates("numero").set_index("numero"); d["x_adresse"] = d["numero"].map(a["x_adresse"]); d["ville"] = d["numero"].map(a["ville"])
    parts = [d, m]
    for f in (lambda: itie(P, R, T), lambda: noms_commerciaux(P, R, "ml", T.societe)):
        try:
            parts.append(f())
        except R.Refus as e:
            print("[ml]", e, flush=True)
    o = d
    for p in parts[1:]:
        q = p[~p["numero"].isin(set(o["numero"]))]
        if len(q) and q["numero"].str.startswith("NC").any():
            q = q[~cle(q["nom"]).isin(set(cle(o["nom"])))]; q = q[~cle(q["nom"]).duplicated()]
        print("[ml]", str(p["source"].iloc[0])[:60] if len(p) else "", ": lus", len(p), "nouveaux", len(q), flush=True); o = pd.concat([o, q], ignore_index=True)
    o["forme_brute"] = o["nom"].map(forme).fillna("(société, forme non précisée)"); o["pays"] = "ml"; o["id"] = "ml:" + o["numero"]; o["statut"] = "autre"
    o["individuelle"] = o["nom"].map(lambda n: False if sure(n) else None)
    o["numero_registre"] = [("NIF " + n) if not n.startswith("NC") else None for n in o["numero"]]; o["licence"] = "publication officielle, licence non précisée"
    return o


def recolte(R):
    o = reunir(R, R.Poli()); o = R.avec_ancienne("ml", R.avec_gleif("ml", o.reset_index(drop=True))); o = o.drop_duplicates("id").reset_index(drop=True)
    print("[ml] total", len(o), "; sources", o["source"].value_counts().to_dict(), "; vides", int(o["nom"].isna().sum()), flush=True)
    R.ecrire("ml", o, {"source": "Mali, Direction Générale des Impôts (listes des contribuables), annexes ITIE Mali, noms commerciaux OAPI", "licence": "publications officielles, licence non précisée", "lu_le": "2027-01-01", "partiel": True,
                       "note": "sociétés et organismes des listes de contribuables (régime réel, impôt synthétique, moyennes entreprises), des annexes ITIE 2022 à 2025 et des bulletins OAPI ; listes fiscales de 2021 et 2023, situation actuelle non connue ; particuliers écartés"})
