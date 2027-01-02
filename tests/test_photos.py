"""Le rappel vers la photo, sans modèle."""

import sys
import unittest
from pathlib import Path
from unittest import mock

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from latent import descripteur, passe, photos  # noqa: E402


def force(part, *a):
    return photos.force(torch.tensor([float(part)]), *a).item()


class TestRappel(unittest.TestCase):
    def test_entier_pres_de_la_photo_et_nul_dans_un_hybride(self):
        self.assertEqual(force(1, 1, 0.8, 0.8), 1)
        self.assertAlmostEqual(force(0.7, 1, 0.8, 0.8), 0)
        forces = [force(p / 100, 1, 0.8, 0.8) for p in range(101)]
        self.assertEqual(forces, sorted(forces))

    def test_les_versions_et_la_derive_le_relachent(self):
        self.assertLess(force(1, 2, 0.8, 0.8), 1)
        self.assertLess(force(1, 1, 1.8, 0.8), 1)

    def test_un_rappel_entier_rend_la_photo_et_aucun_ne_change_rien(self):
        z, photo, niveaux = torch.randn(1, 2, 4, 4), torch.randn(1, 2, 4, 4), [1.0, 0.9, 0.7, 0.0]
        faux = mock.Mock()
        rend = lambda f: passe.dessine(faux, z, None, niveaux, [(f, photo)])  # noqa: E731
        with mock.patch.object(passe, "passe", lambda reseau, z, t, texte: torch.zeros_like(z)):
            torch.testing.assert_close(rend(1.0), photo)
            torch.testing.assert_close(rend(0.0), z)


class TestDescription(unittest.TestCase):
    def test_une_phrase_sans_preambule_ni_point(self):
        self.assertEqual(descripteur.nettoie("The image shows a red cup. It is on a table."), "a red cup")
        self.assertEqual(descripteur.nettoie("A cat's face with green eyes."), "a cat's face with green eyes")

    def test_les_enseignes_disparaissent(self):
        for phrase in ('A building with balconies and a black sign that says "Le Havre" on it.', "A building with balconies."):
            self.assertEqual(descripteur.nettoie(phrase), "a building with balconies")
        self.assertEqual(descripteur.nettoie('A sign that says "Stop" on a pole.'), "a sign on a pole")

    def test_les_carreaux_suivent_les_lignes(self):
        pixels = bytes([0, 0, 0, 255]) * (256 * 128) + bytes([255, 255, 255, 255]) * (256 * 128)
        x = descripteur.carreaux(pixels, 256)
        self.assertEqual((x.shape, x[0, 0].mean().item(), x[0, -1].mean().item()), ((1, 1024, 768), -1, 1))


if __name__ == "__main__":
    unittest.main()
