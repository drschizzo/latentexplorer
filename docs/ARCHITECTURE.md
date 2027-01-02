# Architecture

Deux processus Python et une page web, tout en local.

```
navigateur (page/)  ── WebSocket ──  serveur (latent/)  ── tubes ──  rendu HD (latent/affineur_mlx.py)
 état, géométrie,                     petit modèle,                   FLUX.2 klein, MLX,
 mélange, trajets                     ~65 ms par image                environnement .venv-hd
```

**Qui sait quoi.** La page connaît l'espace : les idées, leurs positions, les trajets. Elle calcule la part de chaque idée
et n'envoie que ça. Le serveur ne sait que dessiner : un mélange de textes, de graines et de parts donne une image. Ajouter
une façon de se déplacer ne touche donc pas le serveur ; changer de modèle ne touche pas la page.

## Le serveur, `latent/`

| Fichier | Rôle |
| --- | --- |
| `chemins.py` | Tous les chemins du projet. |
| `peintre.py` | `Peintre.dessine(scène, côté)` : mélange les textes encodés et les bruits, appelle le modèle. |
| `passe.py` | Un passage dans le modèle, avec des parts réglées couche par couche : forme d'un côté, matière de l'autre. |
| `photos.py` | Apprend une photo, le texte encodé qui la fait redessiner, et y ramène l'image quand on est près. Un fichier par photo dans `photos/`. |
| `descripteur.py` | Propose la description d'une photo, avec un petit modèle de vision. Chargé à la première demande. |
| `session.py` | Une page connectée : reçoit les demandes, choisit l'ordre, répond. |
| `affineur.py` | Lance le processus HD et lui parle. |
| `affineur_mlx.py` | Le processus HD. N'importe rien du reste : il tourne dans un autre environnement. |
| `recalage.py` | Superpose l'image HD à l'original, que le grand modèle décale un peu. |
| `film.py` | L'export d'un trajet en vidéo, par ffmpeg. Un seul à la fois ; il continue si la page se recharge. |
| `musiques.py` | Les musiques des trajets, dans `musiques/`, nommées par l'empreinte de leur contenu. |
| `cartes.py` | Les cartes enregistrées : un fichier JSON par carte, dans `cartes/`. Ne regarde pas ce qu'elles contiennent. |
| `origine.py` | Reconnaît notre page : un autre site ne doit ni se connecter, ni écrire. |
| `application.py` | Les adresses : la page, `/donnees`, `/films`, `/photos`, `/cartes`, `/musiques`, `/ws`. |

`serveur.py`, à la racine, ne fait que lire les options et lancer l'application.

Un seul fil utilise le modèle. Priorités : l'image en direct (seule la dernière demande compte), puis les vignettes après
0,25 s de calme, puis la HD. Une nouvelle image en direct interrompt la HD. Un export en
vidéo s'intercale entre ces demandes, sans les bloquer ; l'apprentissage d'une photo aussi, un pas à la fois.

**Une photo est un texte encodé.** L'idée garde sa description dans `texte` et porte en plus `photo`, un identifiant. Le
processus HD encode l'image (il a l'encodeur de FLUX.2), `photos.py` apprend, puis `Peintre.lit` rend l'un ou l'autre : le
reste du mélange ne fait pas la différence. Quand sa part est grande, `photos.dessine` ramène aussi l'image vers la photo. Si le fichier manque, ou avec le Neural Engine, la description sert de texte.

## La page, `page/js/`

Des modules ES sans étape de construction. `principal.js` les charge.

| Module | Rôle |
| --- | --- |
| `espace.js` | Calculs : parts, voisinages, rotations, dispositions. **Pur**, testé. |
| `melange.js` | Calculs : de quoi une idée est faite, et les idées simples d'un mélange. **Pur**, testé. |
| `rythme.js` | Calculs : les temps et les basses d'une musique. **Pur**, testé. |
| `evolution.js` | Calculs : les variantes d'un mélange. **Pur**, testé. |
| `pinceau.js` | Calculs : ce qu'un coup de pinceau change. **Pur**, testé. |
| `chemin.js` | Calculs : un trajet et ses temps. **Pur**, testé. |
| `etat.js` | L'état, son enregistrement, la conversion des anciens formats, les annonces. |
| `serveur.js` | La connexion. |
| `vignettes.js` | Le cache des petites images et leurs demandes groupées. |
| `curseur.js` | Déplacer le curseur, tourner la vue, tout arrêter. |
| `historique.js` | Annuler et rétablir. Appeler `memorise(nom)` juste avant toute modification de `e` voulue par l'utilisateur. |
| `carte.js` | L'espace à l'écran et ses gestes. |
| `image.js` | L'image en direct, la dérive, la HD à l'arrêt. |
| `source.js` | Sous l'image, ce qu'elle montre : le mélange du curseur ou une variante, et ce qu'on a peint. |
| `versions.js` | La planche des versions, et les onglets du bas. |
| `portee.js` | L'onglet « Évolution ». |
| `montage.js` | L'éditeur de trajets. |
| `musique.js` | La musique du trajet : la charger, la jouer, donner l'heure à `montage.js`. |
| `film.js` | La fenêtre d'export en vidéo. |
| `peinture.js` | Peindre sur l'image : la palette et le geste. |
| `photo.js` | La fenêtre d'ajout d'une photo. |
| `cartes.js` | Les cartes enregistrées sous un nom : la fenêtre « Mes cartes », l'export, l'import. |
| `idees.js`, `bibliotheque.js` | La liste des idées, la bibliothèque. |
| `visionneuse.js` | La très haute résolution. |

