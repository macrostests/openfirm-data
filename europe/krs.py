"""OpenFirm Monde — Pologne, registre KRS via l'API ouverte du ministère de la Justice (api-krs.ms.gov.pl), 20.12.2026.

Pas de fichier complet : on interroge chaque numéro KRS (extrait actuel, sans clé), à un rythme modéré (3 requêtes/s par tâche).
  python europe/krs.py 1 150000   -> sortie/pl-krs/0000001-0150000.parquet
Registres : P (entreprises) puis S (associations) pour chaque numéro. Journal : comptes seulement.
"""
import json, os, re, sys, time, urllib.request, urllib.error
import pandas as pd
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "OpenFirm/1.0 (+https://openfirm.ch; contact@openfirm.ch)", "Accept": "application/json"}


def details(o):
    """30.12 : champs en plus de l'extrait, société seulement : jamais une personne, ni téléphone, ni adresse électronique."""
    D = o.get("dane", {}); d1 = D.get("dzial1", {}) or {}; d3 = (D.get("dzial3", {}) or {}).get("przedmiotDzialalnosci") or {}; sid = d1.get("siedzibaIAdres", {}) or {}; a = sid.get("adres") or {}; s = sid.get("siedziba") or {}
    t = lambda x: re.sub(r"\s+", " ", str(x)).strip() if isinstance(x, (str, int, float)) and str(x).strip() else None
    pkd = lambda l: [(".".join(t(x.get(k)) for k in ("kodDzial", "kodKlasa", "kodPodklasa") if t(x.get(k))), t(x.get("opis")) or "") for x in l or [] if isinstance(x, dict)]
    p, r = pkd(d3.get("przedmiotPrzewazajacejDzialalnosci")), pkd(d3.get("przedmiotPozostalejDzialalnosci")); k = (d1.get("kapital") or {}).get("wysokoscKapitaluZakladowego") or {}; ids = (d1.get("danePodmiotu") or {}).get("identyfikatory") or {}
    d6 = D.get("dzial6") or {}; f = " ".join(sorted(d6)).lower(); num = " ".join(x for x in (t(a.get("nrDomu")), t(a.get("nrLokalu")) and "lok. " + t(a.get("nrLokalu"))) if x)
    return {"adresse": " ".join(x for x in (t(a.get("ulica")), num) if x) or None, "poste": t(a.get("poczta")), "region": t(s.get("wojewodztwo")), "powiat": t(s.get("powiat")), "gmina": t(s.get("gmina")), "site": t(sid.get("adresStronyInternetowej")),
            "capital": t(k.get("wartosc")), "monnaie": t(k.get("waluta")), "activite": p[0][0] or None if p else None, "activite_libelle": p[0][1][:200] or None if p else None, "activites": " ; ".join(x[0] for x in r if x[0]) or None,
            "regon": t(ids.get("regon")), "nip": t(ids.get("nip")), "etat_du": t((o.get("naglowekA") or {}).get("stanZDnia")), "situation": "faillite" if "upadlos" in f else ("liquidation" if "likwid" in f or "rozwiazanie" in f else None)}


def lire(krs, pause=0.0, detail=None, registres=("P", "S")):
    """Extrait actuel d'un numéro. detail (22.12) : reçoit le code de réponse de chaque registre, pour reconnaître une radiation (204)."""
    for rej in registres:
        u = f"https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/{krs:010d}?rejestr={rej}&format=json"
        j, code = None, "panne"
        for essai in range(4):
            time.sleep(pause)
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25) as r:
                    corps = r.read()
                # 20.12 : 204 (réponse vide) = numéro sans extrait dans ce registre. Avant, le JSON vide levait
                # une erreur et chaque numéro attendait 20 s de nouvelles tentatives : 3 000 numéros en plus de 4 h.
                j = json.loads(corps) if r.status == 200 and corps else None
                code = r.status
                break
            except urllib.error.HTTPError as e:
                if e.code in (404, 204, 400):
                    code = e.code
                    break
                time.sleep(3 * (essai + 1))   # 429 ou erreur du serveur : on ralentit
            except Exception:
                time.sleep(3 * (essai + 1))
        if detail is not None:
            detail[rej] = code
        if j:
            o = j.get("odpis", {}); n = o.get("naglowekA", {}); d1 = o.get("dane", {}).get("dzial1", {})
            p = d1.get("danePodmiotu", {}); sid = d1.get("siedzibaIAdres", {}); ids = p.get("identyfikatory", {})
            return {"numero": f"{krs:010d}", "registre": rej, "nom": p.get("nazwa"), "forme_brute": p.get("formaPrawna"),
                    "date_debut": n.get("dataRejestracjiWKRS"), "date_fin": n.get("dataWykreslenia") if isinstance(n.get("dataWykreslenia"), str) else None,
                    "ville": (sid.get("siedziba") or {}).get("miejscowosc"), "code_postal": (sid.get("adres") or {}).get("kodPocztowy"),
                    "regon": ids.get("regon"), "nip": ids.get("nip"), "_plus": details(o)}
    return None


