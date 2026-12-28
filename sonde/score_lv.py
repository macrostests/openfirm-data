"""Essai : un score calculé sur les comptes ouverts prédit-il les faillites ? Lettonie (comptes et procédures : CC0).
Apprentissage sur les exercices clos de 2013 à 2018, contrôle sur ceux de 2020 à 2023, jamais vus. Sortie : totaux seulement."""
import sys, urllib.request, duckdb, numpy as np, pandas as pd
sys.path.insert(0, "europe")
from comptes import r2, SEAU, RACINE, telecharger
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score
r2().download_file(SEAU, RACINE + "lv/comptes.parquet", "/tmp/c.parquet")
telecharger("https://data.gov.lv/dati/dataset/bb54838d-9365-4f76-8513-804f4efa8ab6/resource/8065ad80-1a4d-4afb-b1d1-d93b9a62b1cc/download/insolvency_legal_person_proceeding.csv", "/tmp/i.csv")
c = duckdb.connect()
c.execute("CREATE TABLE i AS SELECT debtor_registration_number numero, TRY_CAST(proceeding_started_on AS DATE) d, proceeding_form f, proceeding_type t FROM read_csv('/tmp/i.csv', delim=';', header=true, all_varchar=true)")
print("procédures", c.execute("SELECT f, t, count(*), min(d), max(d) FROM i GROUP BY ALL ORDER BY 3 DESC").fetchall())
dernier = c.execute("SELECT max(d) FROM i").fetchone()[0]
d = c.execute("""WITH s AS (SELECT numero, fin, year(fin) an, fin + INTERVAL 7 MONTH obs, chiffre_affaires ca, resultat_net rn, total_actif ta, capitaux_propres cp, tresorerie tr, effectif ef,
      lag(chiffre_affaires) OVER w ca0, lag(total_actif) OVER w ta0, lag(fin) OVER w f0 FROM '/tmp/c.parquet' WHERE NOT coalesce(consolide, false) WINDOW w AS (PARTITION BY numero ORDER BY fin)),
    p AS (SELECT numero, min(d) d FROM i WHERE f ILIKE '%maksātnesp%' OR t ILIKE '%maksātnesp%' OR f ILIKE '%insolv%' OR t ILIKE '%insolv%' GROUP BY 1)
  SELECT s.*, (p.d > obs AND p.d <= obs + INTERVAL 24 MONTH) y FROM s LEFT JOIN p USING (numero)
  WHERE ta > 0 AND an BETWEEN 2013 AND 2023 AND an <> 2019 AND (p.d IS NULL OR p.d > obs) AND obs + INTERVAL 24 MONTH <= ?""", [dernier]).df()
d["y"] = d["y"].fillna(False).astype(int)
z = lambda a, b: np.where((b.abs() > 0) & a.notna(), a / b.where(b != 0), np.nan)
X = pd.DataFrame({"cp_ta": z(d.cp, d.ta), "rn_ta": z(d.rn, d.ta), "ca_ta": z(d.ca, d.ta), "tr_ta": z(d.tr, d.ta), "rn_ca": z(d.rn, d.ca),
                  "log_ta": np.log10(d.ta), "log_ca": np.log10(d.ca.clip(lower=0).fillna(0) + 1), "ef": np.log1p(d.ef.clip(lower=0).fillna(0)),
                  "d_ca": z(d.ca - d.ca0, d.ca0), "d_ta": z(d.ta - d.ta0, d.ta0)}).clip(-10, 10)
tr, te = (d.an <= 2018).to_numpy(), (d.an >= 2020).to_numpy()
print("comptes", tr.sum(), "faillites", d.y[tr].sum(), "| contrôle", te.sum(), "sociétés", d.numero[te].nunique(), "faillites", d.y[te].sum(), "années", sorted(d.an[te].unique()))
g = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.06, min_samples_leaf=200, random_state=0).fit(X[tr], d.y[tr])
l = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500)).fit(X[tr].fillna(X[tr].median()), d.y[tr])
P = {"arbres": g.predict_proba(X[te])[:, 1], "logistique": l.predict_proba(X[te].fillna(X[tr].median()))[:, 1], "taille seule": X.log_ta[te].to_numpy(), "fonds propres seuls": -X.cp_ta[te].fillna(0).to_numpy()}
y = d.y[te].to_numpy()
for k, p in P.items(): print("AUC", k, round(roc_auc_score(y, p), 3))
for nom, m in (("avec chiffre d'affaires > 0", (d.ca[te] > 0).to_numpy()), ("au moins 5 employés", (d.ef[te] >= 5).to_numpy())): print("AUC arbres,", nom, round(roc_auc_score(y[m], P["arbres"][m]), 3), m.sum(), y[m].sum())
r = pd.Series(P["arbres"]).rank(method="first"); q = pd.qcut(r, 10, labels=False)
t = pd.DataFrame({"q": q, "y": y, "p": P["arbres"]}).groupby("q").agg(n=("y", "size"), faillites=("y", "sum"), reel=("y", "mean"), prevu=("p", "mean")); print(t.round(5).to_string())
