"""Collecte des marques du registre suisse (IPI, API datadelivery de Swissreg).

Parcours par date de dernière mise à jour (LastUpdate croissant) : chaque passage reprend
à la date la plus récente déjà lue (fichier d'état), donc le même code sert au parcours
complet (plusieurs nuits, quota de 2 Gio par 24 h) et à la mise à jour quotidienne.

Identifiants : secrets SWISSREG_USER et SWISSREG_PASSWORD (jamais affichés).
Sortie : JSONL compressé et chiffré (même format que collect.py), une ligne par marque.
Journal : seulement des nombres (aucun nom de titulaire).
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
import uuid
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collect import run  # noqa: E402  (chiffrement + gzip identiques à la FOSC)

ZURICH = ZoneInfo("Europe/Zurich")
IDP = "https://idp.ipi.ch/auth/realms/egov/protocol/openid-connect/token"
API = "https://www.swissreg.ch/public/api/v1"
UA = {"User-Agent": "OpenFirm-collecte/1.0 (contact@openfirm.ch)"}
S = requests.Session()
S.headers.update(UA)


def L(e):
    return e.tag.split("}")[-1]


class Jeton:
    """Jeton réutilisé tant qu'il vit ; rafraîchi avant expiration (consigne de l'IPI)."""

    def __init__(self):
        self.acces = self.refresh = None
        self.t = 0.0
        self.vie = self.vie_refresh = 0

    def _prendre(self, data):
        r = S.post(IDP, data=dict(data, client_id="datadelivery-api-client"), timeout=60)
        if r.status_code != 200:
            raise SystemExit("jeton refusé : HTTP %s %s" % (r.status_code, (r.json() if r.headers.get("content-type", "").startswith("application/json") else {}).get("error")))
        j = r.json()
        self.acces, self.refresh = j["access_token"], j.get("refresh_token")
        self.vie, self.vie_refresh = int(j.get("expires_in", 300)), int(j.get("refresh_expires_in", 0))
        self.t = time.time()

    def get(self):
        age = time.time() - self.t
        # Rafraîchir avant l'expiration du jeton de rafraîchissement (360 s), sinon nouveau jeton complet.
        if self.acces and age < min(self.vie - 60, (self.vie_refresh or self.vie) - 60):
            return self.acces
        if self.refresh and age < self.vie_refresh - 10:
            try:
                self._prendre({"grant_type": "refresh_token", "refresh_token": self.refresh})
                return self.acces
            except SystemExit:
                pass
        self._prendre({"grant_type": "password", "username": os.environ["SWISSREG_USER"],
                       "password": os.environ["SWISSREG_PASSWORD"]})
        return self.acces


JETON = Jeton()
STATS = {"requetes": 0, "octets": 0, "marques": 0, "erreurs": 0}


def appel(inner, tries=5):
    ts = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()
    body = ('<ApiRequest xmlns="urn:ige:schema:xsd:datadeliverycore-1.0.0" '
            'xmlns:tm="urn:ige:schema:xsd:datadeliverytrademark-1.0.0" uuid="%s" timestamp="%s">%s</ApiRequest>'
            % (uuid.uuid4(), ts, inner)).encode()
    for i in range(tries):
        try:
            r = S.post(API, data=body, timeout=180, headers={
                "Authorization": "Bearer " + JETON.get(), "Accept": "application/xml", "Content-Type": "application/xml"})
        except requests.RequestException as e:
            STATS["erreurs"] += 1
            print("connexion :", type(e).__name__, "essai", i + 1, file=sys.stderr, flush=True)
            JETON.acces = None
            time.sleep(30 * (i + 1))
            continue
        STATS["requetes"] += 1
        if r.status_code == 200:
            STATS["octets"] += int(r.headers.get("Ratelimit-Weight") or len(r.content))
            return ET.fromstring(r.content)
        STATS["erreurs"] += 1
        attente = delai_retry(r.headers.get("Retry-After"))
        print("HTTP", r.status_code, "attente", attente, "essai", i + 1, file=sys.stderr, flush=True)
        if r.status_code == 429 or attente > 900:
            raise QuotaAtteint()
        if r.status_code in (401, 403):
            JETON.acces = JETON.refresh = None
        time.sleep(max(attente, 30 * (i + 1)))
    raise Interruption()



def delai_retry(v):
    """Retry-After en secondes : nombre (« 120 ») ou date HTTP (« Sat, 5 Dec 2026 21:15:09 GMT », vu le 5.12)."""
    if not v:
        return 0
    try:
        return max(0, int(v))
    except ValueError:
        pass
    try:
        from email.utils import parsedate_to_datetime
        import datetime as _dt
        d = parsedate_to_datetime(v)
        return max(0, int((d - _dt.datetime.now(_dt.timezone.utc)).total_seconds()))
    except (TypeError, ValueError, IndexError):
        return 60

class QuotaAtteint(Exception):
    pass


class Interruption(Exception):
    pass


def iso(v):
    d = dt.datetime.fromisoformat(v)
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def reprise(v):
    """Point de reprise : la dernière version lue, incluse (les doublons sont dédoublonnés à l'import).
    Pas de marge : des centaines de milliers de marques partagent la même journée (migration de 2021)."""
    return iso(v).astimezone(ZURICH).isoformat(timespec="milliseconds") if v else None


def requete_initiale(depuis, taille):
    lu = '<LastUpdate from="%s"/>' % depuis if depuis else "<LastUpdate/>"
    return ('<Action type="TrademarkSearch"><tm:TrademarkSearchRequest xmlns="urn:ige:schema:xsd:datadeliverycommon-1.0.0">'
            '<Representation details="Default" images="Link"/><Page size="%d"/><Query>%s</Query>'
            '<Sort><LastUpdateSort>Ascending</LastUpdateSort></Sort></tm:TrademarkSearchRequest></Action>' % (taille, lu))


def texte(e, nom):
    for c in e.iter():
        if L(c) == nom and (c.text or "").strip():
            return c.text.strip()
    return None


def personnes(tm, sac):
    out = []
    for b in tm.iter():
        if L(b) != sac:
            continue
        for p in b:
            d = {"nom": texte(p, "PersonFullName") or texte(p, "LegalEntityName"),
                 "entite": texte(p, "LegalEntityName"),
                 "adresse": [c.text.strip() for c in p.iter() if L(c) == "AddressLineText" and (c.text or "").strip()],
                 "pays": texte(p, "CountryCode")}
            out.append(d)
    return out


def marque(tm):
    return {
        "office": texte(tm, "RegistrationOfficeCode"),
        "numero": texte(tm, "RegistrationNumber"),
        "demande": texte(tm, "ApplicationNumberText"),
        "depot": texte(tm, "ApplicationDate"),
        "enregistrement": texte(tm, "RegistrationDate"),
        "echeance": texte(tm, "ExpiryDate"),
        "statut": texte(tm, "MarkCurrentStatusCode"),
        "categorie": texte(tm, "MarkCategory"),
        "type": texte(tm, "MarkFeatureCategory"),
        "texte": texte(tm, "MarkSignificantVerbalElementText"),
        "classes": sorted({int(c.text) for c in tm.iter() if L(c) == "ClassNumber" and (c.text or "").strip().isdigit()}),
        "titulaires": personnes(tm, "ApplicantBag"),
        "mandataires": [p["nom"] for p in personnes(tm, "RepresentativeBag")],
        "images": [c.text.strip() for c in tm.iter() if L(c) == "FileName" and (c.text or "").strip()],
        "version": texte(tm, "VersionDateTime"),
    }


def parcourir(depuis, budget, duree, taille, lot, sortie, pub, prefixe, sauver=None):
    """Lit les marques mises à jour depuis `depuis` jusqu'au budget (octets) ou à la durée (s)."""
    t0, total, derniere, n_lot, fichiers = time.time(), None, depuis, 0, []
    tampon = []

    def vider():
        nonlocal n_lot
        if not tampon:
            return
        n_lot += 1
        data = list(tampon)
        fichiers.append(run("%s-%03d" % (prefixe, n_lot), lambda w: [w(x) for x in data], sortie, pub))
        tampon.clear()
        if sauver:  # l'état suit les fichiers écrits : une coupure ne perd rien
            sauver(derniere, [os.path.basename(f) for f in fichiers])

    inner, fin = requete_initiale(depuis, taille), "budget"
    try:
        while True:
            root = appel(inner)
            meta = {L(e): e.text for e in root.iter() if L(e) in ("TotalItemCount", "ItemCountOffset", "ItemCount")}
            if total is None:
                total = int(meta.get("TotalItemCount") or 0)
                print("à lire depuis", depuis or "le début", ":", total, "marques", file=sys.stderr, flush=True)
            for tm in root.iter():
                if L(tm) == "Trademark":
                    m = marque(tm)
                    tampon.append(m)
                    STATS["marques"] += 1
                    if m["version"] and (derniere is None or iso(m["version"]) > iso(derniere)):
                        derniere = m["version"]
            if len(tampon) >= lot:
                vider()
            conts = [c for c in root.iter() if L(c) == "Continuation" and c.get("name") == "NextPage"]
            if STATS["requetes"] % 50 == 0:
                print("lu", STATS, "%.0f min" % ((time.time() - t0) / 60), file=sys.stderr, flush=True)
            if not conts:
                fin = "complet"
                break
            if STATS["octets"] >= budget:
                fin = "budget"
                break
            if time.time() - t0 >= duree:
                fin = "duree"
                break
            inner = "".join(ET.tostring(c, encoding="unicode") for c in conts)
    except QuotaAtteint:
        fin = "quota"
    except Interruption:
        fin = "erreurs"
    vider()
    return {"fin": fin, "depuis": depuis, "derniere_version": derniere, "total_annonce": total,
            "fichiers": [os.path.basename(f) for f in fichiers], "stats": dict(STATS),
            "le": dt.datetime.now(dt.timezone.utc).isoformat()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--etat", default="etat-swissreg.json", help="fichier d'état (lu puis réécrit)")
    ap.add_argument("--budget-mio", type=float, default=1700.0, help="octets de réponse par passage (quota IPI : 2 Gio / 24 h)")
    ap.add_argument("--duree-min", type=float, default=320.0)
    ap.add_argument("--taille", type=int, default=128)
    ap.add_argument("--lot", type=int, default=20000)
    ap.add_argument("--out", default="out")
    ap.add_argument("--pub", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "cle_publique.pem"))
    a = ap.parse_args()
    etat = json.load(open(a.etat)) if os.path.exists(a.etat) else {}
    depuis = reprise(etat.get("derniere_version"))
    prefixe = "swissreg-" + dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d-%H%M")
    def sauver(derniere, fichiers):
        e = dict(etat, derniere_version=derniere or etat.get("derniere_version"), fin="en cours", fichiers=fichiers,
                 le=dt.datetime.now(dt.timezone.utc).isoformat())
        json.dump(e, open(a.etat, "w"), ensure_ascii=False, indent=1)
    r = parcourir(depuis, int(a.budget_mio * 1024 * 1024), a.duree_min * 60, a.taille, a.lot, a.out, a.pub, prefixe, sauver)
    r["passages"] = etat.get("passages", 0) + 1
    r["complet_une_fois"] = etat.get("complet_une_fois", False) or r["fin"] == "complet"
    if r["derniere_version"] is None:
        r["derniere_version"] = etat.get("derniere_version")
    json.dump(r, open(a.etat, "w"), ensure_ascii=False, indent=1)
    print("fini", json.dumps({k: v for k, v in r.items() if k != "fichiers"}, ensure_ascii=False), file=sys.stderr)


if __name__ == "__main__":
    main()
