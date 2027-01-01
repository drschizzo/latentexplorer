"""Les priorités et le protocole du serveur, avec un faux modèle : .venv/bin/python -m unittest discover tests"""

import asyncio
import base64
import json
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from latent import session as s  # noqa: E402
from latent.film import Film  # noqa: E402


class FauxApprentissage:
    def __init__(self, vus):
        self.vus, self.fait = vus, 0

    def pas(self):
        time.sleep(0.02)
        self.fait += 1
        self.vus.append(("pas", self.fait))
        return self.fait / 10

    def enregistre(self, photo, pixels):
        s.photos.fichier(photo, ".photo").write_bytes(b"")


class FauxPeintre:
    moteur, photos = "faux", True

    def __init__(self):
        self.vus = []

    def dessine(self, etat, cote):
        if etat.get("casse"):
            raise ValueError("cassé")
        self.vus.append((etat["nom"], cote))
        return b"x", 1.0


    def decrit(self, pixels):
        return "a cat"

    def apprend(self, texte, latent):
        return FauxApprentissage(self.vus)


class FauxAffineur:
    disponible = True

    def __init__(self):
        self.vus, self.annules = [], 0

    async def encode(self, pixels, cote):
        return b"latent"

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

    def photo(self, texte="a cat", octets=256 * 256 * 4):
        return {"genre": "photo", "texte": texte, "pixels": base64.b64encode(bytes(octets)).decode()}

    async def test_une_photo_s_apprend_une_fois_et_laisse_passer_l_image(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(s.photos, "PHOTOS", Path(d)):
            await self.envoie(self.photo(), puis=0.07)
            await self.envoie({"genre": "image", "id": 1, "nom": "i"})
            self.assertIn(("i", 256), self.p.vus[:-1])
            fini = self.ws.sortants[-1]["photo"]
            self.assertEqual((fini["etat"], fini["texte"], len(self.p.vus)), ("fini", "a cat", 11))
            await self.envoie(self.photo(), puis=0.1)
            self.assertEqual((self.ws.sortants[-1]["photo"], len(self.p.vus)), (fini, 11))

    async def test_decrire_une_photo_ou_laisser_l_ecrire(self):
        with mock.patch.object(s.descripteur, "disponible", lambda: True), mock.patch("traceback.print_exc"):
            await self.envoie(self.photo() | {"genre": "decris", "id": 3}, puis=0.1)
            self.assertEqual(self.ws.sortants[-1], {"description": 3, "texte": "a cat"})
            await self.envoie(self.photo(octets=8) | {"genre": "decris", "id": 4}, puis=0.1)
            self.assertEqual(self.ws.sortants[-1], {"description": 4, "texte": ""})

    async def test_annuler_une_photo(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(s.photos, "PHOTOS", Path(d)):
            await self.envoie(self.photo(), puis=0.07)
            await self.envoie({"genre": "photo_stop"}, puis=0.3)
            self.assertLess(len(self.p.vus), 10)
            self.assertEqual(list(Path(d).iterdir()), [])

    async def test_une_photo_sans_description_est_refusee(self):
        with mock.patch("traceback.print_exc"):
            await self.envoie(self.photo(texte=" "), self.photo(octets=8), puis=0.1)
        self.assertEqual(self.ws.sortants[-1]["photo"]["etat"], "rate")

    def test_un_identifiant_ne_sort_pas_du_dossier(self):
        with self.assertRaises(ValueError):
            s.photos.fichier("../../serveur", ".py")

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
