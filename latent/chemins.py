"""Où se trouvent les choses. Rien d'autre dans le code n'écrit de chemin."""

from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
PAGE = RACINE / "page"
DONNEES = RACINE / "donnees"
FILMS = RACINE / "films"  # les vidéos exportées, hors du dépôt
# Hors du dépôt : voir « Installer » dans README.md.
MODELE = RACINE / "modele"
AFFINEUR = RACINE / "affineur"
PYTHON_HD = RACINE / ".venv-hd/bin/python"
