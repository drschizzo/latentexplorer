"""Les cartes enregistrées, à travers leurs adresses."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

from starlette.applications import Starlette
from starlette.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from latent.cartes import Cartes  # noqa: E402

A, B = "a" * 16, "b" * 16
CARTE = {"nom": " Forêt ", "image": "data:image/jpeg;base64,x", "contenu": {"idees": [{"texte": "un renard"}]}}


class TestCartes(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dossier = Path(temp.name) / "cartes"
        self.c = TestClient(Starlette(routes=Cartes(self.dossier).adresses()), headers={"origin": "http://testserver"})

    def test_enregistrer_lister_relire(self):
        self.assertEqual(self.c.get("/cartes").json(), [])
        self.assertEqual(self.c.put(f"/cartes/{A}", json=CARTE).json(), {"id": A, "nom": "Forêt"})
        self.c.put(f"/cartes/{B}", json=CARTE | {"nom": "Mer"})
        self.assertEqual([c["nom"] for c in self.c.get("/cartes").json()], ["Mer", "Forêt"])
        self.assertNotIn("contenu", self.c.get("/cartes").json()[0])
        self.assertEqual(self.c.get(f"/cartes/{A}").json()["contenu"], CARTE["contenu"])

    def test_supprimer_met_de_cote(self):
        self.c.put(f"/cartes/{A}", json=CARTE)
        self.assertEqual(self.c.delete(f"/cartes/{A}").status_code, 204)
        self.assertEqual(self.c.get("/cartes").json(), [])
        self.assertEqual(json.loads((self.dossier / "supprimees" / f"{A}.json").read_text())["nom"], "Forêt")
        self.assertEqual(self.c.delete(f"/cartes/{A}").status_code, 404)

    def test_ce_qui_n_est_pas_une_carte_est_refuse(self):
        for corps in (b"{", b"[]", b'{"nom": "x"}', b'{"nom": " ", "contenu": {"idees": [1]}}', b'{"nom": "x", "contenu": {"idees": []}}'):
            self.assertEqual(self.c.put(f"/cartes/{A}", content=corps).status_code, 400, corps)
        self.assertEqual(self.c.put("/cartes/nimporte", json=CARTE).status_code, 400)

    def test_un_autre_site_ne_peut_rien_ecrire(self):
        self.c.put(f"/cartes/{A}", json=CARTE)
        for origine in ("http://ailleurs.example", ""):
            self.assertEqual(self.c.put(f"/cartes/{B}", json=CARTE, headers={"origin": origine}).status_code, 403)
            self.assertEqual(self.c.delete(f"/cartes/{A}", headers={"origin": origine}).status_code, 403)
        self.assertEqual(len(self.c.get("/cartes").json()), 1)

    def test_un_fichier_abime_ne_cache_pas_les_autres(self):
        self.c.put(f"/cartes/{A}", json=CARTE)
        (self.dossier / f"{B}.json").write_text("{")
        self.assertEqual(len(self.c.get("/cartes").json()), 1)


if __name__ == "__main__":
    unittest.main()
