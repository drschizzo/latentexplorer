"""Un passage dans le petit modèle, en réglant ce que chaque couche lit de chaque texte.

Le modèle a six couches d'attention par passage. Les trois premières placent les formes, les trois dernières les couvrent de
matière : donner des parts différentes aux deux moitiés met la matière d'une idée sur la forme d'une autre.
Un masque peut aussi différer d'un endroit de l'image à l'autre : c'est le pinceau.

Le `forward` du modèle n'accepte qu'un masque pour toutes les couches ; celui-ci refait le même calcul avec un masque par couche.
"""

from typing import NamedTuple

import torch
from tiny_image_gen.model import DIM, GRID, TinyImageModel, norm

COUCHES = 6  # d'attention
FORME = 3  # combien, au début, placent les formes


class Texte(NamedTuple):
    k: torch.Tensor  # [1, couches, têtes, jetons, dimension]
    v: torch.Tensor
    masques: list[torch.Tensor]  # un par couche, ajouté aux scores d'attention : [1, 1, 1 ou 2 × image, jetons + image]


def passe(reseau: TinyImageModel, z: torch.Tensor, t: float, texte: Texte) -> torch.Tensor:
    """La vitesse que le réseau prédit, comme `reseau(z, t, texte)`."""
    x, temps = reseau.embed_image(z, z.new_full((1,), t, dtype=torch.float32))
    modulation = reseau.modulation(temps).unflatten(-1, (6, DIM))
    lus = zip(texte.k.unbind(1), texte.v.unbind(1), texte.masques, strict=True)
    for couche, matrices in zip(reseau.image, reseau.matrices, strict=True):
        k, v, masque = next(lus) if couche.kind == "a" else (None, None, None)
        x = couche(x, matrices, modulation, (reseau.cos, reseau.sin), (k, v), masque)
    return reseau.head(norm(x, reseau.out_norm)).float().transpose(1, 2).unflatten(2, (GRID, GRID))


def dessine(modele, z: torch.Tensor, texte: Texte, niveaux: list[float], rappels: list[tuple] = ()) -> torch.Tensor:
    """Du bruit à l'image, encore dans l'espace latent. Chaque passage devine l'image ; `rappels`, des (force, photo), la ramènent
    vers des photos."""
    for t, suivant in zip(niveaux, niveaux[1:]):
        vitesse = passe(modele.at(t), z, t, texte)
        image, bruit = z - t * vitesse, z + (1 - t) * vitesse
        for f, photo in rappels:
            image = image + f * (photo - image)
        z = ((1 - suivant) * image + suivant * bruit).to(z.dtype)
    return z
