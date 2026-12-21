"""Liste des pays à refaire pour la carte : ceux récoltés ce jour selon europe/cadence.json (comme europe-maj.yml).
« monde » (GLEIF) refait tous les pays du socle LEI. Argument « tout » : tous les pays qui ont un fichier de villes."""
import datetime, glob, json, os, sys
c = json.load(open("europe/cadence.json")); d = datetime.date.today()
if len(sys.argv) > 1 and sys.argv[1] == "tout":
    jour = [k for k in c if not k.startswith("_")]
elif len(sys.argv) > 1 and sys.argv[1]:
    jour = sys.argv[1].split(",")
else:
    jour = [k for k, v in c.items() if not k.startswith("_") and (v["freq"] == "quotidien"
            or (v["freq"] == "hebdo" and d.weekday() == v["jour"]) or (v["freq"] == "mensuel" and d.day == v["jour"]))]
nationaux = {k for k in c if not k.startswith("_") and k != "monde"}
out = [k for k in jour if k != "monde"]
if "monde" in jour:   # socle LEI : tous les pays qui n'ont pas de registre national récolté
    for f in glob.glob("europe/villes/*.json"):
        n = os.path.basename(f)[:-5]
        if n != "resume" and n[:2] not in {x[:2] for x in nationaux} and n not in out:
            out.append(n)
print(",".join(sorted(set(out))))
