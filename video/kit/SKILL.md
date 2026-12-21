---
name: openfirm-tiktok-edit
description: Créer une vidéo courte OpenFirm (TikTok, Reels, Shorts, LinkedIn) dans la DA « Not for us » : veille des tendances, choix d'un format qui bascule de façon inattendue sur OpenFirm, montage maison (globe, archives, voix, drop), contrôles et journal des résultats. À utiliser pour toute vidéo OpenFirm, y compris la vidéo du jour.
---

# Vidéos OpenFirm qui percent

Tout ce qu'il faut est dans ce dossier :
- `references/da.md` : logo (le vrai : « Fluide 1 », anneau + point vermillon), couleurs, polices, habillage, son.
- `references/prompt-complet.md` : la méthode entière, les outils, les chiffres autorisés, les droits.
- `references/formats.md` : 14 formats « tendance → bascule OpenFirm » et la règle de rotation.
- `references/veille-et-apprentissage.md` : où trouver les tendances, comment analyser une vidéo qui marche, comment apprendre de nos stats.
- `references/journal.md` : le journal des vidéos et des recettes relevées (à tenir à jour).
- `scripts/analyse_reference.py` : mesure la recette d'une vidéo (coupes, rythme, crochet, drop).
- `code/` : le moteur de rendu (globe, scènes, plan minuté, aperçus).
- `assets/` : logos, polices (OFL), images clés des vidéos validées, planche de charte, carte 3D.

## Déroulé (une vidéo)
1. **Lire** `da.md`, `formats.md` et la fin de `journal.md` (formats récents, résultats).
2. **Veille (10 min max)** : Creative Center (sons et vidéos en tendance, pays Suisse si possible, sinon FR/DE). Choisir UNE tendance détournable.
3. **Choisir le format** : différent des 2 derniers jours ; changer au moins 3 leviers sur 6 (format, son, palette, matière, voix, langue).
4. **Écrire** le plan minuté en 5 lignes : crochet (0–2 s, mouvement dès la 1re image), montée, bascule, preuve, fin en boucle.
5. **Vérifier les chiffres** (partie 6 de `prompt-complet.md` ou source officielle citée). Aucun nom de personne réelle.
6. **Fabriquer** avec `code/` (vertical d'abord, `OF_VERTICAL=1`). Aperçus fixes avant le rendu complet.
7. **Contrôler** : 1re coupe avant 1,5 s, texte dans la zone sûre (15–75 % de la hauteur), drop à la frame, durée 12–35 s (sauf manifeste), boucle.
   Lancer `scripts/analyse_reference.py` sur notre propre fichier final : comparer à la recette de la tendance.
8. **Livrer** : version avec son + version sans musique, légende proposée (≤ 8 mots), heure de publication proposée, et une ligne ajoutée au journal.

## Règles
- On copie des recettes, jamais des vidéos : pas d'images, de voix ou de montage d'autrui (TikTok exclut du fil « Pour toi » le contenu repris sans apport).
- Le vermillon est le seul accent. Le logo n'apparaît qu'à la fin.
- Voix ElevenLabs : environ 600 crédits par prise ; le compte gratuit en a 10 000 par mois, donc voix 2 à 3 fois par semaine au plus, sinon « texte + son ».
- Écrire à Louis en français clair, phrases courtes (il lit sur téléphone).