def modele(d):
    return pd.DataFrame({"id": "pl:" + d["numero"], "pays": "pl", "numero": d["numero"], "nom": d["nom"], "forme_brute": d["forme_brute"],
                         "statut": d["date_fin"].fillna("").astype(str).str.strip().map(lambda x: "radie" if x else "actif"),
                         "date_debut": d["date_debut"], "date_fin": d["date_fin"], "code_postal": d["code_postal"], "ville": d["ville"],
                         "activite_brute": None, "source": "Ministerstwo Sprawiedliwości, Krajowy Rejestr Sądowy (API ouverte)",
                         "licence": "données publiques (API KRS)", "individuelle": False, "lei": None,
                         "numero_registre": d["registre"].map({"P": "rejestr przedsiębiorców", "S": "rejestr stowarzyszeń"})})


def maj(budget_s=4 * 3600):
    """22.12.2026 : bulletin quotidien du KRS (numéros modifiés), 1 requête par seconde au plus. Relit seulement ces numéros."""
    import boto3, datetime
    s3 = boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                      aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"], region_name="auto")
    s3.download_file("openfirm-site", "_state/europe/pl/entreprises.parquet", "/tmp/pl.parquet")
    base = pd.read_parquet("/tmp/pl.parquet"); avant, t0 = len(base), time.time()
    try:
        etat = json.loads(s3.get_object(Bucket="openfirm-site", Key="_state/europe/pl/bulletin.json")["Body"].read())
    except s3.exceptions.NoSuchKey:
        etat = {"dernier_jour": "2026-12-19", "a_lire": []}   # parcours complet fait du 20 au 21.12.2026
    j = datetime.date.fromisoformat(etat["dernier_jour"]) + datetime.timedelta(days=1); hier = datetime.date.today() - datetime.timedelta(days=1)
    file = list(etat.get("a_lire", []))
    while j <= hier:
        time.sleep(1)
        with urllib.request.urlopen(urllib.request.Request(f"https://api-krs.ms.gov.pl/api/Krs/Biuletyn/{j}", headers=UA), timeout=60) as r:
            b = r.read()
        nums = sorted({int(x) for x in (json.loads(b) if b else [])})
        print(f"[pl] bulletin {j} : {len(nums)} numéros", flush=True)
        file += nums; etat["dernier_jour"] = j.isoformat(); j += datetime.timedelta(days=1)
    file = list(dict.fromkeys(file)); connus = set(base["numero"]); lus, radies, reste, sans, i = [], [], [], 0, 0
    for i, k in enumerate(file):
        if time.time() - t0 > budget_s:
            reste += file[i:]; break
        det = {}; r = lire(k, pause=0.6, detail=det)   # la réponse prend elle-même environ 0,5 s
        if r:
            lus.append(r)
        elif "panne" in det.values():
            reste.append(k)
            if len(reste) > 50:   # le serveur refuse ou ne répond plus : on s'arrête, la suite au prochain passage
                reste += file[i + 1:]; print("[pl] trop de pannes : arrêt", flush=True); break
        elif 204 in det.values() and f"{k:010d}" in connus:   # plus d'extrait actuel : entité radiée
            radies.append(f"{k:010d}")
        else:
            sans += 1
        if i and i % 500 == 0:
            print(f"[pl] {i}/{len(file)} : {len(lus)} extraits, {len(radies)} radiations ({int(time.time() - t0)} s)", flush=True)
    etat["a_lire"] = reste
    if lus:
        try:   # 30.12 : les champs en plus des entités relues rejoignent ceux du parcours (complet_details)
            pd.DataFrame([{"numero": r["numero"], **r["_plus"]} for r in lus]).astype("string").to_parquet("/tmp/plus.parquet", index=False); s3.upload_file("/tmp/plus.parquet", "openfirm-site", f"_state/europe/pl-details/maj-{time.strftime('%Y%m%d%H%M')}.parquet")
        except Exception as e:
            print(f"[pl] champs en plus non gardés : {type(e).__name__}", flush=True)
    n = modele(pd.DataFrame(lus).drop_duplicates("numero")) if lus else base.iloc[0:0]
    base.loc[base["numero"].isin(radies) & base["statut"].eq("actif"), "date_fin"] = etat["dernier_jour"]
    base.loc[base["numero"].isin(radies), "statut"] = "radie"
    neuves = int((~n["numero"].isin(connus)).sum())
    out = pd.concat([base[~base["numero"].isin(set(n["numero"]))], n.reindex(columns=base.columns)], ignore_index=True)
    if len(out) < max(avant, 900000):
        raise RuntimeError(f"Pologne : {len(out)} entités contre {avant}, rien n'est écrit")
    os.makedirs("sortie/pl", exist_ok=True)
    out.to_parquet("sortie/pl/entreprises.parquet", index=False, compression="zstd")
    json.dump(etat, open("sortie/pl/bulletin.json", "w"))
    st = {"pays": "pl", "total": int(len(out)), "actives": int((out["statut"] == "actif").sum()), "radiees": int((out["statut"] == "radie").sum()),
          "relues": len(lus), "nouvelles": neuves, "radiations": len(radies), "sans_extrait": sans, "a_relire": len(reste), "bulletin": etat["dernier_jour"],
          "source": "KRS (API ouverte, bulletin quotidien)", "lu_le": time.strftime("%Y-%m-%d")}
    json.dump(st, open("sortie/pl/stats.json", "w"))
    print(f"[pl] mise à jour : {json.dumps(st, ensure_ascii=False)}", flush=True)


