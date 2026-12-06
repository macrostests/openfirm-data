"""Test : une image de marque Swissreg avec le jeton de l'API (compte Datenabgabe). Aucun fichier gardé."""
import requests, swissreg
urls = ["https://www.swissreg.ch/public/api/v1/resources/img/6RKtbNjvpTRGsDDGrvth14aKhfxdHZuci",
        "https://www.swissreg.ch/public/api/v1/resources/img/A7ZiWpwRdzxUxcTx7bFZi2gBkYZyHWQdh",
        "https://www.swissreg.ch/public/api/v1/resources/img/NHhnCNCMXeGhUW2fvP6Bxgu2ffupXXBnQ"]
for u in urls:
    for h in ({"Authorization": "Bearer " + swissreg.JETON.get()}, {"Authorization": "Bearer " + swissreg.JETON.get(), "Accept": "image/*"}):
        r = requests.get(u, headers=h, timeout=30, allow_redirects=False)
        print(r.status_code, r.headers.get("Content-Type"), len(r.content), r.headers.get("Location", "")[:60])