**L'état.** `e` (dans `etat.js`) est ce qui s'enregistre ; `passager`, ce qui ne dure pas. On modifie puis on annonce :

| Annonce | Quand |
| --- | --- |
| `point` | le curseur bouge |
| `vue` | l'espace tourne ou zoome ; aucune image ne change |
| `peinture` | ce qu'on a peint change : l'image en direct et ce qui la décrit, pas les vignettes |
| `evolution` | les variantes changent, ou l'image passe d'une variante au curseur |
| `monde` | une image change quelque part : texte, graine, dérive, position, réglage |
| `idees` | la liste des idées change (sous-entend `monde`) |
| `choix` | une autre idée est choisie pour ses versions |
| `trajet`, `lecture`, `onglet` | le trajet change, démarre ou s'arrête ; l'onglet du bas change |

Un module ne modifie pas l'affichage d'un autre : il annonce.

**Un mélange gardé** est une idée avec `parents` : des idées simples et leur `poids`, toujours à plat, même gardées d'un mélange de
mélanges. Son `texte` n'est qu'un nom. Le serveur n'en sait rien : `melange.js` le remplace par ses parents avant chaque demande.

**Forme et matière.** Le `role` d'une idée devient un `effet`, deux facteurs qui multiplient sa part : l'un dans les trois premières
couches d'attention du modèle, l'autre dans les trois dernières. `passe.py` refait pour cela le `forward` du modèle, qui n'accepte
qu'un masque pour toutes les couches ; `tests/test_peintre.py` vérifie que les deux calculent la même chose.

**La peinture** est une grille de 16 × 16, celle du modèle. Chaque idée garde sa `zone`, si bien qu'annuler, retirer l'idée ou enregistrer
la carte marche sans rien de plus ; les couleurs sont dans `e.couleurs`. `scenePeinte` l'envoie avec l'image en direct, `film` avec la
vidéo ; `scene`, pour les vignettes, l'ignore. Au serveur, une zone donne un masque d'attention par endroit (`parts`, dans
`peintre.py`), et une couleur s'ajoute au bruit de départ (`teinte`), convertie par `donnees/couleurs.json`.

**Ce que montre l'image**, c'est `sceneVivante()` : le mélange sous le curseur, avec sa peinture, ou la variante choisie dans l'onglet
« Évolution » (`essai()`), elle aussi avec la peinture. `legende()` le dit en mots, `partsIci()` en parts. Une variante ne dépend pas de la
carte : tout geste qui change une idée met donc `passager.essai` à faux avant d'annoncer, sinon l'image ne réagirait pas. Une variante est une recette, comme un mélange gardé.

**La musique** appartient au trajet (`trajet.musique`). La page l'analyse à chaque chargement, le serveur ne fait que garder le fichier
et le joindre à la vidéo. Pendant la lecture, c'est l'horloge du son qui fait avancer le trajet. `pouls(écoute, élan, t)` ne dépend que
de l'instant : la lecture et la vidéo montrent donc le même mouvement.

**Les vignettes.** Une vignette est gardée sous sa *scène*, la description exacte envoyée au serveur. Un module appelle
`veut(nom, scènes)` avec tout ce qu'il montre, et `montre(élément, scène)` pour l'afficher. Le cache ne demande que ce qui
manque ; l'ancienne image reste visible jusqu'à l'arrivée de la nouvelle.

**L'enregistrement.** `localStorage`, clé `explorateur-latent`. Tout changement de format passe par `migre()` et un test.
L'adresse compte : `localhost` et `127.0.0.1`, ou deux ports, ont chacun leur carte en cours.
`CLES_CARTE` (`etat.js`) est la liste de ce qui appartient à une carte : les cartes enregistrées, « Carte précédente » et l'annulation
s'en servent. Ce qui s'y ajoute les suit donc partout. Une carte relue d'un fichier passe aussi par `migre()`.

## Ajouter une fonctionnalité

1. Les calculs dans un module pur, avec ses tests.
2. Un module d'affichage, chargé par `principal.js`, qui écoute et annonce.
3. Si l'état s'enrichit : une valeur par défaut dans `migre()`.
4. Un message de plus : `session.py` et [PROTOCOLE.md](PROTOCOLE.md).
5. Un choix qui a coûté une mesure ou un essai raté : [DECISIONS.md](DECISIONS.md).

## Les explications, `page/explications/`

Une page autonome, sans réseau ni modèle : `index.html` (le texte), `figures.js` (les figures, qui calculent avec le vrai
code de `js/`), `essais.js` (ce que les figures et les images ont en commun : zones peintes, lignée, musique d'essai ; **pur**) et `images/`, produites par `outils/explications.py`. `essais.js` est lu par l'outil avec Node : le changer, ou
changer `pinceau.js`, `evolution.js`, `melange.js` ou `rythme.js`, demande de relancer `outils/explications.py creation`. La section « Dans le modèle »
montre l'attention mesurée (`images/attention.json`) : si `passe.py` ou les biais de `peintre.py` changent, relancer `outils/explications.py attention`,
et relire les biais écrits dans `figures.js`. Si `PENTE` ou le mélange change, refaire les
images et relire les chiffres du texte.

Les termes techniques y restent en anglais quand c'est l'usage : token, prompt, seed, step, embedding, padding, softmax,
keyframe. Un exemple doit montrer l'effet dont il parle : regarder chaque image produite avant de la garder.
