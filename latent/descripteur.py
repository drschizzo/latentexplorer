"""Décrit une photo en une phrase, en anglais, avec un petit modèle de vision (LFM2.5-VL-450M).

Son préparateur d'images demande torchvision. Nos photos font toujours 256 × 256 : quelques lignes le remplacent.
"""

import re
from functools import lru_cache

import numpy as np
import torch
from PIL import Image

from .chemins import DESCRIPTEUR

# « … and a black sign that says "Le Havre" on it » : il lit mal les enseignes, et le petit modèle ne sait pas écrire.
# Le lui interdire dans la consigne ne change rien.
ENSEIGNE = re.compile(
    r"""(\s(and|with)\s((?!\s(and|with)\s).)*?)?\s(that\s|which\s)?(says|reads|saying|reading)\s["“'].*?["”'](\son\s(it|the\s\w+))?""", re.I)
COTE = 512  # agrandie, la photo est mieux décrite qu'en 256
CARREAU, GROUPE = 16, 2  # un carreau de 16 pixels ; un jeton pour 2 × 2 carreaux
CONSIGNE = "Describe this image in one sentence."


def disponible() -> bool:
    return (DESCRIPTEUR / "model.safetensors").exists()


@lru_cache(1)
def modele(appareil):
    from transformers import AutoModelForImageTextToText, AutoTokenizer

    m = AutoModelForImageTextToText.from_pretrained(DESCRIPTEUR, dtype=torch.float16)
    return AutoTokenizer.from_pretrained(DESCRIPTEUR), m.to(appareil).eval()


def carreaux(pixels: bytes, cote: int) -> torch.Tensor:
    image = Image.frombytes("RGBA", (cote, cote), pixels).convert("RGB").resize((COTE, COTE), Image.BICUBIC)
    n = COTE // CARREAU
    x = torch.from_numpy(np.asarray(image, np.float32) / 127.5 - 1).reshape(n, CARREAU, n, CARREAU, 3)
    return x.permute(0, 2, 1, 3, 4).reshape(1, n * n, CARREAU * CARREAU * 3)


def nettoie(phrase: str) -> str:
    """Une seule phrase, sans point final ni « The image shows » : elle sert de description, comme celles de la bibliothèque."""
    phrase = re.split(r"(?<=[.!?])\s", phrase.strip())[0].rstrip(".!? ")
    phrase = re.sub(r"^(the|this) (image|photo|picture) (shows|features|depicts|captures) ", "", phrase, flags=re.I)
    phrase = re.sub(r" is the main (focus|subject) of the (image|photo|picture)$", "", ENSEIGNE.sub("", phrase), flags=re.I)
    return phrase[:1].lower() + phrase[1:]


@torch.no_grad()
def decrit(pixels: bytes, cote: int, appareil) -> str:
    """À n'utiliser que dans le fil du modèle : 0,2 s, plus 4 s de chargement la première fois."""
    jetons, m = modele(appareil)
    n = COTE // CARREAU
    demande = (f"<|startoftext|><|im_start|>user\n<|image_start|>{'<image>' * (n // GROUPE) ** 2}<|image_end|>{CONSIGNE}"
               "<|im_end|>\n<|im_start|>assistant\n")
    ids = jetons(demande, return_tensors="pt", add_special_tokens=False)["input_ids"].to(appareil)
    sortie = m.generate(
        input_ids=ids, attention_mask=torch.ones_like(ids), pixel_values=carreaux(pixels, cote).to(appareil, m.dtype),
        pixel_attention_mask=torch.ones(1, n * n, dtype=torch.long, device=appareil),
        spatial_shapes=torch.tensor([[n, n]], device=appareil), max_new_tokens=60, do_sample=False, repetition_penalty=1.05,
    )
    return nettoie(jetons.decode(sortie[0, ids.shape[1]:], skip_special_tokens=True))
