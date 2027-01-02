"""Où se trouvent les choses. Rien d'autre dans le code n'écrit de chemin."""

from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
PAGE = RACINE / "page"
DONNEES = RACINE / "donnees"
COULEURS = DONNEES / "couleurs.json"  # mesuré par outils/couleurs.py
FILMS = RACINE / "films"  # les vidéos exportées, hors du dépôt
PHOTOS = RACINE / "photos"  # les photos ajoutées et ce qu'on en a appris, hors du dépôt
MUSIQUES = RACINE / "musiques"  # celles des trajets, hors du dépôt
CARTES = RACINE / "cartes"  # les cartes enregistrées, hors du dépôt
# Hors du dépôt : voir « Installer » dans README.md.
MODELE = RACINE / "modele"
AFFINEUR = RACINE / "affineur"
DESCRIPTEUR = RACINE / "descripteur"
PYTHON_HD = RACINE / ".venv-hd/bin/python"
