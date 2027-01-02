"""Les parts d'un mélange, et un passage réglé couche par couche, sur un petit réseau au hasard."""

import sys
import unittest
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tiny_image_gen.model import ModelConfig, TextKV, TinyImageModel  # noqa: E402

from latent import passe  # noqa: E402
from latent.peintre import par_couche, parts  # noqa: E402


def nombres(idees):
    return [[round(x, 4) for x in p.flatten().tolist()] for p in parts(idees)]


class TestParts(unittest.TestCase):
    def test_sans_effet_forme_et_matiere_ont_la_meme_part(self):
        self.assertEqual(nombres([{"poids": 3}, {"poids": 1}]), [[0.75, 0.25]] * 2)

    def test_une_idee_peut_ne_donner_que_sa_matiere(self):
        forme, matiere = nombres([{"poids": 1, "effet": [1, 0.02]}, {"poids": 1, "effet": [0.02, 1]}])
        self.assertEqual((forme, matiere), ([0.9804, 0.0196], [0.0196, 0.9804]))

    def test_seule_une_idee_reste_entiere_quel_que_soit_son_effet(self):
        self.assertEqual(nombres([{"poids": 0.4, "effet": [0.02, 1]}]), [[1], [1]])

    def test_la_forme_est_dans_les_premieres_couches(self):
        self.assertEqual(par_couche(torch.tensor([1.0]), torch.tensor([0.0])).flatten().tolist(), [1, 1, 1, 0, 0, 0])

    def test_peindre_une_idee_lui_donne_l_endroit_et_laisse_le_reste_au_melange(self):
        zone = [1.0] * 10 + [0.5] * 10 + [0.0] * 236
        forme, _ = parts([{"poids": 0.6}, {"poids": 0.4}, {"poids": 0, "zone": zone}])
        for endroit, voulu in ((0, [0, 0, 1]), (10, [0.3, 0.2, 0.5]), (20, [0.6, 0.4, 0])):
            torch.testing.assert_close(forme[:, endroit], torch.tensor([float(x) for x in voulu]), atol=1e-4, rtol=0)
        torch.testing.assert_close(forme.sum(0), torch.ones(256))

    def test_deux_zones_qui_se_recouvrent_ne_depassent_pas_le_tout(self):
        forme, matiere = parts([{"poids": 1, "zone": [1.0] * 256}, {"poids": 0, "zone": [1.0] * 256}])
        self.assertTrue(torch.isfinite(forme.log()).all())
        torch.testing.assert_close(forme, torch.full((2, 256), 0.5))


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
