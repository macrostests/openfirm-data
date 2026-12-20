"""OpenFirm Europe — liens entre sociétés suisses et étrangères (GLEIF niveau 2, CC0), 20.12.2026.

Entrée (R2) : _state/europe/monde/lei.parquet et liens_lei.parquet.
Sortie (R2) : _state/europe/liens_ch.json = {CHE123456789: [{lei, nom, pays, type, sens, registre, numero}]}
  sens « mere » = l'entité liée détient (consolide) la société suisse ; « fille » = la société suisse la détient.
  registre/numero : numéro national de l'entité liée quand GLEIF le donne (permet le lien vers sa fiche européenne).
Journal : comptes seulement.
"""
import json, os, re
import boto3, pandas as pd

cli = boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                   aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
                   region_name="auto")
for f in ("lei", "liens_lei"):
    cli.download_file("openfirm-site", f"_state/europe/monde/{f}.parquet", f"/tmp/{f}.parquet")
lei = pd.read_parquet("/tmp/lei.parquet")
r = pd.read_parquet("/tmp/liens_lei.parquet")
r = r[r["Relationship.RelationshipType"].isin(["IS_DIRECTLY_CONSOLIDATED_BY", "IS_ULTIMATELY_CONSOLIDATED_BY", "IS_INTERNATIONAL_BRANCH_OF"])]
if "Relationship.RelationshipStatus" in r:
    r = r[r["Relationship.RelationshipStatus"].fillna("ACTIVE") == "ACTIVE"]

lei = lei.set_index("LEI")
pays = lei["Entity.LegalAddress.Country"]
ch = lei[pays == "CH"]
num = ch["Entity.RegistrationAuthority.RegistrationAuthorityEntityID"].fillna("").str.upper().str.replace(r"[^0-9]", "", regex=True)
che = {k: "CHE" + v for k, v in num.items() if len(v) == 9}
print(f"LEI suisses : {len(ch)} ; avec numéro IDE lisible : {len(che)}", flush=True)

def info(l):
    if l not in lei.index:
        return None
    x = lei.loc[l]
    return {"lei": l, "nom": x["Entity.LegalName"], "pays": x["Entity.LegalAddress.Country"],
            "registre": x["Entity.RegistrationAuthority.RegistrationAuthorityID"],
            "numero": x["Entity.RegistrationAuthority.RegistrationAuthorityEntityID"]}

TYPE = {"IS_DIRECTLY_CONSOLIDATED_BY": "directe", "IS_ULTIMATELY_CONSOLIDATED_BY": "ultime", "IS_INTERNATIONAL_BRANCH_OF": "succursale"}
out, stats_pays = {}, {}
for a, b, t in zip(r["Relationship.StartNode.NodeID"], r["Relationship.EndNode.NodeID"], r["Relationship.RelationshipType"]):
    for suisse, autre, sens in ((a, b, "mere"), (b, a, "fille")):
        if suisse in che and autre != suisse:
            i = info(autre)
            if not i:
                continue
            i.update({"type": TYPE[t], "sens": sens})
            out.setdefault(che[suisse], []).append({k: v for k, v in i.items() if isinstance(v, str) and v})
            stats_pays[i["pays"]] = stats_pays.get(i["pays"], 0) + 1
etr = sum(1 for v in out.values() if any(x.get("pays") != "CH" for x in v))
print(f"sociétés suisses avec au moins un lien : {len(out)} ; dont avec un lien hors de Suisse : {etr}", flush=True)
print("liens par pays de l'entité liée (15 premiers) :", dict(sorted(stats_pays.items(), key=lambda x: -x[1])[:15]), flush=True)
cli.put_object(Bucket="openfirm-site", Key="_state/europe/liens_ch.json", Body=json.dumps(out, ensure_ascii=False).encode(),
               ContentType="application/json")
json.dump({"societes_suisses_liees": len(out), "avec_lien_etranger": etr, "par_pays": stats_pays},
          open("europe/liens_ch_stats.json", "w"), ensure_ascii=False, indent=1)
