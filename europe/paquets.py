"""OpenFirm Europe — paquets de fiches pour le Worker (20.12.2026).

Lit _state/europe/<cc>/entreprises.parquet dans R2 et écrit des paquets au même format que les fiches suisses
(ligne d'index {"v":2,"i":{numero:[début,longueur]}} puis les fiches bout à bout, gzip) :
  _state/europe/paquets/<cc>/<k>.json.gz   avec k = fnv1a(numero) % N[cc]
et _state/europe/paquets/manifeste.json = {cc: {"n": N, "total": ..., "lu_le": ...}}.
Rien n'est servi tant que l'interrupteur EUROPE du Worker est éteint. Le journal ne montre que des comptes.
Usage : python europe/paquets.py gb,fr,...
"""
import gzip, io, json, os, sys, boto3
import pandas as pd

PAR_PAQUET = 1000         # fiches par paquet (environ 80 Ko compressés) : moins d'écritures R2
CHAMPS = ["numero", "nom", "forme_brute", "statut", "date_debut", "date_fin", "code_postal", "ville", "activite_brute",
          "source", "licence"]


def fnv1a(s):
    h = 0x811C9DC5
    for b in s.encode("utf-8"):
        h ^= b
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


def s3():
    return boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
                        region_name="auto")


def puissance2(x):
    n = 1
    while n < x:
        n *= 2
    return n


def faire(cli, cc):
    """En deux passes sur disque (mémoire basse, même pour 20 millions de lignes) :
    1) lecture du parquet par lots, chaque fiche va dans un des 256 tiroirs /tmp/t/<k % 256> ;
    2) chaque tiroir est relu, groupé par paquet k, et envoyé."""
    import pyarrow.parquet as pq, shutil
    from concurrent.futures import ThreadPoolExecutor
    tmp = f"/tmp/{cc}.parquet"
    cli.download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", tmp)
    pf = pq.ParquetFile(tmp)
    n = puissance2(max(1, pf.metadata.num_rows // PAR_PAQUET))
    shutil.rmtree("/tmp/t", ignore_errors=True); os.makedirs("/tmp/t")
    tiroirs = [open(f"/tmp/t/{i:03d}", "w", encoding="utf-8") for i in range(256)]
    vus, actives = set(), 0
    # 23.12 : Macao (commerçants) et Zimbabwe (noms sans mot de société) : peut-être des particuliers, aucune fiche
    fp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pays", f"{cc}.py"); melange = os.path.exists(fp) and "\ndef recolte(" in open(fp, encoding="utf8").read()   # 31.12 : pays réunis à partir de plusieurs listes (europe/pays) : ni individuelle, ni nom sans forme dont on ignore si c'est une personne
    sans_ind = melange or cc in ("mo", "zw", "be")   # 30.12 : Belgique, personnes physiques marquées dans recolte.py
    for lot in pf.iter_batches(batch_size=200000, columns=["id"] + CHAMPS + (["individuelle"] if sans_ind else [])):
        for r in lot.to_pylist():
            if sans_ind:
                ind = r.pop("individuelle", None)
                if ind or (melange and ind is None and (r.get("forme_brute") or "").strip().lower() in ("", "nan", "none", "(entreprise, forme non précisée)")):
                    continue
            if cc == "mk" and r.get("forme_brute") in ("Земјоделец", "Самостојна дејност"):   # 24.12 : agriculteurs et indépendants du fichier fiscal, absents du registre du commerce : aucune fiche
                continue
            if cc == "gr" and (r.get("forme_brute") or "").strip().lower() in ("", "non précisée", "none", "nan"):   # 30.12 : le registre mêle sociétés et personnes physiques : fiche seulement si le nom porte une forme de société
                continue
            num = str(r.get("numero") or "").strip(); ident = str(r.pop("id", None) or "")
            if not num and ":~" in ident:   # 30.12 : société sans numéro dans la source : fiche sous un repère à nous (« ~ » et 16 signes), à ne pas afficher comme un numéro officiel
                num = ident.split(":", 1)[1]
            if cc == "tc" and r.get("forme_brute") == "Business name":   # 1.01.2027 : enseignes, peut-être des personnes : aucune fiche
                continue
            if (cc == "hu" and num.startswith("ok-")) or (cc == "pt" and num.startswith("IMT-")):   # 1.01.2027 : listes lues avec l'accord de Louis pour une lecture privée seulement (OKNYIR, IMT) : aucune fiche
                continue
            if not num or num in vus:
                continue
            vus.add(num); r["numero"] = num
            actives += r.get("statut") == "actif"
            r = {a: (b.isoformat() if hasattr(b, "isoformat") else b) for a, b in r.items() if b not in (None, "")}   # dates (France)
            k = fnv1a(num) % n
            tiroirs[k % 256].write(f"{k}\t" + json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
    for t in tiroirs:
        t.close()
    total = len(vus); vus = None; os.remove(tmp)
    pool = ThreadPoolExecutor(32); futs = []
    for i in range(256):
        groupes = {}
        with open(f"/tmp/t/{i:03d}", encoding="utf-8") as f:
            for ligne in f:
                k, js = ligne.rstrip("\n").split("\t", 1)
                groupes.setdefault(int(k), []).append(js.encode())
        os.remove(f"/tmp/t/{i:03d}")
        for k, fiches in groupes.items():
            idx, corps, pos = {}, io.BytesIO(), 0
            for b in fiches:
                num = json.loads(b)["numero"]; idx[num] = [pos, len(b)]; corps.write(b); pos += len(b)
            data = json.dumps({"v": 2, "i": idx}, separators=(",", ":")).encode() + b"\n" + corps.getvalue()
            futs.append(pool.submit(cli.put_object, Bucket="openfirm-site", Key=f"_state/europe/paquets/{cc}/{k:06d}.json.gz",
                                    Body=gzip.compress(data, 6), ContentType="application/json"))
        if len(futs) > 2000:
            for f in futs:
                f.result()
            futs = []
    for f in futs:
        f.result()
    pool.shutdown()
    print(f"[{cc}] {total} fiches en {n} paquets", flush=True)
    return {"n": n, "total": int(total), "actives": int(actives)}


if __name__ == "__main__":
    cli = s3()
    try:
        man = json.loads(cli.get_object(Bucket="openfirm-site", Key="_state/europe/paquets/manifeste.json")["Body"].read())
    except Exception:
        man = {}
    faits = {}
    for cc in sys.argv[1].split(","):
        try:
            faits[cc] = faire(cli, cc)
            cli.put_object(Bucket="openfirm-site", Key=f"_state/europe/paquets/{cc}/manifeste.json", Body=json.dumps(faits[cc]).encode(),
                           ContentType="application/json")
        except Exception as e:
            print(f"[{cc}] ÉCHEC : {type(e).__name__}: {str(e)[:200]}", flush=True)
    # relu juste avant l'écriture : plusieurs pays peuvent finir en même temps
    try:
        man = json.loads(cli.get_object(Bucket="openfirm-site", Key="_state/europe/paquets/manifeste.json")["Body"].read())
    except Exception:
        man = {}
    man.update(faits)
    cli.put_object(Bucket="openfirm-site", Key="_state/europe/paquets/manifeste.json", Body=json.dumps(man).encode(),
                   ContentType="application/json")
    print("manifeste :", json.dumps(man), flush=True)
