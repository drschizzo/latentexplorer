"""Mesure comment une couleur s'écrit dans l'espace latent, pour peindre des couleurs sur l'image. À refaire si le petit modèle change.

On dessine des idées de la bibliothèque, puis on cherche la fonction la plus simple (linéaire) qui va de la couleur moyenne d'un
carreau de 16 × 16 pixels à sa valeur latente. Elle ne sait rien des détails, et c'est ce qu'on veut. Écrit donnees/couleurs.json.
"""

import json
import sys
from pathlib import Path

import torch
import torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from latent import passe  # noqa: E402
from latent.chemins import COULEURS, DONNEES, MODELE  # noqa: E402
from latent.peintre import Peintre  # noqa: E402

p = Peintre(MODELE, True)
couleurs, latents = [], []
with torch.no_grad():
    for n, idee in enumerate(json.loads((DONNEES / "bibliotheque.json").read_text())["idees"]):
        scene = {"idees": [{"texte": idee["texte"], "graine": 1 + n % 5, "u": 0.8, "v": 0.8, "poids": 1}], "variete": 0.3, "derive": 0.2}
        texte, z, _ = p.melange(scene)
        latent = passe.dessine(p.g.model, z.to(p.g.device, p.g.dtype), texte, p.g.sampling["levels"])
        image = p.g.decoder(latent.to(p.g.dtype)).float().clamp(-1, 1)
        couleurs.append(F.avg_pool2d(image, 16)[0].flatten(1).T.cpu())
        latents.append(latent[0].float().flatten(1).T.cpu())
x = torch.cat([torch.cat(couleurs), torch.ones(256 * len(couleurs), 1)], 1)
table = torch.linalg.lstsq(x, torch.cat(latents)).solution  # 4 × 128 : rouge, vert, bleu (de -1 à 1), et une constante
COULEURS.write_text(json.dumps([[round(v, 4) for v in ligne] for ligne in table.tolist()]))

# Vérification : des aplats, une fois redessinés, doivent avoir leur couleur.
with torch.no_grad():
    for nom, c in {"rouge": (1, -1, -1), "vert": (-1, 0.5, -1), "bleu": (-1, -1, 1), "blanc": (1, 1, 1), "noir": (-1, -1, -1)}.items():
        plat = (torch.tensor([*c, 1.0]) @ table).view(1, 128, 1, 1).expand(1, 128, 16, 16)
        rendu = p.g.decoder(plat.contiguous().to(p.g.device, p.g.dtype)).float().clamp(-1, 1).mean((0, 2, 3)).tolist()
        print(nom, "voulu", c, "obtenu", [round(v, 2) for v in rendu])
