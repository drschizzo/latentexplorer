"""Le rappel vers la photo, sans modèle."""

import sys
import unittest
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from latent import photos  # noqa: E402


class FauxModele:
    def at(self, t):
        return lambda z, t, texte: torch.zeros_like(z)


class TestRappel(unittest.TestCase):
    def test_entier_pres_de_la_photo_et_nul_dans_un_hybride(self):
        self.assertEqual(photos.force(1, 1, 0.8, 0.8), 1)
        self.assertEqual(photos.force(0.7, 1, 0.8, 0.8), 0)
        forces = [photos.force(p / 100, 1, 0.8, 0.8) for p in range(101)]
        self.assertEqual(forces, sorted(forces))

    def test_les_versions_et_la_derive_le_relachent(self):
        self.assertLess(photos.force(1, 2, 0.8, 0.8), 1)
        self.assertLess(photos.force(1, 1, 1.8, 0.8), 1)

    def test_un_rappel_entier_rend_la_photo_et_aucun_ne_change_rien(self):
        z, photo, niveaux = torch.randn(1, 2, 4, 4), torch.randn(1, 2, 4, 4), [1.0, 0.9, 0.7, 0.0]
        rend = lambda f: photos.dessine(FauxModele(), z, None, niveaux, [(f, photo)])  # noqa: E731
        torch.testing.assert_close(rend(1.0), photo)
        torch.testing.assert_close(rend(0.0), z)


if __name__ == "__main__":
    unittest.main()
