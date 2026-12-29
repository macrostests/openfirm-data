"""Eurostat, statistiques structurelles des entreprises pour la Suisse (données fournies par l'OFS) :
chiffre d'affaires et personnes occupées par division et classe de taille. Aucune donnée de personne."""
import json, requests, os
S = requests.Session(); S.headers["User-Agent"] = "OpenFirm/1.0 (donnees publiques)"
B = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
os.makedirs("out", exist_ok=True)
for ds in ("sbs_sc_ovw", "sbs_sc_sca_r2", "sbs_ovw_act"):
    for geo in ("CH", "DE", "AT"):
        for y in ("2024", "2023", "2022", "2021", "2020", "2019"):
            r = S.get(B + ds, params={"format": "JSON", "lang": "EN", "geo": geo, "time": y}, timeout=120)
            n = len(r.json().get("value", {})) if r.status_code == 200 else r.text[:200]
            print(ds, geo, y, r.status_code, n, flush=True)
            if r.status_code == 200 and n:
                d = r.json(); print("   dims", {k: len(d["dimension"][k]["category"]["index"]) for k in d["id"]})
                json.dump(d, open("out/%s_%s_%s.json" % (ds, geo, y), "w"))
                break
