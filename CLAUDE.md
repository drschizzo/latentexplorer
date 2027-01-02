# Explorateur latent

Tout est en français : code, commentaires, commits, documents, interface.

Avant de modifier : [architecture](docs/ARCHITECTURE.md), puis [décisions](docs/DECISIONS.md) (essais ratés et mesures, à ne pas
refaire). Messages : [protocole](docs/PROTOCOLE.md). Suite : [feuille de route](docs/FEUILLE_DE_ROUTE.md). Les tenir à jour dans le même commit.

- Tests : `node --test 'tests/*.test.mjs'` et `.venv/bin/python -m unittest discover tests`.
- Essayer dans le navigateur sur un autre port (`serveur.py --port 8018 --cartes un-dossier-temporaire`) : la carte en cours
  est enregistrée dans le navigateur par adresse, et celle du port 8017 est à l'utilisateur, comme celles du dossier `cartes/`.
- Un commit par sujet, poussé sur `main`.
- `modele/`, `affineur/`, `descripteur/`, `.venv/`, `.venv-hd/`, `films/`, `photos/`, `cartes/` et `musiques/` ne vont jamais dans le dépôt.
