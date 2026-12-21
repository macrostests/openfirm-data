# Direction artistique OpenFirm (vidéos)

Référence : « OpenFirm World – not for us » (20.12.2026). Louis : « c'est PARFAIT. Garde la DA pour les prochaines vidéos. »
Images clés : `assets/images/horizontal_*.jpg` et `vertical_*.jpg`.

## Logo (le seul bon)
- **Logo « Fluide 1 »** : un anneau avec des nœuds, trois liens courbes qui partent d'un point **vermillon** en haut à droite, puis le mot « OpenFirm » en grotesque grasse.
- Fichiers : `assets/logos/logo-fond-clair.svg|png` (encre #082E43), `logo-fond-sombre.svg|png` (glace #DCEAF2), `embleme-blanc.svg` + `embleme-blanc-2048.png` (emblème seul), `icone-app.svg` + `icone-app-1024.png` (carré marine arrondi, pour photo de profil), `logo-video-blanc.png` (version utilisée dans les vidéos).
- Interdit : les anciens essais « of » surligné ou « Of » à empattements. Ce ne sont pas nos logos.
- Le logo apparaît à la fin (centré, 0,8 s de montée), jamais en filigrane pendant la vidéo.

## Couleurs
| Nom | Hex | Rôle |
|---|---|---|
| NUIT | #03131C | fond, noirs |
| MARINE | #082E43 | fond secondaire, encre du logo |
| ACIER | #5F7E91 | halos, texte secondaire |
| GLACE | #C9DFEA | lumières froides, HUD |
| BLANC | #F3F7FA | texte principal |
| VERMILLON | #FF4F31 | accent unique : bascule, alertes, point du logo |

Partie « sombre » : étalonnage par luminance de toute l'image. Noirs presque purs, tons moyens vermillon ×0,85, hautes lumières blanc chaud, coupure à 55 % de luminance.

## Typographie
- Albert Sans 300 (phrases), 500 et 700 (gros titres, bascule). Fragment Mono (HUD, terminal, sources, journaux).
- Fichiers : `assets/polices/` (licence OFL, libres d'usage).
- Phrases : mots qui montent un à un (fondu 0,28 s, +22 px) au rythme de la voix, en bas à gauche.
- En vertical : texte entre 15 % et 75 % de la hauteur (les boutons TikTok couvrent le bas et la droite).

## Habillage (HUD)
Coins fins GLACE, « OPENFIRM // WORLD » en haut à gauche, coordonnées LON / LAT / ALT réelles en haut à droite, ligne mono en bas avec la **source** du chiffre affiché.

## Matières
- **Globe maison** (`code/globe2.py`) : lumières tirées des vraies villes récoltées, terres en trame de points, caméra lente et amortie, balayage, convergence, arcs mère-filiale GLEIF à tête vermillon.
- **Carte 3D** (`assets/carte3d/index.html` + JSON) : à filmer pour des plans « produit ».
- **Archives** : films Prelinger marqués domaine public seulement, image entière, gris bleuté, grain, lignes, bandeau « ARCHIVE · titre · année · PUBLIC DOMAIN · REC ».
- **Captures du site** openfirm.ch (fiches, carte réseau) : vraies pages, filmées, pas de maquette.

## Son
- Voix ElevenLabs eleven_v4 avec balises de jeu. Sombre : « Obsidian » (QjEdRoRdZC2i3ncmFpNy). Claire : « David – Deep, Cinematic, Documentary ».
- Musique ralentie 0,85 (plus grave), passe-bas avant le drop, coupée net pendant la phrase de bascule, drop à la frame près après le dernier mot.

## Ce qui ne change jamais
- Chiffres vrais et sourcés seulement (voir `prompt-complet.md`, partie « Ton et chiffres »).
- Pas de nom de personne réelle à l'écran. Pas de rouge suisse, pas de croix.
- Une seule couleur vive : le vermillon.
