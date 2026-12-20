"""OpenFirm Monde — Pologne, registre KRS via l'API ouverte du ministère de la Justice (api-krs.ms.gov.pl), 20.12.2026.

Pas de fichier complet : on interroge chaque numéro KRS (extrait actuel, sans clé), à un rythme modéré (3 requêtes/s par tâche).
  python europe/krs.py 1 150000   -> sortie/pl-krs/0000001-0150000.parquet
Registres : P (entreprises) puis S (associations) pour chaque numéro. Journal : comptes seulement.
"""
import json, os, sys, time, urllib.request, urllib.error
import pandas as pd
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "OpenFirm/1.0 (+https://openfirm.ch; contact@openfirm.ch)", "Accept": "application/json"}


def lire(krs):
    for rej in ("P", "S"):
        u = f"https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/{krs:010d}?rejestr={rej}&format=json"
        for essai in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40) as r:
                    j = json.loads(r.read())
                break
            except urllib.error.HTTPError as e:
                j = None
                if e.code == 404:
                    break
                time.sleep(2 * (essai + 1))
            except Exception:
                j = None; time.sleep(2 * (essai + 1))
        if j:
            o = j.get("odpis", {}); n = o.get("naglowekA", {}); d1 = o.get("dane", {}).get("dzial1", {})
            p = d1.get("danePodmiotu", {}); sid = d1.get("siedzibaIAdres", {}); ids = p.get("identyfikatory", {})
            return {"numero": f"{krs:010d}", "registre": rej, "nom": p.get("nazwa"), "forme_brute": p.get("formaPrawna"),
                    "date_debut": n.get("dataRejestracjiWKRS"), "date_fin": n.get("dataWykreslenia") if isinstance(n.get("dataWykreslenia"), str) else None,
                    "ville": (sid.get("siedziba") or {}).get("miejscowosc"), "code_postal": (sid.get("adres") or {}).get("kodPocztowy"),
                    "regon": ids.get("regon"), "nip": ids.get("nip")}
    return None


if __name__ == "__main__":
    a, b = int(sys.argv[1]), int(sys.argv[2])
    rows, t0 = [], time.time()
    with ThreadPoolExecutor(2) as pool:
        for i, r in enumerate(pool.map(lire, range(a, b + 1))):
            if r:
                rows.append(r)
            if i % 2 == 0:
                time.sleep(0.33)   # environ 4 à 6 requêtes par seconde au total
            if i and i % 20000 == 0:
                print(f"[pl] {a + i} : {len(rows)} trouvés ({int(time.time() - t0)} s)", flush=True)
    os.makedirs("sortie/pl-krs", exist_ok=True)
    pd.DataFrame(rows).to_parquet(f"sortie/pl-krs/{a:07d}-{b:07d}.parquet", index=False, compression="zstd")
    print(f"[pl] {a}-{b} : {len(rows)} entités en {int(time.time() - t0)} s", flush=True)
