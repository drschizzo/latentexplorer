"""Du mélange d'idées à l'image : textes encodés, bruits de départ, et passage dans le modèle."""

import json
import math
import time
from functools import lru_cache
from pathlib import Path

import torch
import torch.nn.functional as F
from tiny_image_gen import flow
from tiny_image_gen.engine import Engine
from tiny_image_gen.model import GRID, HEADS, KV_HEADS, TextKV
from tiny_image_gen.sample import Generator

from . import descripteur, passe, photos
from .chemins import COULEURS
from .passe import COUCHES, FORME, Texte

VARIETE_PHOTO = 0.4  # une photo supporte moins d'écart qu'un texte : au-delà, on ne la reconnaît plus
INDIVIDU = 0.7  # ce que « variété » = 1 ajoute au texte encodé, en écarts-types


def hasard(graine: int, *forme: int) -> torch.Tensor:
    return torch.randn(*forme, generator=torch.Generator().manual_seed(graine))


def motif(graine: int, points: int) -> torch.Tensor:
    """Un bruit lisse dans l'espace : c'est ce qui déplace la composition et la lumière."""
    x = F.interpolate(hasard(graine, 1, 128, points, points), size=16, mode="bicubic", align_corners=True)
    return x / x.std()


@lru_cache(256)
def base(graine: int) -> tuple[torch.Tensor, torch.Tensor]:
    """Le bruit de départ et quatre directions de dérive : deux par axe."""
    g = 1000 * graine
    return hasard(graine, 1, 128, 16, 16), torch.cat([motif(g + 11, 3), motif(g + 12, 6), motif(g + 13, 3), motif(g + 14, 6)])


def bruit(graine: int, u: float, v: float, force: float) -> torch.Tensor:
    """La dérive (u, v) tourne sur un tore : amplitude constante, donc on peut glisser sans fin sans casser l'image."""
    z, d = base(graine)
    poids = torch.tensor([math.cos(u), math.sin(u), math.cos(v), math.sin(v)]) / math.sqrt(2)
    return z + force * torch.einsum("i,ichw->chw", poids, d)[None]


def parts(idees: list[dict], zones: bool = True) -> tuple[torch.Tensor, torch.Tensor]:
    """La part de chaque idée dans la forme et dans la matière, de somme 1 : deux tableaux, une ligne par idée, une colonne par
    endroit de l'image, ou une seule si c'est pareil partout.

    `effet` règle ce qu'une idée donne à l'une et à l'autre. `zone` est ce qu'on a peint avec elle : le reste de chaque endroit
    revient au mélange."""
    poids = torch.tensor([float(i["poids"]) for i in idees])[:, None]
    if zones and any("zone" in i for i in idees):
        peint = torch.tensor([i.get("zone") or [0.0] * GRID**2 for i in idees])
        peint = peint / peint.sum(0).clamp(min=1)
        poids = peint + (1 - peint.sum(0)) * poids / poids.sum().clamp(min=1e-6)
    effets = torch.tensor([i.get("effet", (1, 1)) for i in idees], dtype=torch.float32)
    # Le plancher évite de diviser par zéro là où aucune idée ne compte.
    forme, matiere = (p / p.sum(0) for p in (poids.clamp(min=1e-6) * effets.T[:, :, None]))
    return forme, matiere


def par_couche(forme: torch.Tensor, matiere: torch.Tensor) -> torch.Tensor:
    return torch.stack([forme] * FORME + [matiere] * (COUCHES - FORME))


def en_grille(part: torch.Tensor) -> torch.Tensor:
    """Un nombre par endroit, ou un seul, prêt à multiplier un tableau latent."""
    return part.view(1, 1, GRID, GRID) if part.numel() > 1 else part.view(1, 1, 1, 1)


def amplitude(z: torch.Tensor, local: bool) -> torch.Tensor:
    """La force du bruit, autour de chaque endroit ou partout."""
    carres = z.square().mean(1, keepdim=True)
    return (F.avg_pool2d(carres, 5, 1, 2, count_include_pad=False) if local else carres.mean()).sqrt()


