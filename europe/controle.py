"""OpenFirm Europe — contrôle des fichiers de personnes, de comptes et de compléments (30.12.2026).

Relit chaque fichier rangé dans R2 et le confronte à la base du pays telle qu'elle est aujourd'hui. N'écrit que controle.json ; le journal ne montre que des totaux.
Usage : python europe/controle.py <tranche> <tranches>
"""
import json, os, re, sys, time
import duckdb
from comptes import RACINE, SEAU, r2

TEMOINS = {"fr": "775670417", "gb": "00445790", "no": "923609016", "br": "33000167", "co": "899999068", "ee": "10421629", "lv": "40003245752", "ua": "14360570", "dk": "24256790", "fi": "0251134-9"}


def main(i, n):
    s3 = r2(); objets = {}
    for p in s3.get_paginator("list_objects_v2").paginate(Bucket=SEAU, Prefix=RACINE):
        for o in p.get("Contents", []):
            m = re.fullmatch(re.escape(RACINE) + r"([\w-]+)/((?:dirigeants(?:_a_decider)?|comptes|comptes_lei|faillites|detentions|controle|complements/[\w-]+)\.parquet)", o["Key"])
            if m and re.search(os.environ.get("JEUX") or ".", f"{m[1]}/{m[2]}"):
                objets.setdefault(m[1], []).append((m[2], o["Size"], o["LastModified"].strftime("%d.%m")))
    pays = sorted(objets)
    if i == 0:
        print("fichiers trouvés :", {k: [(a, f"{b / 1e6:.1f} Mo", d) for a, b, d in v] for k, v in objets.items()}, flush=True)
    # Les gros pays d'abord, répartis entre les tranches
    pays = sorted(pays, key=lambda k: -sum(x[1] for x in objets[k]))[i::n]
    bilan, alertes = {}, []
    for cc in pays:
        c = duckdb.connect(); c.execute("SET memory_limit='11GB'; SET temp_directory='/tmp/t'")
        un = lambda q: c.execute(q).fetchone()
        a_base = False
        if cc != "monde":
            try:
                s3.download_file(SEAU, f"{RACINE}{cc}/entreprises.parquet", "/tmp/b.parquet"); a_base = True
            except Exception:
                print(cc, "pas de base", flush=True)
        if a_base:
            k = {x[0] for x in c.execute("DESCRIBE SELECT * FROM '/tmp/b.parquet'").fetchall()}
            ind = ("coalesce(TRY_CAST(individuelle AS BOOLEAN), false)" if "individuelle" in k else "false") + (" OR coalesce(forme_brute, '') = 'ENK'" if cc == "no" else "")
            c.execute(f"CREATE TABLE b AS SELECT CAST(numero AS VARCHAR) numero, bool_or(statut = 'actif') actif, bool_or({ind}) ind, count(*) n FROM '/tmp/b.parquet' WHERE numero IS NOT NULL GROUP BY 1")
            bilan[cc] = {"base": un("SELECT count(*) FROM b")[0], "actives": un("SELECT count(*) FROM b WHERE actif AND NOT ind")[0], "numeros_en_double": un("SELECT count(*) FROM b WHERE n > 1")[0]}
        for nom, taille, le in objets[cc]:
            s3.download_file(SEAU, f"{RACINE}{cc}/{nom}", "/tmp/f.parquet")
            c.execute("CREATE OR REPLACE VIEW f AS SELECT * FROM '/tmp/f.parquet'")
            cols = c.execute("DESCRIBE f").fetchall(); noms = [x[0] for x in cols]
            r = {"lignes": un("SELECT count(*) FROM f")[0], "lu_le": le}
            if "numero" in noms:
                r["societes"] = un("SELECT count(DISTINCT numero) FROM f")[0]
                if a_base:
                    r["reliees"], r["actives"], r["individuelles"] = un("SELECT count(*), count_if(actif), count_if(ind) FROM b WHERE numero IN (SELECT CAST(numero AS VARCHAR) FROM f)")
            if not r["lignes"]:
                alertes.append(f"{cc}/{nom} : vide"); print("#", cc, nom, "VIDE", flush=True); continue
            texte = [x[0] for x in cols if x[1] == "VARCHAR" and x[0] not in ("id", "source", "licence", "site", "hjemmeside")]
            q = lambda x: '"' + x.replace('"', '""') + '"'
            if texte:
                r["courriels"] = sum(x or 0 for x in un("SELECT " + ", ".join(f"count_if(regexp_matches({q(x)}, '[^ ]@[^ ]+[.]'))" for x in texte) + " FROM f"))
            if nom.startswith("dirigeants"):
                r["personnes"], r["sans_nom"], r["chiffres"], r["noms_tres_longs"], r["dates_naissance"] = un("""SELECT count_if(type = 'personne'), count_if(coalesce(trim(nom), '') = ''),
                    count_if(type = 'personne' AND regexp_matches(nom, '[0-9]{4}')), count_if(type = 'personne' AND length(nom) > 90), count_if(type = 'personne' AND regexp_matches(nom, '[0-9]{2}[./-][0-9]{2}[./-][0-9]{2}')) FROM f""")
                r["doubles"] = r["lignes"] - un("SELECT count(*) FROM (SELECT DISTINCT numero, type, nom, role_brut, depuis FROM f)")[0]
                r["max_par_societe"] = un("SELECT max(n) FROM (SELECT count(*) n FROM f GROUP BY numero)")[0]
                r["depuis_futur"] = un("SELECT count_if(depuis > current_date) FROM f")[0]
                r["colonnes"] = noms
                for k2 in ("individuelles", "chiffres", "sans_nom", "courriels", "dates_naissance"):
                    if r.get(k2):
                        alertes.append(f"{cc}/{nom} : {k2} {r[k2]}")
            elif nom.startswith("comptes"):
                cle = "numero, fin, consolide" if "numero" in noms else "lei, fin"
                r["doubles"] = r["lignes"] - un(f"SELECT count(*) FROM (SELECT DISTINCT {cle} FROM f)")[0]
                r["ventes_negatives"], r["capitaux_plus_que_actif"], r["ventes_plus_500_milliards"], r["effectif_plus_1_million"], r["sans_montant"] = un("""SELECT count_if(chiffre_affaires < 0), count_if(capitaux_propres > total_actif * 1.01 AND total_actif > 0),
                    count_if(chiffre_affaires > 5e11), count_if(effectif > 1e6), count_if(chiffre_affaires IS NULL AND resultat_net IS NULL AND total_actif IS NULL AND capitaux_propres IS NULL AND effectif IS NULL) FROM f""")
                r["mediane_ventes"], r["max_ventes"] = un("SELECT median(chiffre_affaires), max(chiffre_affaires) FROM f")
                r["annees"] = dict(c.execute("SELECT year(fin)::VARCHAR, count(*) FROM f GROUP BY 1 ORDER BY 1 DESC LIMIT 6").fetchall())
                if "devise" in noms and cc == "monde":
                    r["devises"] = c.execute("SELECT devise, count(*), median(total_actif), max(total_actif), max(chiffre_affaires) FROM f GROUP BY 1 ORDER BY 5 DESC NULLS LAST LIMIT 12").fetchall()
                    r["sauts"] = c.execute('''WITH m AS (SELECT lei, median(total_actif) m, median(chiffre_affaires) v, count(*) n FROM f GROUP BY 1) SELECT f.devise, count(*), count(DISTINCT lei),
                        count_if(total_actif > 100 * m), count_if(total_actif < m / 100 AND total_actif > 0), count_if(chiffre_affaires > 200 * total_actif) FROM f JOIN m USING (lei)
                        WHERE (n >= 3 AND (total_actif > 100 * m OR (total_actif < m / 100 AND total_actif > 0))) OR chiffre_affaires > 200 * total_actif GROUP BY 1 ORDER BY 2 DESC LIMIT 12''').fetchall()
                    r["plus_grands"] = c.execute("SELECT lei, devise, fin::VARCHAR, chiffre_affaires, total_actif FROM f WHERE chiffre_affaires > 5e11 OR (devise = 'EUR' AND total_actif > 3e12) ORDER BY (devise = 'EUR') DESC, 4 DESC LIMIT 45").fetchall()
                if cc in TEMOINS and "numero" in noms:
                    r["temoin"] = [(str(a), b, x, d, e) for a, b, x, d, e in c.execute(f"SELECT fin, consolide, chiffre_affaires, resultat_net, total_actif FROM f WHERE numero = '{TEMOINS[cc]}' ORDER BY fin DESC LIMIT 4").fetchall()]
                if r.get("individuelles"):
                    alertes.append(f"{cc}/{nom} : individuelles {r['individuelles']}")
            else:
                r["colonnes"] = noms
                num = [x[0] for x in cols if x[1] in ("DOUBLE", "BIGINT", "HUGEINT")]
                r["montants"] = {x: un(f"SELECT min({q(x)}), median({q(x)}), max({q(x)}) FROM f") for x in num}
                for k2 in ("individuelles", "courriels"):
                    if r.get(k2):
                        alertes.append(f"{cc}/{nom} : {k2} {r[k2]}")
            bilan.setdefault(cc, {})[nom] = r
            print("#", cc, nom, json.dumps(r, ensure_ascii=False, default=str), flush=True)
        c.close()
    print("ALERTES :", alertes, flush=True)
    s3.put_object(Bucket=SEAU, Key=f"{RACINE}_controle/{time.strftime('%Y%m%d')}-{i}.json", Body=json.dumps(bilan, ensure_ascii=False, default=str).encode())


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]))
