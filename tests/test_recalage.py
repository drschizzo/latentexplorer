"""Remettre en place une image décalée et un peu étirée."""

import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from latent.recalage import decalage, deplace, recale  # noqa: E402


def taches(graine: int, cote: int) -> Image.Image:
    grain = np.random.default_rng(graine).integers(0, 255, (24, 24, 3), np.uint8)
    return Image.fromarray(grain).resize((cote, cote), Image.BICUBIC)


class TestRecalage(unittest.TestCase):
    def test_retrouve_le_decalage_malgre_les_details_et_le_contraste(self):
        vrai = np.array([0.004, -0.01, 0.015, 0.008])
        grande = deplace(taches(1, 512), vrai)
        bruit = np.random.default_rng(2).normal(0, 20, (512, 512, 3))
        grande = Image.fromarray(np.clip(np.asarray(grande) * 0.8 + 20 + bruit, 0, 255).astype(np.uint8))
        p = decalage(grande, taches(1, 256))
        # Le déplacement trouvé annule le vrai : tout point revient chez lui, à un dixième de pixel près sur 256.
        for bord in (-0.4, 0, 0.4):
            for d, e, d2, e2 in ((*vrai[:2], *p[:2]), (*vrai[2:], *p[2:])):
                la = bord * (1 + e2) + d2
                self.assertAlmostEqual(la * (1 + e) + d, bord, delta=0.1 / 256)

    def test_les_bords_decouverts_reviennent_a_l_original(self):
        large = taches(1, 600)
        original = large.crop((40, 40, 552, 552)).resize((256, 256), Image.BOX)
        grande = large.crop((40, 48, 552, 560))  # huit pixels de décalage : le haut manque
        rendu = recale(grande.convert("RGBA").tobytes(), 512, original.convert("RGBA").tobytes(), 256)
        ecart = np.abs(np.frombuffer(rendu, np.uint8).reshape(512, 512, 4)[..., :3].astype(int) - np.asarray(large.crop((40, 40, 552, 552))))
        self.assertLess(ecart.max(), 12)

    def test_sans_rapport_ou_unie_on_ne_touche_a_rien(self):
        unie = bytes([90, 90, 90, 255]) * 512**2
        self.assertEqual(recale(unie, 512, bytes([90, 90, 90, 255]) * 256**2, 256), unie)
        flou = taches(5, 256).filter(ImageFilter.GaussianBlur(3))
        self.assertLessEqual(np.abs(decalage(taches(9, 512), flou)).max(), 0.06)


if __name__ == "__main__":
    unittest.main()