class Peintre:
    """Le modèle, et ce qu'il faut pour lui faire dessiner un mélange d'idées. Un seul fil doit l'utiliser."""

    def __init__(self, modele: Path, gpu: bool):
        self.g = Generator.load(modele, device="mps" if gpu else None)
        self.textes: dict[tuple[str, int], TextKV] = {}
        self.apprises: dict[str, photos.Photo] = {}
        self.ids: dict[str, list[int]] = {}
        self.ecarts: dict[int, tuple] = {}
        self.echelles: dict[tuple[str, int], tuple[float, float]] = {}
        self.moteur = "Neural Engine" if isinstance(self.g.model, Engine) else "GPU"
        self.photos = self.moteur == "GPU"  # le Neural Engine ne sait pas apprendre ; les photos y sont dessinées d'après leur description
        self.couleurs = torch.tensor(json.loads(COULEURS.read_text())) if COULEURS.exists() else torch.zeros(4, 128)
        # Une première image, pour que l'utilisateur n'attende pas les préparatifs du modèle.
        self.dessine({"idees": [{"texte": "", "graine": 0, "u": 0, "v": 0, "poids": 1}], "variete": 1, "derive": 0})

    def jetons(self, texte: str) -> list[int]:
        if texte not in self.ids:
            if len(self.ids) > 5000:
                self.ids.clear()
            self.ids[texte] = self.g.tokenizer(texte, truncation=True, max_length=128)["input_ids"]
        return self.ids[texte]

    def encode(self, texte: str, longueur: int) -> TextKV:
        cle = (texte, longueur)
        if cle not in self.textes:
            if len(self.textes) >= 400:
                self.textes.pop(next(iter(self.textes)))
            jetons = self.jetons(texte)
            ids = torch.tensor([jetons + [0] * (longueur - len(jetons))])
            masque = (torch.arange(longueur) < len(jetons))[None]
            self.textes[cle] = self.g.model.encode_text(ids.to(self.g.device), masque.to(self.g.device))
        return self.textes[cle]

    def lit(self, idee: dict, longueur: int) -> tuple[tuple, TextKV, int, photos.Photo | None]:
        """Sa clé, son texte encodé, le nombre de jetons qui comptent, et la photo. Une photo est un texte encodé, appris d'avance."""
        photo = idee.get("photo")
        if photo and self.photos:
            cle = (photo, 0)
            if photo not in self.apprises and (apprise := photos.charge(photo, self.g.device, self.g.dtype)):
                self.apprises[photo] = apprise
            if p := self.apprises.get(photo):
                return cle, p.texte, p.texte.k.shape[3], p
        cle = (idee["texte"], longueur)
        return cle, self.encode(*cle), len(self.jetons(idee["texte"])), None

    def decrit(self, pixels: bytes) -> str:
        return descripteur.decrit(pixels, photos.COTE, self.g.device)

    def apprend(self, texte: str, latent: bytes) -> photos.Apprentissage:
        return photos.Apprentissage(self.g, self.jetons(texte), latent)

    def ecart(self, graine: int, modele: TextKV) -> tuple[torch.Tensor, torch.Tensor]:
        """Ce qui distingue une version d'une autre. Avec ce modèle distillé, changer le seul bruit de départ redonne
        presque la même image ; décaler un peu le texte encodé donne un autre individu."""
        if graine not in self.ecarts:
            if len(self.ecarts) >= 128:
                self.ecarts.pop(next(iter(self.ecarts)))
            forme = (*modele.k.shape[:3], 128, modele.k.shape[4])
            # Tirés pour la longueur maximale : la version reste la même quand le texte s'allonge.
            self.ecarts[graine] = tuple(hasard(1000 * graine + n, *forme).to(modele.k.device, modele.k.dtype) for n in (21, 22))
        n = modele.k.shape[3]
        return tuple(x[..., :n, :] for x in self.ecarts[graine])

    def melange(self, e: dict) -> tuple[Texte | TextKV, torch.Tensor, list[tuple[float, torch.Tensor]]]:
        idees = e["idees"]
        # Même longueur pour tous les textes, pour que leur encodage ne change pas quand on en mélange d'autres.
        plus_long = max(len(self.jetons(i["texte"])) for i in idees)
        longueur = next(n for n in self.g.lengths if n >= plus_long)
        engine = isinstance(self.g.model, Engine)  # son masque est le même partout : il ignore les zones peintes
        formes, matieres = parts(idees, zones=not engine)
        z, rms, textes, rappels = 0, 0.0, [], []
        for i, forme, matiere in zip(idees, formes, matieres, strict=True):
            graine = int(i["graine"])
            cle, texte, n, photo = self.lit(i, longueur)
            if photo and (f := photos.force(torch.minimum(forme, matiere), graine, i["u"], i["v"])).any():
                rappels.append((en_grille(f).to(self.g.device), photo.latent))
            if cle not in self.echelles:
                self.echelles[cle] = (texte.k.float().std().item(), texte.v.float().std().item())
            k, v = texte.k, texte.v
            if variete := e["variete"] * (VARIETE_PHOTO if photo else 1):
                (dk, dv), (ek, ev) = self.ecart(graine, texte), self.echelles[cle]
                k, v = k + INDIVIDU * variete * ek * dk, v + INDIVIDU * variete * ev * dv
            # Une photo répète sa description : sans le biais, elle prendrait plus que sa part.
            textes.append((par_couche(forme, matiere) * (math.exp(photo.biais) if photo else 1), k, v, n))
            b = bruit(graine, i["u"], i["v"], e["derive"])  # le bruit place les formes
            z = z + en_grille(forme) * b
            rms = rms + en_grille(forme) * amplitude(b, False)
        # La moyenne de deux bruits est plus faible que chacun d'eux ; le modèle attend la pleine amplitude.
        z = z * rms / amplitude(z, local=formes.shape[1] > 1)
        if e.get("couleurs"):
            z = z + self.teinte(e["couleurs"], e["teinte"])
        return (self.boucle(textes, longueur) if engine else self.cote_a_cote(textes)), z, rappels

    def teinte(self, couleurs: list[int], force: float) -> torch.Tensor:
        """Ce qu'on ajoute au bruit de départ pour que l'image prenne les couleurs peintes : rouge, vert, bleu et opacité, de 0 à
        255, à chaque endroit. Le modèle y voit le début d'une image, et la finit à sa façon."""
        c = torch.tensor(couleurs, dtype=torch.float32).view(GRID**2, 4) / 255
        latent = torch.cat([c[:, :3] * 2 - 1, torch.ones(GRID**2, 1)], 1) @ self.couleurs
        return (force * c[:, 3:] * latent).T.view(1, -1, GRID, GRID)

    def cote_a_cote(self, textes: list[tuple]) -> Texte:
        """Les textes se suivent, et chacun reçoit une part d'attention égale à son poids.

        Additionner les textes mot à mot ne marche pas : dès que leurs longueurs diffèrent, le modèle lit le
        remplissage du plus court comme des mots, et l'image casse."""
        k = torch.cat([k[..., :n, :] for _, k, _, n in textes], 3)
        v = torch.cat([v[..., :n, :] for _, _, v, n in textes], 3)
        vide = -k.shape[3] % 32  # peu de tailles différentes : le GPU prépare un programme pour chacune
        # Un masque flottant s'ajoute aux scores d'attention. Le modèle y met 1 pour l'image, d'où le 1 ici aussi.
        masque = torch.cat([(1 + poids.log())[:, :, None].expand(-1, -1, n) for poids, _, _, n in textes], 2)
        masque = F.pad(F.pad(masque, (0, vide), value=-1e4), (0, GRID * GRID), value=1.0).to(k.device, k.dtype)
        if masque.shape[1] > 1:
            masque = masque.repeat(1, HEADS // KV_HEADS, 1)  # les têtes qui lisent les mêmes clés se suivent : voir `attend`
        k, v = (F.pad(x, (0, 0, 0, vide)) for x in (k, v))
        return Texte(k, v, list(masque[:, None, None].unbind(0)))

    def boucle(self, textes: list[tuple], longueur: int) -> TextKV:
        """Pour le Neural Engine, qui n'accepte qu'un masque tout ou rien : chaque texte se répète pour remplir la
        longueur commune, puis on les additionne. Un peu moins fidèle."""
        k = v = 0
        for poids, ki, vi, n in textes:
            places = [i if i < n else 1 + (i - 1) % max(1, n - 1) for i in range(longueur)] if n > 1 else [0] * longueur
            w = poids.to(ki.device, ki.dtype)[None, :, :, None, None]
            k, v = k + w * ki[..., places, :], v + w * vi[..., places, :]
        return TextKV(k, v, torch.ones(1, longueur, dtype=torch.bool))

    @torch.no_grad()
    def dessine(self, e: dict, taille: int = 256) -> tuple[bytes, float]:
        """Les pixels RGBA et la durée en ms. `e` est une scène : voir docs/PROTOCOLE.md."""
        debut = time.perf_counter()
        texte, z, rappels = self.melange(e)
        z, niveaux = z.to(self.g.device, self.g.dtype), self.g.sampling["levels"]
        if isinstance(texte, Texte):
            latent = passe.dessine(self.g.model, z, texte, niveaux, rappels)
        else:
            latent = flow.sample(self.g.model, z, texte, levels=niveaux)
        image = self.g.decode(latent).cpu()
        if taille != 256:
            image = F.avg_pool2d(image.float(), 256 // taille).round().to(torch.uint8)
        rgba = torch.full((taille, taille, 4), 255, dtype=torch.uint8)
        rgba[..., :3] = image[0].permute(1, 2, 0)
        return rgba.numpy().tobytes(), (time.perf_counter() - debut) * 1e3
