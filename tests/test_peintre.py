"""Les parts d'un mélange, et un passage réglé couche par couche, sur un petit réseau au hasard."""

import sys
import unittest
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tiny_image_gen.model import ModelConfig, TextKV, TinyImageModel  # noqa: E402

from latent import passe  # noqa: E402
from latent.peintre import par_couche, parts  # noqa: E402


class TestParts(unittest.TestCase):
    def test_sans_effet_forme_et_matiere_ont_la_meme_part(self):
        self.assertEqual(parts([{"poids": 3}, {"poids": 1}]), [(0.75, 0.75), (0.25, 0.25)])

    def test_une_idee_peut_ne_donner_que_sa_matiere(self):
        (fa, ma), (fb, mb) = parts([{"poids": 1, "effet": [1, 0.02]}, {"poids": 1, "effet": [0.02, 1]}])
        self.assertGreater(fa, 0.97)
        self.assertGreater(mb, 0.97)
        self.assertAlmostEqual(fa + fb, 1)
        self.assertAlmostEqual(ma + mb, 1)

    def test_seule_une_idee_reste_entiere_quel_que_soit_son_effet(self):
        self.assertEqual(parts([{"poids": 0.4, "effet": [0.02, 1]}]), [(1, 1)])

    def test_la_forme_est_dans_les_premieres_couches(self):
        self.assertEqual(par_couche(1, 0).tolist(), [1, 1, 1, 0, 0, 0])


class TestPasse(unittest.TestCase):
    def test_avec_un_seul_masque_partout_c_est_le_calcul_du_modele(self):
        torch.manual_seed(0)
        with torch.no_grad():
            reseau = TinyImageModel(ModelConfig(image_weights="separate", layers="caaaaaa")).eval()
            k, v = torch.randn(2, 1, 6, 8, 4, 64)
            masque, z = torch.tensor([[1.0, 0.5, 0.2, -1e4]]), torch.randn(1, 128, 16, 16)
            entier = torch.nn.functional.pad(masque, (0, 256), value=1.0)[:, None, None]
            attendu = reseau(z, torch.tensor([0.7]), TextKV(k, v, masque))
            torch.testing.assert_close(passe.passe(reseau, z, 0.7, passe.Texte(k, v, [entier] * 6)), attendu)


if __name__ == "__main__":
    unittest.main()
