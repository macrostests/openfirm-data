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
    tmp = f"/tmp/{cc}.parquet"
    cli.download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", tmp)
    d = pd.read_parquet(tmp, columns=CHAMPS); os.remove(tmp)
    d = d[d["numero"].notna() & (d["numero"].astype(str).str.strip() != "")]
    d["numero"] = d["numero"].astype(str).str.strip()
    d = d.drop_duplicates("numero", keep="last")
    n = puissance2(max(1, len(d) // PAR_PAQUET))
    d["_k"] = [fnv1a(x) % n for x in d["numero"]]
    from concurrent.futures import ThreadPoolExecutor
    pool = ThreadPoolExecutor(32); futs = []
    for k, g in d.groupby("_k"):
        idx, corps, pos = {}, io.BytesIO(), 0
        for r in g.drop(columns="_k").to_dict("records"):
            r = {a: b for a, b in r.items() if b is not None and b == b and b != ""}
            b = json.dumps(r, ensure_ascii=False, separators=(",", ":")).encode()
            idx[r["numero"]] = [pos, len(b)]; corps.write(b); pos += len(b)
        data = json.dumps({"v": 2, "i": idx}, separators=(",", ":")).encode() + b"\n" + corps.getvalue()
        futs.append(pool.submit(cli.put_object, Bucket="openfirm-site", Key=f"_state/europe/paquets/{cc}/{k:06d}.json.gz",
                                Body=gzip.compress(data, 6), ContentType="application/json"))
    for f in futs:
        f.result()
    envoyes = len(futs); pool.shutdown()
    print(f"[{cc}] {len(d)} fiches en {envoyes} paquets (N={n})", flush=True)
    return {"n": n, "total": int(len(d)), "actives": int((d["statut"] == "actif").sum())}


if __name__ == "__main__":
    cli = s3()
    try:
        man = json.loads(cli.get_object(Bucket="openfirm-site", Key="_state/europe/paquets/manifeste.json")["Body"].read())
    except Exception:
        man = {}
    for cc in sys.argv[1].split(","):
        try:
            man[cc] = faire(cli, cc)
        except Exception as e:
            print(f"[{cc}] ÉCHEC : {type(e).__name__}: {str(e)[:200]}", flush=True)
    cli.put_object(Bucket="openfirm-site", Key="_state/europe/paquets/manifeste.json", Body=json.dumps(man).encode(),
                   ContentType="application/json")
    print("manifeste :", json.dumps(man), flush=True)
