"""Les vignettes de l'espace des visages.
.venv/bin/python presentation/isoles.py <dossier>"""
import json
import sys
from pathlib import Path

from PIL import Image

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent)]
import scenario as s  # noqa: E402
from latent.film import tableau  # noqa: E402
from latent.peintre import Peintre  # noqa: E402

dossier = Path(sys.argv[1]) / "isoles"
dossier.mkdir(exist_ok=True)
idees = json.load(open(s.RACINE / "donnees/bibliotheque.json"))["idees"]
noms = [i["nom"] for i in idees]

p = Peintre(s.RACINE / "modele", True)


def dessine(nom, *melange):
    e = {"idees": [{"texte": idees[k]["texte"], "graine": 1, "u": 0.8, "v": 0.8, "poids": 1} for k in dict.fromkeys(melange)], "variete": s.VARIETE, "derive": s.DERIVE}
    Image.fromarray(tableau(p.dessine(e)[0], 256)).save(dossier / f"{nom}.png")


visages = [noms.index(n) for n, _ in s.VISAGES] + [noms.index("Dragon")]
for a in range(8):
    dessine(f"v-{a}", visages[a])
    for b in range(a + 1, 8):
        if b - a in (1, 2, 6, 7):  # voisines d'un anneau à l'autre, ou sur le même
            dessine(f"v-{a}-{b}", visages[a], visages[b])
