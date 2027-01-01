"""Mozambique : UFSA (ministère des Finances) : Cadastro Único des fournisseurs de l'État et marchés de gré à gré. Listes PARTIELLES :
le registre des entités légales n'a pas de recherche ouverte, et le Boletim da República (série III) n'est plus en ligne sur un site lisible.
Clé : NUIT (numéro fiscal). Les particuliers sont écartés."""
import re, os, urllib.parse

B = "https://www.ufsa.gov.mz/query/"
S1 = "Mozambique, UFSA, Cadastro Único dos fornecedores do Estado"
S2 = "Mozambique, UFSA, ajustes directos (marchés de gré à gré de l'État)"


def lire(R, P):
    """Rend (inscrits, marchés) : deux tableaux."""
    c, e, b = P.lire(B + "Busca_inscritoscef.php?" + urllib.parse.urlencode({"provincia": "", "dado": ""}), timeout=300)
    d = [l[:5] for l in R._lignes_html(b.decode("latin-1")) if len(l) >= 5 and re.fullmatch(r"20\d\d[A-Z]\d+", l[0])]; print(f"[mz] liste nationale : HTTP {c}, {len(b)} octets, {len(d)} inscriptions", flush=True)
    for p in ("CABO DELGADO", "CIDADE DE MAPUTO", "GAZA", "INHAMBANE", "MANICA", "MAPUTO", "NAMPULA", "NIASSA", "SOFALA", "TETE"):   # recoupement par province
        c, e, b = P.lire(B + "Busca_inscritoscef.php?" + urllib.parse.urlencode({"provincia": p, "dado": ""}), timeout=300)
        d += [l[:5] for l in R._lignes_html(b.decode("latin-1")) if len(l) >= 5 and re.fullmatch(r"20\d\d[A-Z]\d+", l[0])]
    d = R.pd.DataFrame(d, columns=["cert", "nom", "numero", "prov", "date"]).drop_duplicates("cert"); print(f"[mz] {len(d)} inscriptions en tout", flush=True)
    c, e, b = P.lire(B + "Busca_ajustes_directos.php?dado=", timeout=300); m = []
    for l in R._lignes_html(b.decode("utf-8", "replace")):
        x = re.match(r"(\d{9})\s+(\S.*)$", l[3]) if len(l) == 6 else None
        if x and re.fullmatch(r"\d{4}-\d\d-\d\d", l[5]):
            m.append((x.group(1), x.group(2), l[5]))
    m = R.pd.DataFrame(m, columns=["numero", "nom", "date"]); print(f"[mz] marchés : HTTP {c}, {len(m)} lignes, {m['numero'].nunique()} NUIT", flush=True)
    return d, m


def assembler(R):
    pd = R.pd; d, m = lire(R, R.Poli())
    if len(d) < 20000 or len(m) < 2000:
        raise RuntimeError("mz : lecture incomplète")
    d["j"] = pd.to_datetime(d["date"], format="%d/%m/%Y", errors="coerce"); d = d[d["numero"].str.fullmatch(r"\d{9}")].sort_values("j", kind="stable").drop_duplicates("numero", keep="last")
    d["ville"] = d["prov"].map({"CIDADE DE MAPUTO": "Maputo"}); d["x_region"] = d["prov"].str.strip().str.title().replace({"Cidade De Maputo": "Maputo (cidade)", "": None}); d["x_inscription_fournisseur"] = d["j"].dt.strftime("%Y-%m-%d"); d["source"] = S1
    g = m.groupby("numero")["date"].agg(["size", "max"]); n = m.sort_values("date").drop_duplicates("numero", keep="last"); n = n[~n["numero"].isin(set(d["numero"]))].assign(source=S2)
    o = pd.concat([d, n[["numero", "nom", "source"]]], ignore_index=True); o["x_marches_directs"] = o["numero"].map(g["size"]).astype("Int64").astype("string"); o["x_dernier_marche"] = o["numero"].map(g["max"])
    soc = o["nom"].map(lambda x: bool(R.SOCIETE.search(x))) | o["numero"].str.startswith("4"); print(f"[mz] {int(soc.sum())} entreprises, {int((~soc).sum())} particuliers écartés ; par source {o.loc[soc, 'source'].value_counts().to_dict()}", flush=True)
    o = o[soc & o["nom"].str.len().gt(1)].reset_index(drop=True); f = o["nom"] = o["nom"].str.replace(r"\s+", " ", regex=True).str.strip()
    o["forme_brute"] = "(entreprise, forme non précisée)"; o.loc[f.str.contains(r"(?i)\b(?:lda|limitada)\b"), "forme_brute"] = "Sociedade por quotas (Lda)"; o.loc[f.str.contains(r"(?i)unipessoal|\bS\.? ?U\b"), "forme_brute"] = "Sociedade unipessoal"; o.loc[f.str.contains(r"(?i)\bs\.? ?a\.?\W*$"), "forme_brute"] = "Sociedade anónima (SA)"
    o["id"] = "mz:" + o["numero"]; o["pays"] = "mz"; o["numero_registre"] = "NUIT " + o["numero"]; o["statut"] = "autre"; o["individuelle"] = [None if n[0] in "123" and y.startswith("(") else False for n, y in zip(o["numero"], o["forme_brute"])]; o["licence"] = "publication officielle, licence non précisée"
    o = R.avec_gleif("mz", o[[c for c in o.columns if c in R.COLS or c.startswith("x_")]])
    R.r2().download_file("openfirm-site", "_state/europe/mz/entreprises.parquet", "/tmp/anc.parquet"); a = pd.read_parquet("/tmp/anc.parquet"); r = a[~a["id"].isin(set(o["id"]))]   # aucune société connue ne disparaît
    print(f"[mz] base d'avant {len(a)}, dont {len(r)} absentes de la lecture, gardées ; {len(set(o['id']) - set(a['id']))} nouvelles ; numéros en double {int(o['id'].duplicated().sum())}", flush=True)
    o = pd.concat([o, r[[c for c in r.columns if c in R.COLS]]], ignore_index=True).drop_duplicates("id")
    print(f"[mz] total {len(o)} ; noms vides {int(o['nom'].isna().sum())} ; caractères perdus {int(o['nom'].str.contains(chr(0xFFFD)).sum())} ; formes {o['forme_brute'].value_counts().head(6).to_dict()} ; remplissage " + ", ".join(f"{c} {100 * o[c].notna().mean():.0f} %" for c in o.columns), flush=True)
    return o


def sonde(R):
    o = assembler(R); print(o.sample(6, random_state=1)[["nom", "forme_brute", "ville", "x_region", "x_dernier_marche"]].to_string())


def recolte(R):
    R.ecrire("mz", assembler(R), {"partiel": True, "source": S1 + " ; ajustes directos", "licence": "publication officielle, licence non précisée", "lu_le": "2027-01-01",
                                  "note": "fournisseurs de l'État seulement ; situation au registre non connue"})
