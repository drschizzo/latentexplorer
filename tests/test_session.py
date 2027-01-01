"""Les priorités et le protocole du serveur, avec un faux modèle : .venv/bin/python -m unittest discover tests"""

import asyncio
import json
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from latent import session as s  # noqa: E402
from latent.film import Film  # noqa: E402


class FauxPeintre:
    moteur = "faux"

    def __init__(self):
        self.vus = []

    def dessine(self, etat, cote):
        if etat.get("casse"):
            raise ValueError("cassé")
        self.vus.append((etat["nom"], cote))
        return b"x", 1.0


class FauxAffineur:
    disponible = True

    def __init__(self):
        self.vus, self.annules = [], 0

    async def rend(self, pixels, source, cote, avance):
        try:
            await avance(0.5)
            await asyncio.sleep(0.05)
        except asyncio.CancelledError:
            self.annules += 1
            raise
        self.vus.append((source, cote))
        return b"y" * cote


class FauxSocket:
    def __init__(self):
        self.entrants, self.sortants = asyncio.Queue(), []

    async def iter_json(self):
        while (m := await self.entrants.get()) is not None:
            yield m

    async def send_json(self, m):
        self.sortants.append(json.loads(json.dumps(m)))

    async def send_bytes(self, b):
        self.sortants.append(s.ENTETE.unpack(b[: s.ENTETE.size])[:3])


class TestSession(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.ws, self.p, self.a = FauxSocket(), FauxPeintre(), FauxAffineur()
        pret = asyncio.get_running_loop().create_future()
        pret.set_result(self.p)
        self.fil = ThreadPoolExecutor(1)
        self.film = Film(pret, self.a, self.fil)
        self.tache = asyncio.create_task(s.Session(self.ws, pret, self.a, self.fil, self.film).suit())

    async def asyncTearDown(self):
        self.ws.entrants.put_nowait(None)
        await self.tache
        self.fil.shutdown()

    async def envoie(self, *messages, puis=0.5):
        for m in messages:
            self.ws.entrants.put_nowait(m)
        await asyncio.sleep(puis)

    async def test_image_puis_vignettes(self):
        lot = [{"nom": "v0"}, {"nom": "v1"}]
        await self.envoie({"genre": "vignettes", "id": 7, "lot": lot}, {"genre": "image", "id": 1, "nom": "i"})
        self.assertEqual(self.p.vus, [("i", 256), ("v0", 128), ("v1", 128)])
        self.assertEqual(self.ws.sortants[1:], [(s.IMAGE, 1, 0), (s.VIGNETTE, 7, 0), (s.VIGNETTE, 7, 1)])

    async def test_un_nouveau_lot_remplace_l_ancien(self):
        await self.envoie({"genre": "vignettes", "id": 1, "lot": [{"nom": "a"}]}, {"genre": "vignettes", "id": 2, "lot": [{"nom": "b"}]})
        self.assertEqual([v[0] for v in self.p.vus], ["b"])

    async def test_hd_par_etapes_sans_refaire(self):
        await self.envoie({"genre": "image", "id": 1, "nom": "i"}, {"genre": "hd", "id": 1, "cote": 512})
        await self.envoie({"genre": "hd", "id": 1, "cote": 1536})
        self.assertEqual(self.a.vus, [(256, 512), (512, 1024), (1024, 1536)])
        await self.envoie({"genre": "hd", "id": 1, "cote": 1024}, puis=0.1)
        self.assertEqual((len(self.a.vus), self.ws.sortants[-1]), (3, (s.HD, 1, 1024)))

    async def test_bouger_interrompt_la_hd(self):
        await self.envoie({"genre": "image", "id": 1, "nom": "i"}, puis=0.1)
        await self.envoie({"genre": "hd", "id": 1, "cote": 512}, puis=0.03)
        await self.envoie({"genre": "image", "id": 2, "nom": "j"}, puis=0.2)
        self.assertEqual((self.a.vus, self.a.annules), ([], 1))

    async def test_hd_d_une_image_depassee(self):
        await self.envoie({"genre": "image", "id": 2, "nom": "i"}, {"genre": "hd", "id": 1, "cote": 512})
        self.assertEqual(self.a.vus, [])

    async def test_une_image_cassee_n_arrete_rien(self):
        with self.assertNoLogs(), open("/dev/null", "w") as nul:
            erreurs, sys.stderr = sys.stderr, nul
            await self.envoie({"genre": "image", "id": 1, "casse": True}, puis=0.1)
            sys.stderr = erreurs
        await self.envoie({"genre": "image", "id": 2, "nom": "i"}, puis=0.1)
        self.assertEqual(self.p.vus, [("i", 256)])
        self.assertIn("erreur", self.ws.sortants[1])


if __name__ == "__main__":
    unittest.main()
