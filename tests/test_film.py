"""L'export en vidéo, avec de faux modèles et le vrai ffmpeg."""

import asyncio
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from latent import musiques  # noqa: E402
from latent.film import Film, compose, ffmpeg, place_cles, repartit, sans_teinte  # noqa: E402


class FauxPeintre:
    def __init__(self):
        self.vus, self.etats = [], []

    def dessine(self, etat, cote):
        self.etats.append(etat)
        self.vus.append([i["poids"] for i in etat["idees"]])
        gris = round(200 * next((i["poids"] for i in etat["idees"] if i["texte"] == "b"), 0))
        return np.full((cote, cote, 4), gris, np.uint8).tobytes(), 1.0


class FauxAffineur:
    """Ajoute un damier de ±40."""

    def __init__(self, attente=0.0):
        self.vus, self.attente = [], attente

    async def rend(self, pixels, source, cote, avance):
        await asyncio.sleep(self.attente)
        self.vus.append((source, cote))
        gris = np.frombuffer(pixels, np.uint8).reshape(source, source, 4)[..., 0].mean()
        damier = np.indices((cote, cote)).sum(0) % 2 * 80 - 40
        return np.repeat((gris + damier).clip(0, 255).astype(np.uint8)[..., None], 4, 2).tobytes()


@unittest.skipUnless(ffmpeg(), "sans ffmpeg")
class TestFilm(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.dossier, self.p, self.a, self.recus = Path(self.temp.name), FauxPeintre(), FauxAffineur(), []
        pret = asyncio.get_running_loop().create_future()
        pret.set_result(self.p)
        self.fil = ThreadPoolExecutor(1)
        self.film = Film(pret, self.a, self.fil, self.dossier)

        async def ecoute(m):
            self.recus.append(m["film"])

        self.film.auditeurs.add(ecoute)

    async def asyncTearDown(self):
        await self.film.ferme()
        self.fil.shutdown()
        self.temp.cleanup()

    def demande(self, parts, hd=False, cote=512):
        idees = [{"texte": t, "graine": 1, "u": 0, "v": 0} for t in "ab"]
        return {"cote": cote, "ips": 30, "variete": 0.4, "derive": 0.2, "idees": idees, "parts": parts, "images": len(parts), "arcs": [], "hd": hd}

    async def test_la_peinture_suit_tout_le_film(self):
        m = self.demande([[1.0, 0.0]] * 2, cote=256) | {"couleurs": [255] * 1024, "teinte": 0.2}
        m["idees"][1]["zone"] = [0.5] * 256
        self.film.lance(m)
        await self.film.tache
        self.assertEqual(self.recus[-1]["etat"], "fini")
        for etat in self.p.etats:
            self.assertEqual([i["texte"] for i in etat["idees"]], ["a", "b"])  # une part nulle, mais peinte
            self.assertEqual((etat["teinte"], len(etat["couleurs"])), (0.2, 1024))

    async def test_la_musique_dure_autant_que_l_image(self):
        for secondes in (1, 5):  # plus courte que le film, puis plus longue
            musique = self.dossier / ("a" * 16)
            subprocess.run([ffmpeg(), "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=d={secondes}", "-f", "wav", musique], check=True)
            with mock.patch.object(musiques, "MUSIQUES", self.dossier):
                self.film.lance(self.demande([[1.0, 0.0]] * 60, cote=256) | {"musique": "a" * 16, "pouls": [[k / 10, 0.5] for k in range(60)]})
                await self.film.tache
            self.assertEqual(self.recus[-1]["etat"], "fini", self.recus[-1])
            self.assertEqual(len(self.images()), 60)
            self.assertAlmostEqual(self.p.etats[-1]["idees"][0]["u"], 5.9)
            self.assertEqual(self.p.etats[-1]["idees"][0]["v"], 0.5)
            infos = subprocess.run([ffmpeg(), "-i", self.dossier / self.recus[-1]["nom"]], capture_output=True, text=True).stderr
            self.assertIn("Audio: aac", infos)
            self.assertIn("Duration: 00:00:02.0", infos)

    async def test_une_musique_disparue_est_dite(self):
        self.film.lance(self.demande([[1.0, 0.0]] * 3, cote=256) | {"musique": "b" * 16})
        await self.film.tache
        self.assertEqual(self.recus[-1], {"etat": "rate", "raison": "la musique est introuvable"})

    def images(self):
        chemin = self.dossier / self.recus[-1]["nom"]
        brut = subprocess.run([ffmpeg(), "-v", "error", "-i", chemin, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True)
        cote = int(chemin.stem.split("-hd")[0].rsplit("-", 1)[1])
        return np.frombuffer(brut.stdout, np.uint8).reshape(-1, cote * cote * 3)

    def gris(self):
        return self.images().mean(1)

    def ecart_type(self):
        return self.images().std(1).min()

    async def test_simple(self):
        self.film.lance(self.demande([[1, 0], [0.5, 0.5], [0.5, 0.5], [0, 1]]))
        await self.film.tache
        self.assertEqual(self.recus[-1]["etat"], "fini")
        np.testing.assert_allclose(self.gris(), [0, 100, 100, 200], atol=3)
        self.assertEqual(self.p.vus, [[1], [0.5, 0.5], [1]])  # la pause n'est pas redessinée
        self.assertEqual(self.a.vus, [])

    async def test_hd_seulement_aux_cles(self):
        parts = [[0.7 - k / 16, 0.3 + k / 16] for k in range(9)]
        self.film.lance(self.demande(parts, True, 1024))
        await self.film.tache
        np.testing.assert_allclose(self.gris(), [60 + 12.5 * k for k in range(9)], atol=3)
        self.assertGreater(self.ecart_type(), 30)
        self.assertEqual(self.a.vus, [(256, 512), (512, 1024)] * 9)  # 12 ou 13 de changement par image : toutes sont des clés

    async def test_cles_selon_le_changement(self):
        self.assertEqual(place_cles(np.zeros(5)), [0, 4])
        self.assertEqual(place_cles(np.arange(13.0)), [0, 12])
        self.assertEqual(place_cles(np.array([0, 0, 0, 10, 20, 30, 30, 30])), [0, 3, 4, 5, 7])

    async def test_le_mouvement_se_repartit(self):
        mesures = [0, 10, 20, 30]  # tout change entre 10 et 20
        lieux = repartit(31, [[0, 30, False, False]], mesures, [0, 0, 100, 100])
        np.testing.assert_allclose(lieux[[1, 15, 29]], [10.3, 15, 19.7], atol=0.3)
        self.assertEqual((lieux[0], lieux[30]), (0, 30))
        lieux = repartit(31, [[0, 10, True, True], [20, 30, True, True]], mesures, [0, 50, 50, 100])
        np.testing.assert_array_equal(lieux[10:21], range(10, 21))  # une pause ne bouge pas
        self.assertLess(lieux[1], 0.5)

    async def test_film_reparti(self):
        parts = [[1, 0]] * 10 + [[1 - k / 10, k / 10] for k in range(11)] + [[0, 1]] * 10
        self.film.lance(self.demande(parts) | {"arcs": [[0, 30, False, False]]})
        await self.film.tache
        gris = self.gris()
        self.assertEqual(len(gris), 31)
        self.assertLess(np.abs(np.diff(gris))[1:-1].max(), 12)  # 20 sans répartir

    async def test_un_detail_perime_ne_reste_pas(self):
        noir, blanc = np.zeros((256, 256, 3), np.uint8), np.full((256, 256, 3), 200, np.uint8)
        da, db = np.full((256, 256, 3), 30.0), np.zeros((256, 256, 3))
        self.assertEqual(compose(blanc, noir, blanc, da, db, 0.1, 256)[0], 200)

    async def test_une_teinte_n_est_pas_un_detail(self):
        teinte, fin = np.full((512, 512, 3), 30, np.float32), np.random.default_rng(1).normal(0, 20, (512, 512, 3)).astype(np.float32)
        np.testing.assert_allclose(sans_teinte(teinte + fin), fin, atol=3)

    async def test_interrompre_ne_laisse_rien(self):
        self.a.attente = 5
        self.film.lance(self.demande([[1, 0], [0, 1]], True))
        await asyncio.sleep(0.4)
        self.film.arrete()
        await asyncio.wait([self.film.tache])
        self.assertEqual((self.recus[-1]["etat"], list(self.dossier.iterdir())), ("arrete", []))

    async def test_la_raison_de_ffmpeg_remonte(self):
        self.film.dossier = self.dossier / "x"
        self.film.dossier.mkdir()
        self.film.dossier.chmod(0o500)
        erreurs, sys.stderr = sys.stderr, open("/dev/null", "w")
        self.film.lance(self.demande([[1 - k / 99, k / 99] for k in range(100)]))
        await self.film.tache
        sys.stderr.close()
        sys.stderr = erreurs
        self.assertEqual(self.recus[-1]["etat"], "rate")
        self.assertIn("Permission denied", self.recus[-1]["raison"])

    async def test_reglages_refuses(self):
        erreurs, sys.stderr = sys.stderr, open("/dev/null", "w")
        self.film.lance(self.demande([[1, 0]], cote=333))
        await self.film.tache
        sys.stderr.close()
        sys.stderr = erreurs
        self.assertEqual((self.recus[-1]["etat"], list(self.dossier.iterdir())), ("rate", []))


if __name__ == "__main__":
    unittest.main()
