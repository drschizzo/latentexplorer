"""Le grand modèle redessine l'image un peu décalée, et à une taille un peu différente. On la remet en place sur l'original."""

import numpy as np
from PIL import Image, ImageFilter

COTE = 256  # on mesure le décalage à cette taille : il est lisse, inutile de regarder les détails
LIMITE = 0.06  # au-delà (en part du côté), ce n'est plus un décalage : on garde l'image telle quelle
BORD = 0.01  # largeur du fondu avec l'original, là où l'image déplacée ne couvre plus


def deplace(image: Image.Image, p: np.ndarray, fond: float | None = None) -> Image.Image:
    """`p` : d'où vient chaque pixel. Décalage et étirement en x puis en y, en part du côté, depuis le centre."""
    n = image.width
    (dx, ex), (dy, ey) = p[:2], p[2:]
    coefficients = (1 + ex, 0, n * (dx - ex / 2), 0, 1 + ey, n * (dy - ey / 2))
    return image.transform((n, n), Image.AFFINE, coefficients, Image.BICUBIC, fillcolor=fond)


def decalage(image: Image.Image, original: Image.Image) -> np.ndarray:
    """Cherche le déplacement qui superpose au mieux les deux images, du plus flou au plus net (méthode de Lucas-Kanade)."""
    grise = [i.convert("L").resize((COTE, COTE), Image.BOX) for i in (image, original)]
    axe = (np.arange(COTE) + 0.5) / COTE - 0.5
    x, y, marge = axe[None, :], axe[:, None], slice(COTE // 16, -COTE // 16)
    p = np.zeros(4)
    for flou in (5, 2.5, 1.2):
        a, b = (Image.fromarray(np.asarray(i.filter(ImageFilter.GaussianBlur(flou)), np.float32)) for i in grise)
        but = np.asarray(b)[marge, marge].ravel()
        for _ in range(8):
            ici = np.asarray(deplace(a, p))
            gy, gx = np.gradient(ici, 1 / COTE)
            # Les deux dernières colonnes laissent le contraste et la luminosité changer.
            pentes = np.stack([(g * np.ones_like(ici))[marge, marge].ravel() for g in (gx, gx * x, gy, gy * y, ici, 1)], 1)
            pas = np.linalg.lstsq(pentes.T @ pentes, pentes.T @ but, rcond=1e-9)[0][:4]
            p = p + pas
            if np.abs(p).max() > LIMITE:
                return np.zeros(4)
            if np.abs(pas).max() < 1e-4:
                break
    return p


def recale(pixels: bytes, cote: int, original: bytes, source: int) -> bytes:
    """Les pixels RGBA de l'image, superposés à ceux de l'original. Les bords découverts reviennent à l'original."""
    image, modele = (Image.frombytes("RGBA", (n, n), px).convert("RGB") for px, n in ((pixels, cote), (original, source)))
    p = decalage(image, modele)
    if not p.any():
        return pixels
    dedans = Image.new("L", image.size)
    retrait = max(1, round(BORD * cote))
    dedans.paste(255, (retrait, retrait, cote - retrait, cote - retrait))
    masque = deplace(dedans, p, 0).filter(ImageFilter.BoxBlur(retrait / 2))
    fond = modele.resize(image.size, Image.LANCZOS)
    return Image.composite(deplace(image, p), fond, masque).convert("RGBA").tobytes()
