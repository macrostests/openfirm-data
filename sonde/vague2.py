"""Sonde : comptes ouverts de Russie et du Monténégro. Fichiers, colonnes et totaux seulement."""
import json, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
j = lambda u: json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=50).read())
for d in ("irlspbru/RFSD", "stevyhacker/montenegro-companies-financials"):
    try:
        x = j(f"https://huggingface.co/api/datasets/{d}?blobs=true"); f = [(s["rfilename"], round((s.get("size") or 0) / 1e6)) for s in x["siblings"]]
        print("##", d, x.get("cardData", {}).get("license"), x.get("lastModified"), len(f), f[:45])
        y = j(f"https://datasets-server.huggingface.co/info?dataset={d}")
        for c, i in y["dataset_info"].items(): print("##", c, {k: v.get("dtype", "?") if isinstance(v, dict) else "liste" for k, v in i["features"].items()})
        t = urllib.request.urlopen(urllib.request.Request(f"https://huggingface.co/datasets/{d}/raw/main/README.md", headers=UA), timeout=50).read().decode()
        print("##", "lisezmoi", t.replace("\n", " | ")[:0])
    except Exception as e: print("##", d, "erreur", type(e).__name__, str(e)[:120])
import re
t = urllib.request.urlopen(urllib.request.Request("https://huggingface.co/datasets/irlspbru/RFSD/raw/main/README.md", headers=UA)).read().decode()
print("## licence", [t[max(0, m.start() - 200):m.end() + 250].replace("\n", " ") for m in re.finditer(r"(?i)licen[cs]e|thousand|imputed", t)][4:12])
z = j("https://zenodo.org/api/records/14622208"); print("## zenodo", z["metadata"].get("license"), z["metadata"].get("version"))
