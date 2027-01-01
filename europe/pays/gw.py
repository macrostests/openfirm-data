"""Guinée-Bissau : établissements agréés par la Commission bancaire de l'UMOA (liste BCEAO au 29 juin 2026). Liste PARTIELLE : banques, succursales, paiement, monnaie électronique.
Aucun registre du commerce en ligne trouvé. Clé : numéro d'inscription de l'établissement."""
import io, re, subprocess, sys

U = "https://www.bceao.int/sites/default/files/inline-files/4%20-%20Liste%20Guin%C3%A9e-Bissau_2026.pdf"
S = "BCEAO, Commission bancaire de l'UMOA, établissements agréés en Guinée-Bissau"


def reunir(R, cc, d):
    """Réunit avec la base d'avant : aucune ligne connue ne disparaît, et une société déjà connue sous le même nom garde son identifiant (LEI, statut, source) en recevant les détails nouveaux."""
    pd = R.pd; R.r2().download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/anc.parquet"); a = pd.read_parquet("/tmp/anc.parquet")
    k = lambda s: s.fillna("").str.upper().str.replace(r"[^\w]", "", regex=True); d = d.copy(); v = a[~a["id"].isin(set(d["id"]))].assign(k=lambda t: k(t["nom"])); v = v[v["k"].ne("") & v["source"].ne(S)].drop_duplicates("k").set_index("k"); n = 0
    for c in a.columns:
        if c not in d.columns:
            d[c] = None
    for i, q in k(d["nom"]).items():
        if q in v.index:
            n += 1
            for c in a.columns:
                if c == "statut" and v.at[q, c] == "autre" or pd.isna(v.at[q, c]):
                    continue
                d.at[i, c] = v.at[q, c]
    r = a[~a["id"].isin(set(d["id"]))]; o = pd.concat([d, r], ignore_index=True); manque = len(set(a["id"]) - set(o["id"])); forme = o["id"].duplicated().sum()
    print(f"[{cc}] base d'avant {len(a)}, dont {n} retrouvées par le nom, {len(r)} autres gardées, {manque} perdues ; total {len(o)}, numéros en double {int(forme)}, noms vides {int(o['nom'].isna().sum())} ; statuts {o['statut'].value_counts().to_dict()} ; LEI {int(o['lei'].notna().sum())}", flush=True)
    if manque or forme:
        raise RuntimeError(f"{cc} : réunion incohérente, rien n'est écrit")
    return o


def assembler(R):
    c, e, b = R.Poli().lire(U, timeout=120)
    if c != 200 or b[:4] != b"%PDF":
        raise RuntimeError(f"gw : fichier inattendu, HTTP {c}, {len(b)} octets")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=True, stdout=subprocess.DEVNULL); import pdfplumber
    with pdfplumber.open(io.BytesIO(b)) as d:
        l = "\n".join(p.extract_text() or "" for p in d.pages).split("\n")
    o = []; t = None; annonce = 0
    for x in l:
        m = re.match(r"(BANQUES|ETABLISSEMENTS .+?)\s*\((\d+)\)\s*$", x)
        if m:
            t = m.group(1).capitalize(); annonce += int(m.group(2)); continue
        m = re.match(r"\d+\s+(.+?)\s+(S \d{4} [A-Z]|(?:EP|EME)\.GB\.\d+/\d{4})$", x)
        if m:
            n = re.sub(r"\)[a-z]$", ")", m.group(1)).strip(); q = m.group(2); o.append([("BCEAO-" + re.sub(r"[^A-Z0-9]", "", q)), q, n, "Succursale" if "SUCCURSALE" in n else "(entreprise, forme non précisée)", t])
    print(f"[gw] {len(o)} établissements lus, {annonce} annoncés", flush=True)
    if not o or len(o) != annonce:
        raise RuntimeError("gw : lecture incomplète")
    d = R.pd.DataFrame(o, columns=["numero", "numero_registre", "nom", "forme_brute", "activite_brute"]); d["id"] = "gw:" + d["numero"]; d["pays"] = "gw"; d["statut"] = "actif"; d["individuelle"] = False
    d["source"] = S; d["licence"] = "publication officielle, licence non précisée"; d["x_situation"] = "agréé"
    return reunir(R, "gw", d)


def sonde(R):
    assembler(R)


def recolte(R):
    R.ecrire("gw", assembler(R), {"partiel": True, "source": S + " ; Banque mondiale ; GLEIF", "licence": "publication officielle, licence non précisée", "lu_le": "2027-01-01",
                                  "note": "établissements financiers agréés et titulaires de contrats seulement ; aucun registre en ligne trouvé"})
