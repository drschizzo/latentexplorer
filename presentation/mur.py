"""Le final en 256 : l'idée qu'on tape, et les métamorphoses du mur, à vitesse de changement constante.
.venv/bin/python presentation/mur.py <dossier>"""
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent)]
import scenario as s  # noqa: E402
from latent.film import tableau  # noqa: E402
from latent.peintre import Peintre  # noqa: E402

dossier, peintre, textes = Path(sys.argv[1]), Peintre(s.RACINE / "modele", True), s.textes()


def trajet(nom, a, b, debut, fin, n):
    """De la part `debut` à la part `fin` de b, en n images."""
    if (dossier / f"{nom}-256.npy").exists():
        return

    def dessine(w):
        idees = [{"texte": textes[i], "graine": 1, "u": 0.8, "v": 0.8, "poids": float(p)} for i, p in ((a, 1 - w), (b, w)) if p > 0.004]
        return tableau(peintre.dessine({"idees": idees, "variete": s.VARIETE, "derive": s.DERIVE})[0], 256)

    w = np.linspace(debut, fin, 21)
    l = [dessine(x).astype(np.int16) for x in w]
    c = np.cumsum([0] + [np.abs(y - x).mean() + 0.01 for x, y in zip(l, l[1:])])
    np.save(dossier / f"{nom}-256.npy", np.stack([dessine(x) for x in np.interp(np.linspace(0, c[-1], n), c, w)]))


trajet("tape", *s.TAPE, 0.0, 0.5, 91)
for k, paire in enumerate(s.MUR):
    if paire:
        trajet(f"mur{k:02d}", *paire, 0.1, 0.9, 49)
        print(k, flush=True)
