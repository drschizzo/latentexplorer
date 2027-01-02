"""Le scénario du film : la mesure, les mondes traversés, et le chemin du curseur. Lu par l'image et par le son."""
import json
import math
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent.parent
IPS, TEMPS = 60, 30  # 120 à la noire : un temps dure 30 images
MESURE = 4 * TEMPS

# Mesures : début de chaque partie.
PLEIN, ESPACE, MONDES, APPLI, FINAL, TITRE, FIN = 0, 2, 6, 16, 19, 25, 27

# (nom français de la bibliothèque, nom à l'écran). Chaque étape dure une mesure.
VISAGES = [("Tigre", "Tiger"), ("Samouraï", "Samurai"), ("Pharaon", "Pharaoh"), ("Visage de fleurs", "Flowers"),
           ("Androïde", "Android"), ("Crâne de cristal", "Crystal skull"), ("Lion mécanique", "Clockwork lion")]
SUITE = {
    "visages": VISAGES,
    "vehicules": [("Voiture années 50", "1950s car"), ("Sous-marin jaune", "Yellow submarine"), ("Carrosse", "Royal carriage"), ("Locomotive", "Steam engine")],
    "maisons": [("Maison champignon", "Mushroom house"), ("Pagode", "Pagoda"), ("Igloo", "Igloo")],
    "robes": [("Robe de pétales", "Petal dress"), ("Robe armure", "Gold armor"), ("Robe de plumes", "Feather dress")],
    "cosmos": [("Œil", "Eye"), ("Nébuleuse", "Nebula"), ("Trou noir", "Black hole"), ("Vitrail", "Rose window")],
}
ORDRE = ["vehicules", "maisons", "robes", "cosmos"]
VARIETE, DERIVE = 0.4, 0.2


def textes() -> dict[str, str]:
    return {i["nom"]: i["texte"] for i in json.load(open(RACINE / "donnees/bibliotheque.json"))["idees"]}


def places(monde: str) -> np.ndarray:
    """Les visages sont rangés comme dans l'application (`disposition`, espace.js) : deux anneaux, parcourus en zigzag.
    Le huitième emplacement est celui du dragon. Les autres mondes vont en ligne droite d'une idée à l'autre."""
    n = len(SUITE[monde])
    if monde != "visages":
        return np.array([[0.6 * k, 0, 0] for k in range(n)])
    lieux = []
    for k in range(8):
        a = (k // 2 + (0.5 if k % 2 else 0)) / 4 * 2 * math.pi - math.pi / 2
        lieux.append([0.42 * math.cos(a), 0.42 * math.sin(a), 0.28 if k % 2 else -0.28])
    return np.array(lieux)


def parts(lieux: np.ndarray, point: np.ndarray) -> np.ndarray:
    """Comme `poids`, espace.js."""
    w = (((lieux - point) ** 2).sum(1) + 1e-5) ** -2.0
    return w / w.sum()


def curseur(monde: str, t: float) -> np.ndarray:
    """La position au temps t, en étapes. Une courbe douce pour les visages, une droite ailleurs."""
    p = places(monde)
    n = len(SUITE[monde]) - 1
    t = min(max(t, 0), n)
    k = min(int(t), n - 1)
    x = t - k
    if monde != "visages":
        return p[k] + x * (p[k + 1] - p[k])
    m = [(p[k + 1] - p[max(k - 1, 0)]) / 2, (p[min(k + 2, n)] - p[k]) / 2]
    return ((2 * x**3 - 3 * x**2 + 1) * p[k] + (x**3 - 2 * x**2 + x) * 0.6 * m[0]
            + (-2 * x**3 + 3 * x**2) * p[k + 1] + (x**3 - x**2) * 0.6 * m[1])



# Le final : une idée qu'on tape, puis un mur de métamorphoses. Cinq colonnes de sept ; celle du milieu de tout est le départ.
TAPE = ("Chouette", "Samouraï")
COLONNES, RANGEES = 5, 7
MUR = [
    ("Gâteau", "Géode"), ("Baleine", "Montgolfière"), ("Dragon", "Dahlia"), ("Voiture années 50", "Scarabée"), ("Bonsaï", "Nébuleuse"),
    ("Libellule", "Vitrail"), ("Robot de laiton", "Renard"), ("Œil", "Terre"), ("Cerf", "Cerisier"), ("Pharaon", "Dragon"),
    ("Astronaute", "Pieuvre"), ("Lion mécanique", "Tournesol"), ("Village flottant", "Baleine"), ("Paon", "Phénix"), ("Théière fleurie", "Méduse"),
    ("Montgolfière", "Dahlia"), ("Papillon", "Vitrail"), None, ("Crâne de cristal", "Dahlia"), ("Chouette", "Galaxie spirale"),
    ("Serpent de jade", "Agate"), ("Pieuvre", "Clown triste"), ("Méduse", "Lustre"), ("Masque vénitien", "Paon"), ("Cactus", "Boule à facettes"),
    ("Samouraï", "Dragon"), ("Boule à neige", "Galaxie spirale"), ("Renard", "Phénix"), ("Poisson de verre", "Papillon"), ("Tigre", "Portrait pointilliste"),
    ("Colibri", "Phénix"), ("Éléphant origami", "Golem de mousse"), ("Caméléon", "Kaléidoscope"), ("Coquille d'escargot", "Escalier en spirale"), ("Montgolfière", "Méduse"),
]
