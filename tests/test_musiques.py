"""Les musiques des trajets, à travers leurs adresses."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from starlette.applications import Starlette
from starlette.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from latent import musiques  # noqa: E402


class TestMusiques(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dossier = Path(temp.name) / "musiques"
        for nom, valeur in {"MUSIQUES": self.dossier, "TAILLE_MAX": 1000}.items():
            remplace = mock.patch.object(musiques, nom, valeur)
            remplace.start()
            self.addCleanup(remplace.stop)
        self.c = TestClient(Starlette(routes=musiques.ADRESSES), headers={"origin": "http://testserver"})

    def test_ajouter_deux_fois_puis_relire(self):
        ids = {self.c.post("/musiques", content=b"du son").json()["id"] for _ in range(2)}
        self.assertEqual((len(ids), len(list(self.dossier.iterdir()))), (1, 1))
        r = self.c.get(f"/musiques/{ids.pop()}")
        self.assertEqual((r.content, r.headers["content-type"]), (b"du son", "application/octet-stream"))

    def test_ce_qui_est_refuse(self):
        self.assertEqual(self.c.post("/musiques", content=b"").status_code, 400)
        self.assertEqual(self.c.post("/musiques", content=b"x" * 1001).status_code, 413)
        self.assertEqual(self.c.post("/musiques", content=b"x", headers={"origin": "http://ailleurs.example"}).status_code, 403)
        self.assertEqual(self.c.get("/musiques/nimporte").status_code, 400)
        self.assertEqual(self.c.get("/musiques/" + "a" * 16).status_code, 404)


if __name__ == "__main__":
    unittest.main()
