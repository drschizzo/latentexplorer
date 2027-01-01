"""Une photo comme idée : on cherche le texte encodé qui la fait redessiner par le petit modèle.

On part du texte encodé de sa description, et on n'a le droit de s'en écarter que d'un peu. C'est ce qui permet de la
mélanger ensuite comme un texte : apprise librement, elle est plus fidèle, mais ne donne plus d'hybrides.
"""

import hashlib
import math
import re
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from safetensors.torch import load_file, save_file
from tiny_image_gen.model import TextKV

from .chemins import PHOTOS

COTE = 256
LATENT = (1, 128, 16, 16)
PAS = 100
TAUX = 0.04  # en écarts-types du texte encodé
ANCRE = 4.0  # le prix de l'écart à la description ; plus bas, plus fidèle mais moins mélangeable


def identifiant(pixels: bytes, texte: str) -> str:
    """La même photo avec la même description n'est apprise qu'une fois."""
    return hashlib.sha256(pixels + texte.encode()).hexdigest()[:16]


def fichier(photo: str, suffixe: str, dossier: Path | None = None) -> Path:
    if not re.fullmatch(r"[0-9a-f]{16}", photo):  # il vient de la page, et devient un chemin
        raise ValueError("photo inconnue")
    return (dossier or PHOTOS) / f"{photo}{suffixe}"


def apprise(photo: str) -> bool:
    return fichier(photo, ".safetensors").exists()


def charge(photo: str, appareil, precision) -> TextKV | None:
    """Rien si le fichier a disparu : la description prend alors le relais."""
    if not apprise(photo):
        return None
    t = {n: x.to(appareil, precision) for n, x in load_file(fichier(photo, ".safetensors")).items()}
    return TextKV(t["k"], t["v"], torch.ones(1, t["k"].shape[3], dtype=torch.bool, device=appareil))


class Apprentissage:
    """Un pas à la fois, pour que l'image en direct puisse s'intercaler. À n'utiliser que dans le fil du modèle."""

    def __init__(self, generateur, jetons: list[int], latent: bytes):
        self.g, self.fait = generateur, 0
        appareil = generateur.device
        self.cible = torch.from_numpy(np.frombuffer(latent, np.float32).reshape(LATENT).copy()).to(appareil)
        ids = torch.tensor([jetons], device=appareil)
        with torch.no_grad():
            texte = generateur.model.encode_text(ids, torch.ones_like(ids, dtype=torch.bool))
        self.depart = [x.float() for x in (texte.k, texte.v)]
        self.echelles = [x.std() for x in self.depart]
        self.ecarts = [torch.nn.Parameter(torch.zeros_like(x)) for x in self.depart]
        self.masque = torch.ones(1, len(jetons), dtype=torch.bool, device=appareil)
        self.adam = torch.optim.Adam(self.ecarts, lr=TAUX, betas=(0.9, 0.95))

    def texte(self) -> list[torch.Tensor]:
        return [x + e * p for x, e, p in zip(self.depart, self.echelles, self.ecarts)]

    def pas(self) -> float:
        """La part faite, de 0 à 1."""
        i = self.fait
        for groupe in self.adam.param_groups:
            groupe["lr"] = TAUX * min(1, (i + 1) / 10) * (0.55 + 0.45 * math.cos(math.pi * i / PAS))
        k, v = (x.to(self.g.dtype) for x in self.texte())
        # Un bruit différent à chaque pas : c'est le texte qui doit porter la photo, pas un bruit particulier.
        z = torch.randn(LATENT, generator=torch.Generator().manual_seed(10000 + i)).to(self.cible.device)
        niveaux, perte = self.g.sampling["levels"], 0.0
        for n, (t, suivant) in enumerate(zip(niveaux, niveaux[1:])):
            vitesse = self.g.model.at(t)(z, z.new_full((1,), t), TextKV(k, v, self.masque))
            # Ce que chaque passage devine compte aussi, mais moins que l'image finale.
            perte = perte + (1.0 if n == len(niveaux) - 2 else 0.3) * F.mse_loss(z - t * vitesse, self.cible)
            z = z + (suivant - t) * vitesse
        perte = perte + ANCRE * sum(p.square().mean() for p in self.ecarts)
        self.adam.zero_grad()
        perte.backward()
        torch.nn.utils.clip_grad_norm_(self.ecarts, 1.0, error_if_nonfinite=True)
        self.adam.step()
        self.fait += 1
        return self.fait / PAS

    def enregistre(self, photo: str, pixels: bytes) -> None:
        k, v = (x.detach().to(torch.float16).cpu().contiguous() for x in self.texte())
        PHOTOS.mkdir(exist_ok=True)
        Image.frombytes("RGBA", (COTE, COTE), pixels).convert("RGB").save(fichier(photo, ".jpg"), quality=92)
        provisoire = fichier(photo, ".tmp")
        save_file({"k": k, "v": v}, provisoire)
        provisoire.replace(fichier(photo, ".safetensors"))  # jamais un fichier à moitié écrit
        if self.cible.device.type == "mps":
            torch.mps.empty_cache()  # apprendre prend bien plus de mémoire que dessiner : la rendre au rendu HD
