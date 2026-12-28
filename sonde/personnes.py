"""Numéros personnels possibles dans les bases (nom ou numéro d'une entreprise individuelle) : parts et totaux, aucun nom ni numéro affiché."""
import os, re, sys, duckdb
sys.path.insert(0, "europe")
from comptes import r2, SEAU, RACINE


def cpf(s):
    n = [int(x) for x in s]
    if len(set(n)) == 1: return False
    for k in (9, 10):
        if (sum(n[i] * (k + 1 - i) for i in range(k)) * 10 % 11) % 10 != n[k]: return False
    return True


def cedula_ec(s):
    n = [int(x) for x in s[:10]]
    return sum((x * 2 - 9 if x * 2 > 9 else x * 2) if i % 2 == 0 else x for i, x in enumerate(n)) % 10 == 0


s3 = r2(); c = duckdb.connect()
for cc, champ in (("br", "nom"), ("pe", "numero"), ("ec", "numero"), ("se", "numero"), ("co", "numero"), ("py", "numero")):
    s3.download_file(SEAU, f"{RACINE}{cc}/entreprises.parquet", "/tmp/b.parquet")
    L = [x[0] for x in c.execute(f"SELECT {champ} FROM '/tmp/b.parquet' WHERE individuelle AND {champ} IS NOT NULL USING SAMPLE 20000 ROWS").fetchall()]
    f = [re.sub(r"\d", "9", str(x)) if champ == "numero" else "" for x in L]
    print("##", cc, len(L), "lignes ; formes :", sorted({k: f.count(k) for k in set(f)}.items(), key=lambda t: -t[1])[:4], flush=True)
    ch = [re.sub(r"\D", "", str(x)) for x in L]
    if cc == "br":
        m = [re.findall(r"(?<!\d)\d{11}(?!\d)", str(x)) for x in L]; m = [x[0] for x in m if x]
        print("  avec 11 chiffres :", len(m), "; clé CPF juste :", sum(map(cpf, m)))
    if cc == "pe": print("  RUC en 10 :", sum(x.startswith("10") for x in ch))
    if cc == "ec": print("  clé de cédula juste :", sum(len(x) >= 10 and cedula_ec(x) for x in ch))
    if cc == "se": print("  mois et jour possibles :", sum(len(x) in (10, 12) and 1 <= int(x[-8:-6]) <= 12 and 1 <= int(x[-6:-4]) <= 31 for x in ch))