def complet_details(budget_s=4.3 * 3600):
    """30.12.2026 : adresse, activités et capital des entités actives : l'API ouverte est relue une fois, au plus une demande par seconde, en plusieurs passages (environ dix jours). Avancement et tranches gardés dans R2."""
    import boto3
    s3 = boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                      aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"], region_name="auto")
    P = "_state/europe/pl-details/"; t0 = time.time(); s3.download_file("openfirm-site", "_state/europe/pl/entreprises.parquet", "/tmp/pl.parquet")
    b = pd.read_parquet("/tmp/pl.parquet", columns=["id", "numero", "statut", "numero_registre"]); os.remove("/tmp/pl.parquet"); b = b[b["statut"].eq("actif")].copy()
    b["rej"] = b["numero_registre"].fillna("").str.contains("stowarzysz").map({True: "S", False: "P"}); b = b.sort_values(["rej", "numero"], ascending=[True, False])   # sociétés d'abord, les plus récentes en tête
    def tranches():
        return sorted((o for pg in s3.get_paginator("list_objects_v2").paginate(Bucket="openfirm-site", Prefix=P) for o in pg.get("Contents", []) if o["Key"].endswith(".parquet")), key=lambda o: o["LastModified"])
    def tout():
        L = []
        for o in tranches():
            s3.download_file("openfirm-site", o["Key"], "/tmp/t.parquet"); L.append(pd.read_parquet("/tmp/t.parquet"))
        return pd.concat(L, ignore_index=True).drop_duplicates("numero", keep="last") if L else pd.DataFrame({"numero": []})
    lus = set(tout()["numero"]); file = [(int(n), r) for n, r in zip(b["numero"], b["rej"]) if n not in lus]; print(f"[pl-details] {len(b)} entités actives, {len(lus)} déjà lues, {len(file)} à lire", flush=True)
    M, vides, pannes, dernier, i = [], 0, 0, 0.0, 0
    def poser():
        if M:
            pd.DataFrame(M).astype("string").to_parquet("/tmp/x.parquet", index=False); s3.upload_file("/tmp/x.parquet", "openfirm-site", f"{P}lot-{time.strftime('%Y%m%d%H%M%S')}.parquet"); M.clear()
    for i, (k, rej) in enumerate(file):
        if time.time() - t0 > budget_s:
            break
        time.sleep(max(0, 1.0 - (time.time() - dernier))); dernier = time.time(); det = {}; r = lire(k, detail=det, registres=(rej,))
        if r:
            M.append({"numero": r["numero"], **r["_plus"]}); pannes = 0
        elif "panne" in det.values():
            pannes += 1
            if pannes >= 5:
                print("[pl-details] cinq pannes de suite : arrêt, reprise au prochain passage", flush=True); break
        else:
            vides += 1; M.append({"numero": f"{k:010d}"})   # plus d'extrait actuel : le bulletin s'en charge
        if len(M) >= 4000:
            poser()
        if i and i % 2000 == 0:
            print(f"[pl-details] {i} lues dans ce passage, {vides} sans extrait ({int(time.time() - t0)} s)", flush=True)
    poser(); d = tout(); d["id"] = "pl:" + d["numero"]; X = [c for c in d.columns if c not in ("numero", "id")]; d = d[d[X].notna().any(axis=1)][["id"] + X]
    d.to_parquet("/tmp/details.parquet", index=False, compression="zstd"); s3.upload_file("/tmp/details.parquet", "openfirm-site", "_state/europe/pl/details.parquet")
    print(f"[pl-details] {len(d)} entités avec des champs en plus, {({c: f'{100 * d[c].notna().mean():.0f} %' for c in X})} ; reste {max(0, len(file) - i)}", flush=True)


