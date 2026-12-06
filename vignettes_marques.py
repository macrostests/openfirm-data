"""Vignettes des images déposées des marques reliées à une société (liste _state/marques-images.json, écrite par la
nuit). Chaque image est lue une fois avec le jeton de l'API IPI (compte Datenabgabe), réduite à 160 px (WebP) et rangée
dans R2 (mq/<office>-<numéro>.webp) ; la table D1 mq est mise à jour (img = 1). Budget en octets lus par passage,
pour rester sous la limite IPI de 2 Gio par 24 h avec la collecte quotidienne. Aucune autre donnée n'est gardée."""
import argparse, io, json, os, subprocess, sys, time
import boto3, requests
from PIL import Image
import swissreg

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget-mio", type=int, default=900)
    a = ap.parse_args()
    s3 = boto3.client("s3", endpoint_url="https://%s.r2.cloudflarestorage.com" % os.environ["R2_ACCOUNT_ID"],
                      aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
                      region_name="auto")
    def lire_json(k, defaut):
        try:
            return json.loads(s3.get_object(Bucket="openfirm-site", Key=k)["Body"].read())
        except Exception:
            return defaut
    images = lire_json("_state/marques-images.json", [])
    faites = set(lire_json("_state/marques-vignettes.json", []))
    a_faire = [x for x in images if x["k"] not in faites]
    print(len(images), "images ;", len(faites), "déjà faites ;", len(a_faire), "à faire", flush=True)
    lu, nouvelles, erreurs = 0, [], 0
    for x in a_faire:
        if lu > a.budget_mio * 2**20:
            break
        try:
            r = requests.get(x["u"], headers={"Authorization": "Bearer " + swissreg.JETON.get()}, timeout=60)
        except requests.RequestException:
            erreurs += 1; continue
        lu += len(r.content)
        if r.status_code == 429 or r.status_code >= 500:
            print("arrêt : HTTP", r.status_code); break
        if r.status_code != 200 or not r.headers.get("Content-Type", "").startswith("image/"):
            erreurs += 1; continue
        try:
            im = Image.open(io.BytesIO(r.content)); im.load(); im = im.convert("RGBA")
            im.thumbnail((160, 160), Image.LANCZOS)
            fond = Image.new("RGBA", im.size, (255, 255, 255, 255)); fond.alpha_composite(im)
            b = io.BytesIO(); fond.convert("RGB").save(b, "WEBP", quality=82, method=6)
        except Exception:
            erreurs += 1; continue
        s3.put_object(Bucket="openfirm-site", Key="mq/%s.webp" % x["k"], Body=b.getvalue(), ContentType="image/webp",
                      CacheControl="public, max-age=604800")
        nouvelles.append(x["k"]); faites.add(x["k"])
        time.sleep(0.05)
    s3.put_object(Bucket="openfirm-site", Key="_state/marques-vignettes.json", Body=json.dumps(sorted(faites)).encode(),
                  ContentType="application/json")
    print(len(nouvelles), "vignettes ;", round(lu / 2**20), "Mio lus ;", erreurs, "erreurs", flush=True)
    if nouvelles:
        with open("vignettes.sql", "w") as f:
            for i in range(0, len(nouvelles), 200):
                lot = nouvelles[i:i + 200]
                cond = " OR ".join("(off='%s' AND num='%s')" % tuple(k.replace("'", "''").split("-", 1)) for k in lot)
                f.write("UPDATE mq SET img = 1 WHERE %s;\n" % cond)

if __name__ == "__main__":
    sys.exit(main())
