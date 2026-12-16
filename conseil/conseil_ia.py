#!/usr/bin/env python3
"""Conseil OpenFirm : 5 avis (Fable 5.2 + recherche web) puis une synthèse, par l'API Anthropic (lots).

Entrée : contexte.md.enc (chiffré avec cle_publique.pem du dépôt, lu avec la clé des secrets).
Sortie : conseil.json.enc (chiffré avec cle_claude_pub.pem ; seul Claude peut le lire).
Le journal n'écrit que des états et des comptes de jetons (dépôt public).
"""
import json
import os
import struct
import sys
import time
import urllib.error
import urllib.request

API = "https://api.anthropic.com/v1"
MODELE = os.environ.get("MODELE", "claude-fable-5-2")

COMMUN = """Tu fais partie d'un conseil d'experts pour OpenFirm, un site suisse gratuit qui republie le registre du commerce. Le contexte complet suit.
Règles : réponds en français, phrases courtes. Cherche sur le web (sources officielles, études, sites des concurrents) avant d'affirmer.
Pour chaque fait chiffré, donne la source (URL). Distingue « vérifié » (source lue), « estimé » (avec hypothèses) et « non trouvé ».
Sois concret : règles de calcul précises sur nos données, cibles, prix, étapes. Pas de généralités. 1 200 à 2 000 mots."""

MEMBRES = {
    "fraude": """Rôle : enquêteur financier spécialisé dans la fraude d'entreprise et les faillites abusives.
Question : quels schémas de fraude ou d'abus peut-on détecter avec des données de type registre du commerce + faillites + réseau personnes-sociétés (P2P : co-mandats, chaînes de reprises, communautés, adresses partagées, marchés publics, marques) ?
Regarde ce que font les autorités à l'étranger et en Suisse (ex. réforme suisse contre les faillites abusives en vigueur depuis 2025, Companies House et Insolvency Service au Royaume-Uni, lois allemandes contre les Firmenbestatter, Belgique, Pays-Bas, Italie).
Livre : 10 à 15 signaux, chacun avec définition calculable sur nos données, ce qu'il détecte, faux positifs attendus, et ce qu'apporte le réseau P2P en plus d'une société seule. Classe-les par valeur.""",
    "agent": """Rôle : architecte produit de systèmes de surveillance et d'alerte (monitoring, KYC, risque fournisseurs).
Question : comment construire un « agent de surveillance » OpenFirm : listes de sociétés ou de personnes suivies, comparaison chaque nuit, tri des alertes par un modèle d'IA, explication avec lien vers chaque publication source, dossier prêt à transmettre ?
Livre : le produit minimal faisable en 4 semaines par une personne avec des agents IA et quelques dizaines de francs par mois ; architecture ; ce que fait l'IA et ce qu'elle ne doit pas faire ; contrôle humain ; coûts estimés ; différences de version pour créanciers privés et pour autorités ; comment mesurer la qualité des alertes.""",
    "concurrence": """Rôle : analyste concurrentiel du marché de l'information d'entreprise en Suisse et en Europe.
Question : que proposent Moneyhouse, Zefix, easymonitoring, Creditreform, CRIF, Dun & Bradstreet, Orbis, North Data, Teledata et d'autres (surveillance, réseau, détection de fraude, prix) ? Où est la vraie plus-value possible d'OpenFirm ?
Livre : tableau des offres et prix publics (vérifiés), leurs manques, 5 plus-values concrètes et défendables pour OpenFirm, et ce qu'il serait inutile de copier.""",
    "clients": """Rôle : spécialiste de la vente aux administrations suisses et aux créanciers (banques, assureurs-crédit, fiduciaires, caisses sociales, offices des poursuites et faillites).
Question : qui paierait pour des signaux de fraude ou un agent de surveillance, combien, par quel chemin d'achat ? Règles des marchés publics (seuils gré à gré), budgets, besoins de preuve, pilote.
Livre : 10 types de clients classés par probabilité de payer en 2027, pour chacun le besoin précis, le prix plausible (estimé, avec hypothèses), la porte d'entrée, la preuve demandée ; un pilote gratuit idéal ; les 3 premiers à contacter (par rôle, sans nom de personne).""",
    "contradicteur": """Rôle : avocat suisse de la protection des données et contradicteur du conseil.
Question : quels sont les vrais risques juridiques et de réputation à vendre des signaux de fraude ou un agent de surveillance, selon qu'il porte sur des sociétés ou des personnes, et selon l'acheteur (autorité ou privé) ? LPD (profilage à risque élevé, art. 5 let. g ; analyse d'impact ; art. 30-31), art. 936 CO, bases légales des autorités, secret de fonction, LCD.
Livre : ce qui est permis, ce qui est risqué, ce qui est à éviter, avec articles et jurisprudence quand elle existe (vérifiée) ; la conception qui garde le produit sûr ; puis, en avocat du diable : ce produit éloigne-t-il OpenFirm de son but (trafic) ? Que faudrait-il faire à la place ?""",
}

