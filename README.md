# Explorateur latent

Explorer un modèle d'images en se déplaçant dedans. Tout tourne en local.

Double-cliquer sur `lancer.command`, ou `.venv/bin/python serveur.py`, puis ouvrir http://localhost:8017.

- **Espace 3D** : les idées flottent dans un volume, la carte en est une coupe qui fait face à l'écran et passe par le
  cercle jaune. Glisser tourne l'espace, la molette avance la coupe, glisser le cercle le déplace dans la coupe.
  Au clavier : flèches, page haut/bas, majuscule et flèches.
- **Mélange** : chaque point mélange les idées selon leur distance (textes lus côte à côte
  avec une attention proportionnelle à leur poids, bruits de départ interpolés).
- **Versions** : chaque idée a sa graine. Elle tire le bruit de départ et décale légèrement le texte encodé ; sans ce
  décalage, toutes les graines se ressemblent. « Variété » règle ce décalage.
- **Dérive** : glisser sur l'image déplace la composition de l'idée la plus proche ; « Force de la dérive » en règle l'ampleur.
- **Bibliothèque** : 149 idées et 16 voyages (des sujets différents qui partagent une forme), dans `idees.txt`. Après
  une modification, `.venv/bin/python bibliotheque.py` redessine les vignettes.
- **HD à l'arrêt** : quand rien ne bouge, FLUX.2 klein 4B (`affineur.py`, environnement `.venv-hd`, poids dans
  `affineur/`, licence Apache 2.0) redessine l'image en 512×512. Sans ces deux dossiers, l'app marche sans HD.
- `--neural-engine` utilise l'export Core ML (sur M1 Max : 80 ms par image contre 70 ms sur GPU, mais plus rapide si une autre app occupe le GPU).
- `mesure.py` compare les deux.

L'export Core ML dépend de la version de macOS. Pour le refaire, `python -m tiny_image_gen.export modele`
dans un environnement avec `torch==2.7.1` et `numpy<2.4` : il échoue avec PyTorch 2.16.

Modèle : [m3at/LFM2.5-350M-Tiny-Image-Exp](https://huggingface.co/m3at/LFM2.5-350M-Tiny-Image-Exp),
licence LFM Open License v1.0 (voir `modele/LICENSE`, usage commercial restreint).
