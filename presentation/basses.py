"""Les trajets en 256, à vitesse de changement constante entre deux idées.   .venv/bin/python presentation/basses.py <dossier> [mondes…]"""
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent)]
import scenario as s  # noqa: E402
from latent.film import repartit, tableau  # noqa: E402
from latent.peintre import Peintre  # noqa: E402

dossier, mondes = Path(sys.argv[1]), sys.argv[2:] or list(s.SUITE)
peintre, textes = Peintre(s.RACINE / "modele", True), s.textes()
for monde in mondes:
    suite = [nom for nom, _ in s.SUITE[monde]] + (["Dragon"] if monde == "visages" else [])
    lieux_idees, n = s.places(monde), (len(s.SUITE[monde]) - 1) * s.MESURE

    def dessine(lieu: float) -> np.ndarray:
        w = s.parts(lieux_idees, s.curseur(monde, lieu / s.MESURE))
        idees = [{"texte": textes[i], "graine": 1, "u": 0.8, "v": 0.8, "poids": float(p)} for i, p in zip(suite, w) if p > 0.004]
        return tableau(peintre.dessine({"idees": idees, "variete": s.VARIETE, "derive": s.DERIVE})[0], 256)

    mesures = list(range(0, n + 1, 4))
    cumul, avant = [0.0], dessine(0).astype(np.int16)
    for k in mesures[1:]:
        image = dessine(k).astype(np.int16)
        cumul.append(cumul[-1] + np.abs(image - avant).mean())
        avant = image
    lieux = repartit(n + 1, [[a, a + s.MESURE, False, False] for a in range(0, n, s.MESURE)], mesures, cumul)
    np.save(dossier / f"{monde}-lieux.npy", lieux)
    np.save(dossier / f"{monde}-256.npy", np.stack([dessine(x) for x in lieux]))
    print(monde, n, round(cumul[-1]), flush=True)
