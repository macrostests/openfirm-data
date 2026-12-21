# Veille quotidienne et apprentissage (comment « manger » du contenu)

## 1. Où regarder (gratuit)
- **TikTok Creative Center** (ads.tiktok.com/business/creativecenter), section Trends : hashtags, sons, créateurs et vidéos en tendance, filtrables par pays et par période. Gratuit et public ; un compte TikTok Business gratuit débloque plus de détails. Regarder Suisse si le pays est proposé, sinon France, Allemagne, Italie.
- Le fil « Pour toi » d'un compte de veille (abonné à data, finance, true crime, OSINT, tech) : noter les 5 vidéos du jour qui retiennent le plus.
- Les commentaires des vidéos OpenFirm : questions = idées de vidéos.

## 2. Récupérer une vidéo de référence (pour l'analyser, pas pour la reposter)
- Le plus simple : Louis l'enregistre depuis l'app (bouton Partager → Enregistrer) et la dépose dans la conversation.
- Sinon `yt-dlp <lien>` (outil libre) sur un ordinateur qui accède à TikTok. L'atelier n'a pas accès à TikTok.

## 3. Analyser
`python scripts/analyse_reference.py video.mp4 dossier` produit :
- `recette.md` : durée, nombre de coupes, durée moyenne d'un plan, 1re coupe, mouvement dans la 1re seconde, tempo, coupes posées sur les temps, place du drop, silences ;
- `crochet.jpg` (0 ; 0,5 ; 1 ; 2 ; 3 s) et `planche.jpg` (12 images).
On note dans le journal la **recette** (crochet, rythme, place du drop, durée, texte à l'écran, boucle). On ne reprend jamais les images ni la voix.

Repère mesuré sur notre « Not for us » vertical : 48,5 s, 11 coupes, un plan dure 4 s en moyenne, 1re coupe à 3,4 s, 1re seconde presque fixe. Conclusion : trop lent pour TikTok au début ; les prochaines vidéos doivent couper avant 1,5 s et bouger dès la 1re image.

## 4. Apprendre de nos propres vidéos
Après 48 h, relever dans les statistiques TikTok de chaque vidéo : vues, durée moyenne regardée, % regardé en entier, partages, enregistrements, abonnés gagnés, source du trafic (Pour toi, profil, recherche). Les noter dans `journal.md`.
- Ce qui compte d'abord : % regardé en entier et durée moyenne, puis partages et enregistrements. Les « j'aime » comptent peu.
- Chaque semaine : classer les formats par vues médianes et par % regardé en entier ; garder les 3 meilleurs, varier le reste.
- Si une vidéo est marquée « non éligible au fil Pour toi » dans ses statistiques, noter la raison et ne pas refaire ce qui l'a causée.
