"""Une photo comme idée : on cherche le texte encodé qui la fait redessiner par le petit modèle.

On part du texte encodé de sa description, et on n'a le droit de s'en écarter que d'un peu. C'est ce qui permet de la
mélanger ensuite comme un texte : apprise librement, elle est plus fidèle, mais ne donne plus d'hybrides.

Ce texte donne une image nette qui ressemble à la photo, sans en avoir les détails. Près de l'idée, le dessin est donc aussi
ramené vers la photo elle-même, à chaque passage du modèle : voir `force` et `dessine`.
"""

import hashlib
import math
import re
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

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
JETONS = 32  # au moins : une description courte n'offre pas assez de place, on la répète
RESSEMBLANCE, ECART = 3.0, 0.3  # reconnaître les mêmes choses compte plus que l'écart moyen, qui donne une image tissée
RAPPEL = 0.7, 0.9  # les parts entre lesquelles on ramène vers la photo ; plus bas ou plus lentement, un voile
REGARD = "facebook/dinov2-small"
ANCRE = 4.0  # le prix de l'écart à la description ; plus bas, plus fidèle mais moins mélangeable


def identifiant(pixels: bytes, texte: str) -> str:
    """La même photo avec la même description n'est apprise qu'une fois."""
    return hashlib.sha256(pixels + texte.encode()).hexdigest()[:16]


def fichier(photo: str, suffixe: str, dossier: Path | None = None) -> Path:
    if not re.fullmatch(r"[0-9a-f]{16}", photo):  # il vient de la page, et devient un chemin
        raise ValueError("photo inconnue")
    return (dossier or PHOTOS) / f"{photo}{suffixe}"


class Photo(NamedTuple):
    texte: TextKV
    biais: float  # annule la répétition de la description : sans lui, la photo prendrait plus que sa part
    latent: torch.Tensor


def apprise(photo: str) -> bool:
    return fichier(photo, ".photo").exists()


def charge(photo: str, appareil, precision) -> Photo | None:
    """Rien si le fichier a disparu : la description prend alors le relais."""
    if not apprise(photo):
        return None
    t = load_file(fichier(photo, ".photo"))
    k, v, latent = (t[n].to(appareil, precision) for n in ("k", "v", "latent"))
    return Photo(TextKV(k, v, torch.ones(1, k.shape[3], dtype=torch.bool, device=appareil)), t["biais"].item(), latent)


def force(part: float, graine: int, u: float, v: float) -> float:
    """Combien on ramène vers la photo, de 0 à 1. La version 1, sans dérive, est la photo même ; les autres s'en éloignent."""
    x = min(1.0, max(0.0, (part - RAPPEL[0]) / (RAPPEL[1] - RAPPEL[0])))
    proche = max(0.0, (math.cos(u - 0.8) + math.cos(v - 0.8)) / 2)  # 0,8 : la dérive de départ, dans etat.js
    return x * x * (3 - 2 * x) * (1.0 if graine == 1 else 0.5) * proche


def dessine(modele, z: torch.Tensor, texte: TextKV, niveaux: list[float], rappels: list[tuple[float, torch.Tensor]]) -> torch.Tensor:
    """Comme `flow.sample`, en ramenant vers les photos ce que chaque passage devine."""
    for t, suivant in zip(niveaux, niveaux[1:]):
        vitesse = modele.at(t)(z, z.new_full((1,), t, dtype=torch.float32), texte)
        image, bruit = z - t * vitesse, z + (1 - t) * vitesse
        for f, photo in rappels:
            image = image + f * (photo - image)
        z = ((1 - suivant) * image + suivant * bruit).to(z.dtype)
    return z


@lru_cache(1)
def regard(appareil):
    """Ce qu'un modèle de vision reconnaît dans une image, endroit par endroit et à trois niveaux de finesse."""
    from transformers import AutoModel

    modele = AutoModel.from_pretrained(REGARD).to(appareil).eval().requires_grad_(False)
    moyenne, ecart = (torch.tensor(x, device=appareil).view(1, 3, 1, 1) for x in ([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]))

    def voit(image: torch.Tensor) -> torch.Tensor:
        image = (F.interpolate(image.float(), size=(224, 224), mode="bicubic") + 1) / 2
        couches = modele((image - moyenne) / ecart, output_hidden_states=True).hidden_states
        return torch.cat([couches[n][:, 1:] for n in (3, 7, 11)], 1)

    return voit


class Apprentissage:
    """Un pas à la fois, pour que l'image en direct puisse s'intercaler. À n'utiliser que dans le fil du modèle."""

    def __init__(self, generateur, jetons: list[int], latent: bytes):
        self.g, self.fait = generateur, 0
        appareil = generateur.device
        self.cible = torch.from_numpy(np.frombuffer(latent, np.float32).reshape(LATENT).copy()).to(appareil)
        ids = torch.tensor([jetons], device=appareil)
        with torch.no_grad():
            texte = generateur.model.encode_text(ids, torch.ones_like(ids, dtype=torch.bool))
        fois = math.ceil(JETONS / len(jetons))
        self.biais = -math.log(fois)
        self.depart = [x.float().repeat(1, 1, 1, fois, 1) for x in (texte.k, texte.v)]
        self.fois, self.voit = fois, regard(appareil)
        with torch.no_grad():
            self.vue = self.voit(generateur.decoder(self.cible.to(generateur.dtype)))
        self.echelles = [x.std() for x in self.depart]
        self.ecarts = [torch.nn.Parameter(torch.zeros_like(x)) for x in self.depart]
        # Un masque flottant : voir `cote_a_cote`, dans peintre.py.
        self.masque = torch.full((1, self.depart[0].shape[3]), 1 + self.biais, device=appareil, dtype=generateur.dtype)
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
        vue = self.voit(self.g.decoder(z.to(self.g.dtype)))
        ressemblance = F.cosine_similarity(vue, self.vue, dim=-1).mean()
        ancre = self.fois * sum(p.square().mean() for p in self.ecarts)
        perte = ECART * perte + RESSEMBLANCE * (1 - ressemblance) + ANCRE * ancre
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
        save_file({"k": k, "v": v, "biais": torch.tensor(self.biais), "latent": self.cible.cpu()}, provisoire)
        provisoire.replace(fichier(photo, ".photo"))  # jamais un fichier à moitié écrit
        if self.cible.device.type == "mps":
            torch.mps.empty_cache()  # apprendre prend bien plus de mémoire que dessiner : la rendre au rendu HD