SYNTHESE = """Tu présides le conseil. Voici les 5 avis. Fais la synthèse pour le fondateur (il lit sur téléphone : phrases courtes, pas de jargon).
Livre, en français, 1 500 mots au plus :
1. Le verdict en 5 lignes.
2. Les 5 meilleures opportunités classées (pour chacune : à qui, quoi, pourquoi nous, revenu estimé avec hypothèses, risque).
3. Le prototype à construire d'abord : 8 à 10 signaux avec leur définition exacte sur nos données, et la démo à montrer (anonymisée).
4. Le plan de 90 jours, semaine par semaine pour le premier mois.
5. Ce qu'il ne faut pas faire.
6. Les points où les avis divergent, et ce qu'il faut trancher.
Garde les sources des faits chiffrés (URL). Marque « estimé » ce qui n'est pas vérifié."""


def entete():
    return {"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01", "content-type": "application/json"}


def http(url, data=None):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None, headers=entete(),
                                 method="POST" if data is not None else "GET")
    for essai in range(6):
        try:
            with urllib.request.urlopen(req, timeout=900) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 529) and essai < 5:
                time.sleep(30 * (essai + 1))
                continue
            sys.exit("API %s : %s" % (e.code, e.read()[:400].decode("utf-8", "replace")))
        except urllib.error.URLError:
            time.sleep(30 * (essai + 1))
    sys.exit("API injoignable")


def params(systeme, texte, recherches):
    p = {"model": MODELE, "max_tokens": int(os.environ.get("MAXTOK", "32000")), "system": systeme, "messages": [{"role": "user", "content": texte}]}
    if recherches:
        p["tools"] = [{"type": "web_search_20250305", "name": "web_search", "max_uses": recherches}]
    return p


def lot(demandes):
    """demandes : {id: params} → {id: (texte, usage)} ; journal sans contenu."""
    b = json.loads(http(API + "/messages/batches", {"requests": [{"custom_id": k, "params": v} for k, v in demandes.items()]}))
    while b["processing_status"] != "ended":
        time.sleep(60)
        b = json.loads(http(API + "/messages/batches/" + b["id"]))
        print("lot :", json.dumps(b.get("request_counts")), flush=True)
    out = {}
    for ligne in http(b["results_url"]).decode("utf-8").splitlines():
        if not ligne.strip():
            continue
        x = json.loads(ligne)
        r = x.get("result", {})
        if r.get("type") != "succeeded":
            print("échec :", x["custom_id"], json.dumps(r)[:300], flush=True)
            continue
        m = r["message"]
        texte = "\n".join(c.get("text", "") for c in m["content"] if c.get("type") == "text")
        sources = sorted({ci.get("url") for c in m["content"] if c.get("type") == "text" for ci in (c.get("citations") or []) if ci.get("url")})
        out[x["custom_id"]] = {"texte": texte, "sources": sources, "usage": m.get("usage"), "fin": m.get("stop_reason")}
        print("fini :", x["custom_id"], json.dumps(m.get("usage")), m.get("stop_reason"), flush=True)
    return out


def chiffrer(data, pub):
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    k = serialization.load_pem_public_key(open(pub, "rb").read())
    key, nonce = AESGCM.generate_key(256), os.urandom(12)
    ek = k.encrypt(key, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
    return b"OFE1" + struct.pack(">H", len(ek)) + ek + nonce + AESGCM(key).encrypt(nonce, data, None)


def dechiffrer(blob, priv):
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    n = struct.unpack(">H", blob[4:6])[0]
    ek, nonce, ct = blob[6:6 + n], blob[6 + n:18 + n], blob[18 + n:]
    k = serialization.load_pem_private_key(open(priv, "rb").read(), password=None)
    key = k.decrypt(ek, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
    return AESGCM(key).decrypt(nonce, ct, None)


def main():
    ici = os.path.dirname(os.path.abspath(__file__))
    contexte = dechiffrer(open(os.path.join(ici, "contexte.md.enc"), "rb").read(), "keys/openfirm-data.pem").decode()
    systeme = COMMUN + "\n\n" + contexte
    faire = [k for k in os.environ.get("AVIS", ",".join(MEMBRES)).split(",") if k]
    avis = lot({k: params(systeme, MEMBRES[k], 15) for k in faire})
    prec = os.path.join(ici, "avis_prec.json.enc")
    if os.path.exists(prec):
        for k, v in json.loads(dechiffrer(open(prec, "rb").read(), "keys/openfirm-data.pem")).items():
            avis.setdefault(k, v)
    recueil = "\n\n".join("=== Avis « %s » ===\n%s\nSources : %s" % (k, v["texte"], ", ".join(v["sources"])) for k, v in avis.items())
    synth = lot({"synthese": params(systeme, SYNTHESE + "\n\n" + recueil, 5)})
    res = {"avis": avis, "synthese": synth.get("synthese")}
    open("conseil.json.enc", "wb").write(chiffrer(json.dumps(res, ensure_ascii=False).encode(), os.path.join(ici, "cle_claude_pub.pem")))
    tot = {}
    for v in list(avis.values()) + ([synth["synthese"]] if synth.get("synthese") else []):
        for k, n in (v.get("usage") or {}).items():
            if isinstance(n, int):
                tot[k] = tot.get(k, 0) + n
            elif isinstance(n, dict):
                for k2, n2 in n.items():
                    if isinstance(n2, int):
                        tot[k + "." + k2] = tot.get(k + "." + k2, 0) + n2
    print("total :", json.dumps(tot), flush=True)


if __name__ == "__main__":
    main()
