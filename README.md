# Explorateur latent

Explorer un modèle d'images en se déplaçant dedans, plutôt qu'en écrivant des prompts. Des idées flottent dans un espace 3D ;
le curseur les mélange selon leur distance, et l'image se redessine en direct (~65 ms). Tout tourne en local, sur un Mac Apple Silicon.

- **Espace** : cliquer pour aller quelque part, glisser pour tourner, molette pour zoomer. Les images rondes sont des hybrides.
  « Profondeur », à droite, éloigne ou rapproche le curseur ; « Vue entière » annule zoom et rotation.
- **Ce que montre l'image** est écrit dessous : le mélange sous le curseur ou une variante, et ce qui est peint par-dessus. Sur la carte,
  un fil plein relie le curseur aux idées qui comptent, un pointillé à celles qui sont peintes.
- **Idées** : la liste les modifie sans déplacer le curseur ; un clic sur leur vignette y va. Le pourcentage est leur part dans l'image :
  à 0 %, une idée peut changer sans que l'image bouge.
- **Mes cartes** : enregistre la carte sous un nom, idées et trajet compris, et rouvre les autres. cmd+S met à jour celle qui est
  ouverte. Les cartes sont des fichiers, dans `cartes/` ; « Exporter » et « Ouvrir un fichier » servent à les donner.
- **Annuler** : le bouton ou cmd+Z, pour tout, y compris un déplacement du curseur ; cmd+maj+Z rétablit.
- **Forme et matière** : l'idée choisie dans la liste peut ne donner aux mélanges que sa forme, ou que sa matière. Une chaise
  « Forme » près d'une porcelaine « Matière » devient une chaise en porcelaine.
- **Garder comme idée** : fait du mélange sous le curseur une idée à part entière, avec ses versions, à croiser à son tour.
- **Versions** : chaque idée en a une infinité ; choisir une idée dans la liste pour les voir. « Variété » règle leurs différences.
- **Évolution** : des variantes de l'image. On clique la préférée, d'autres en naissent, et ainsi de suite. « Audace » va des nuances
  aux surprises : des idées de la bibliothèque s'invitent. « Garder comme idée » pose la trouvaille sur la carte.
- **Dériver** : glisser sur l'image déplace la composition de l'idée la plus proche du curseur.
- **Peindre** : choisir une idée ou une couleur, puis peindre sur l'image. L'idée prend la place peinte et s'y fond : une chouette
  dans un champ de lavande. Une couleur est une consigne, que le modèle suit à sa façon. La peinture reste en place quand on
  déplace le curseur, et le reste de l'image change autour ; les variantes et les vidéos la gardent. Survoler « Peint par-dessus » montre où.
- **Trajet** : des points de passage sur une ligne de temps, à jouer et à recaler. Espace pour jouer.
- **Musique** : « + Musique », sous le trajet. Elle joue pendant la lecture, ses basses poussent la dérive (« Élan »), et la vidéo la
  garde. « Caler les points » les amène sur les temps, « Toute la musique » étire le trajet sur sa durée. Le fichier est copié dans
  `musiques/`, sur l'ordinateur.
- **Vidéo** : « Exporter en vidéo » crée un MP4 du trajet en 256, 512 ou 1024, avec ou sans détails HD. Les fichiers restent
  dans `films/`.
- **Bibliothèque** : 219 idées et 24 voyages, dans `donnees/idees.txt`. Pour redessiner leurs vignettes après une modification :
  `.venv/bin/python outils/bibliotheque.py`.
- **Photo** : « + Photo » en fait une idée comme une autre, qui se mélange aux textes et aux autres photos. Une
  description en anglais est proposée, à corriger si besoin ; il faut ensuite attendre une trentaine de secondes. Sa version 1 est la photo même ; les autres s'en éloignent. Elle reste dans `photos/`, sur l'ordinateur.
- **HD** : à l'arrêt, l'image est redessinée en 512. « Agrandir en HD » va jusqu'à 1536.

## Lancer

Double-cliquer sur `lancer.command`, ou `.venv/bin/python serveur.py`, puis ouvrir http://localhost:8017.

`--neural-engine` laisse le GPU libre (il faut l'export Core ML, plus bas). `outils/mesure.py` compare les deux moteurs.

## Installer

Il faut [uv](https://docs.astral.sh/uv/) et la commande `hf` de Hugging Face. Environ 9 Go.

```bash
hf download m3at/LFM2.5-350M-Tiny-Image-Exp --local-dir modele
uv venv -p 3.12 .venv && uv pip install -p .venv -e ./modele starlette uvicorn websockets pillow
```

Pour la HD et les photos, facultatives :

```bash
hf download mflux-community/flux2-klein-4b-mflux-q4 --local-dir affineur
hf download facebook/dinov2-small   # pour les photos
hf download LiquidAI/LFM2.5-VL-450M --local-dir descripteur   # pour les décrire, 900 Mo
uv venv -p 3.12 .venv-hd && uv pip install -p .venv-hd mflux
```

Pour la vidéo, il faut aussi ffmpeg, avec x264 : `brew install ffmpeg`.

L'export Core ML dépend de la version de macOS. Pour le refaire, `python -m tiny_image_gen.export modele` dans un
environnement avec `torch==2.7.1` et `numpy<2.4` : il échoue avec PyTorch 2.16.

## Comprendre et continuer

Une page interactive explique pas à pas ce qu'est l'espace latent, comment la carte 3D agit sur l'image et comment marche le
rendu HD : http://localhost:8017/explications/ une fois l'application lancée.

[Architecture](docs/ARCHITECTURE.md) · [Protocole](docs/PROTOCOLE.md) · [Décisions](docs/DECISIONS.md) · [Feuille de route](docs/FEUILLE_DE_ROUTE.md)

Le code est sous [licence MIT](LICENSE). Les modèles ont leurs propres licences : [LFM2.5-350M-Tiny-Image-Exp](https://huggingface.co/m3at/LFM2.5-350M-Tiny-Image-Exp)
(LFM Open License) et [FLUX.2 klein 4B](https://huggingface.co/mflux-community/flux2-klein-4b-mflux-q4) (Apache 2.0).