def sonde():
    """20.12 : l'essai 1-3000 a duré plus de 4 h. On mesure : temps et code de réponse, numéro par numéro."""
    for krs in list(range(1, 16)) + [19193, 25237, 100000, 500000, 900000, 1100000]:
        for rej in ("P", "S"):
            u = f"https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/{krs:010d}?rejestr={rej}&format=json"
            t = time.time()
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40) as r:
                    code, n = r.status, len(r.read())
            except urllib.error.HTTPError as e:
                code, n = e.code, 0
            except Exception as e:
                code, n = type(e).__name__, 0
            print(f"[pl] {krs} {rej} : {code} {n} o en {time.time() - t:.2f} s", flush=True)
    for jour in ("2026-12-18", "2026-12-17"):   # liste des numéros modifiés un jour donné
        for u in (f"https://api-krs.ms.gov.pl/api/Krs/Biuletyn/{jour}", f"https://api-krs.ms.gov.pl/api/krs/Biuletyn/{jour}"):
            t = time.time()
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r:
                    x = r.read(); print(f"[pl] {u} : {r.status} {len(x)} o en {time.time() - t:.2f} s ; début {x[:200]!r}", flush=True)
                break
            except Exception as e:
                print(f"[pl] {u} : {type(e).__name__} {str(e)[:80]}", flush=True)


def assembler():
    """Toutes les tranches pl-krs/*.parquet de R2 -> pl/entreprises.parquet au modèle commun (comptes seulement au journal)."""
    import boto3, glob
    s3 = boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                      aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"], region_name="auto")
    cles = [o["Key"] for pg in s3.get_paginator("list_objects_v2").paginate(Bucket="openfirm-site", Prefix="_state/europe/pl-krs/")
            for o in pg.get("Contents", []) if o["Key"].endswith(".parquet")]
    parts = []
    for k in sorted(cles):
        f = "/tmp/" + k.rsplit("/", 1)[-1]; s3.download_file("openfirm-site", k, f); parts.append(pd.read_parquet(f)); os.remove(f)
    d = pd.concat(parts, ignore_index=True).drop_duplicates("numero")
    out = modele(d)
    os.makedirs("sortie/pl", exist_ok=True)
    out.to_parquet("sortie/pl/entreprises.parquet", index=False, compression="zstd")
    st = {"pays": "pl", "lignes": int(len(out)), "actives": int((out["statut"] == "actif").sum()), "tranches": len(cles),
          "source": "KRS (API ouverte)", "date": time.strftime("%Y-%m-%d")}
    json.dump(st, open("sortie/pl/stats.json", "w"))
    print(f"[pl] assemblé : {st}", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "sonde":
        sonde(); sys.exit(0)
    if sys.argv[1] == "maj":
        maj(); sys.exit(0)
    if sys.argv[1] == "assembler":
        assembler(); sys.exit(0)
    a, b = int(sys.argv[1]), int(sys.argv[2])
    rows, t0 = [], time.time()
    with ThreadPoolExecutor(4) as pool:   # 4 requêtes en cours au plus par tâche (environ 5 par seconde)
        for i, r in enumerate(pool.map(lire, range(a, b + 1))):
            if r:
                rows.append(r)
            if i and i % 5000 == 0:
                print(f"[pl] {a + i} : {len(rows)} trouvés ({int(time.time() - t0)} s)", flush=True)
    os.makedirs("sortie/pl-krs", exist_ok=True)
    pd.DataFrame(rows).to_parquet(f"sortie/pl-krs/{a:07d}-{b:07d}.parquet", index=False, compression="zstd")
    print(f"[pl] {a}-{b} : {len(rows)} entités en {int(time.time() - t0)} s", flush=True)
