# Prompt complet : créer une vidéo OpenFirm qui peut percer

> À coller dans une nouvelle session (projet « Sites », axe OpenFirm). Remplir seulement la partie 0.
> Tout le reste est la méthode qui a produit « OpenFirm World – not for us » (20.12.2026), validée par Louis.

---

## 0. La demande (à remplir)
- **Format choisi :** [un format de `formats.md`, ou « choisis selon la veille du jour »]
- **Tendance ou son à détourner :** [lien ou nom, ou « trouve-la dans le Creative Center »]
- **Sujet OpenFirm :** [ex. « les faillites 2026 », « qui possède qui », « ta commune en chiffres », « lancement Monde »]
- **Phrase de bascule :** [ex. « BUT NOT FOR US. »] — **phrase finale :** [ex. « Nothing stays hidden. »]
- **Langue :** [français, anglais, allemand]
- **Formats :** vertical 1080x1920 d'abord (TikTok, Reels, Shorts), horizontal 1920x1080 si utile (LinkedIn, X).
- **Durée :** 12 à 35 s pour TikTok (le pic d'abandon arrive après environ 35 s), jusqu'à 50 s pour un film « manifeste ».

Tu travailles seul du début à la fin. Tu ne demandes rien sauf une dépense ou une question juridique. Tu montres d'abord le plan minuté en 5 lignes, puis tu livres.

---

## 1. Les 4 lois d'une vidéo OpenFirm qui perce
1. **La 1re seconde décide.** L'image d'ouverture bouge déjà, le texte d'écran pose une tension, aucun logo, aucun « bonjour ». Les guides du secteur s'accordent : le temps regardé et le taux de visionnage complet sont les signaux les plus forts, et l'abandon se joue dans les 3 premières secondes.
2. **La bascule.** On entre par quelque chose que le public reconnaît (une tendance, un son, un format connu, une question banale) puis on bascule, de façon nette et inattendue, sur OpenFirm. Silence, écran noir, phrase énorme, drop.
3. **La preuve.** Après la bascule : de vraies images (globe, carte, fiches, registres) et de vrais chiffres sourcés. Le public doit sentir « c'est réel ».
4. **La boucle.** La dernière image renvoie à la première (même cadrage, même mot, même son) pour pousser à revoir. Le revisionnage et le partage pèsent plus que les « j'aime ».

## 2. Originalité : jamais deux fois la même vidéo
- Chaque vidéo change **au moins 3** de ces 6 leviers : format d'entrée, son, palette (bleu froid → vermillon, ou inverse, ou tout glace), matière principale (globe, carte 3D, archives, captures du site, terminal), voix (sombre, claire, aucune), langue.
- Ne jamais réutiliser la même phrase de bascule deux jours de suite.
- On reprend la **recette** des vidéos qui marchent (structure, rythme, place du drop), jamais leurs images ni leur montage. TikTok exclut du fil « Pour toi » les contenus repris sans apport créatif.

## 3. Direction artistique (non négociable)
Voir `da.md`. En bref : NUIT, MARINE, ACIER, GLACE, BLANC + VERMILLON seul accent ; Albert Sans + Fragment Mono ; HUD fin ; logo « Fluide 1 » à la fin seulement.

## 4. Structure type (à adapter au format)
1. **Crochet (0–2 s)** : l'entrée « tendance » ou la question. Mouvement dès la 1re image.
2. **Montée (2–12 s)** : voix calme ou texte seul, images froides, le problème (dispersé, caché, compliqué).
3. **Bascule (≈ 1,7 s)** : musique coupée, noir total, phrase mot par mot en Albert Sans 700.
4. **Drop + preuve (≈ 10–20 s)** : vermillon, coupes et glitchs tous les 4 temps, chiffres sourcés.
5. **Fin (2–4 s)** : logo, phrase finale, openfirm.ch, retour à l'image d'ouverture (boucle).

## 5. Fabrication (ce qui marche, testé)
- **Atelier** : Python, numpy, OpenCV, cairo, librosa, ffmpeg, Playwright. Pas d'accès direct à archive.org, ElevenLabs, openfirm.ch, R2, TikTok : passer par GitHub (workflows) ou par le Chrome de Louis.
- **Code** : `code/globe2.py` (globe), `code/scenes3.py` (scènes, étalonnage rouge, glitch, vertical avec `OF_VERTICAL=1`), `code/plan3.json` (plan minuté), `code/apercu.py` (images fixes sans encoder), `code/points.py` (lumières des villes), `code/image_ch_monde.py` (image de commentaire). Copie de travail : dépôt public `macrostests/openfirm-data`, branche `video`, dossiers `video/v2` et `video/v3`.
- **Archives** : `video/archives.py` (branche video) : `cherche`, `sheet`, **`entier <id> <début> <durée> <nom>`**. Vérifier la bande de contrôle et la licence dans le json. Extraits validés : x_ndad (Office Etiquette 1950, 131,0 s), x_reg1 (The Big Board, 290,5 s), x_reg2 (The Librarian 1947, 179,0 s), x_radar (Target Invisible 1945, 131,0 s), x_board (The Big Board, 59,5 s).
- **Données du globe** : `europe/villes/*.json` et `europe/carte/monde.json` (branche `europe` d'openfirm-data), liens réels `europe/video_liens.json`.
- **Voix** : connecteur ElevenLabs. `creative_list_voices` → `creative_generate_speech` (eleven_v4, 2 prises) → `creative_get_generations`. Télécharger via le Chrome de Louis (navigate sur full_res_url), puis `device_stage_files`. Environ 600 crédits par prise de 45 s ; le compte gratuit a 10 000 crédits par mois : **pas de voix tous les jours**, alterner avec des vidéos « texte + son ».
- **Mesures audio** : `silencedetect` (−38 dB, 0,3 s) pour les phrases ; librosa (énergie sous 120 Hz) pour le drop à 10 ms près ; `beat_track` pour la grille.
- **Alignement** : drop vidéo = 0,5 + fin du dernier mot de la bascule ; entrée musique = drop vidéo − drop_musique/0,85 ; glitchs tous les 4 temps.
- **Rendu** : une scène = un mp4 (nom temporaire, renommé si ffmpeg finit sans erreur), 30 i/s, H.264 crf 17 veryfast ; concat `-c copy` ; mixage `-c:v copy`.
- **Contrôles** : planche de 8 images, drop mesuré dans le fichier final, chiffres à l'écran = sources, texte hors des zones des boutons TikTok.
- **Livraison** : version « avec son » + version **sans musique** (pour poser un son tendance dans l'app), web (crf 24) et pleine qualité, copiées dans ~/Movies.

## 6. Ton et chiffres
- Chiffres vérifiés : 798 979 sociétés actives en Suisse ; 2 109 communes ; 234 pays et territoires dans GLEIF ; 33 registres nationaux ; 116,5 M d'entrées actives (donc « plus de 100 millions » au sens large) ; 128 100 liens directs mère → filiale (GLEIF niveau 2) ; faillites janvier–novembre 2026 : 15 414 contre 11 881 en 2025 (+29,7 %).
- Interdit : chiffre arrondi vers le haut sans source, « every night », « every register », nom de personne réelle, fausse heure ou fausse société dans un journal affiché.

## 7. Droits avant publication
- Musique téléchargée sans licence : à éviter dans le fichier. Mieux : publier la version sans musique et ajouter le son tendance dans TikTok (un compte entreprise est limité à la bibliothèque commerciale de TikTok, à vérifier dans l'app).
- Voix ElevenLabs du compte gratuit : usage non commercial ; Louis a choisi de ne pas s'en soucier.
- Archives : domaine public Prelinger seulement, mention « PUBLIC DOMAIN » à l'écran.

## 8. Légende
Courte, une tension, pas de lien tant que la page présentée n'est pas en ligne. Exemple validé : « Coming soon. / No hashtags needed. » 3 à 5 mots-clés dits ou écrits dans la vidéo aident la recherche TikTok.
