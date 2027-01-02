# La vidéo de présentation

54 s, 1080 × 1350, 60 images par seconde, pour X. Une image plein cadre est un point de l'espace des idées ; on recule, on y voyage,
on traverse quatre mondes, on voit la vraie application, puis on tape une idée et le recul découvre un mur de métamorphoses, sans bord.

`T` est un dossier de travail hors du dépôt (environ 7 Go). `.venv/bin/python` pour ce qui dessine, un Python avec `opencv`,
`scipy` et `pillow` pour le reste.

1. `basses.py T` : les trajets en 256 (2 min).
2. `isoles.py T` : les vignettes de l'espace des visages.
3. `mur.py T` : la chouette du final et les 34 métamorphoses du mur, en 256 (3 min).
4. `hd.py T 512`, puis `hd.py T 1024 visages:270 cosmos tape` et `hd.py T 512 mur00 mur01 …` (sans `mur17`, la place de la
   chouette) : les images clés (50 min). Le 1024 ne sert qu'au plein cadre. Ensuite, `image.py T prepare`.
5. `node capture.mjs T` : l'application filmée en direct, machine libre. Refusée au-dessus de 70 ms par image. Port 8018, profil
   Chrome à part : les cartes de l'utilisateur ne sont pas touchées.
6. `son.py T/son.wav` : la musique, avec les instruments de Logic et GarageBand.
7. `image.py T ../films/latent-explorer-x.mp4` : le film. Avec une sortie `.jpg` et des secondes, une planche d'instants.

Les mesures, les mondes et les noms affichés sont dans `scenario.py`, lu par l'image et par le son. Texte du post : `POST.md`.

Ce qui est vrai à l'écran : chaque image vient du modèle, aux parts calculées comme dans l'application ; la séquence de l'application
n'est pas accélérée. Les autres plans sont affinés en HD hors ligne. Le champ « Type anything. » est une mise en scène, il montre le
début de la vraie phrase de l'idée.

Essai écarté : finir sur la grille des 23 871 croisements des idées fournies. À 5 pixels par image, ce n'est que du bruit, les belles
images disparaissent, et compter des paires dit le contraire du projet, où l'on tape ce qu'on veut.
