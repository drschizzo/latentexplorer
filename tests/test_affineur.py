"""Le dialogue avec le processus HD, avec un faux processus qui parle le même protocole."""

import asyncio
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from latent import affineur  # noqa: E402

# Répond en 0,3 s par une image du gris reçu. Gris 255 : erreur ; 254 : le processus meurt.
FAUX = """
import os, queue, struct, sys, threading, time
D, R, q, annule = struct.Struct("<cIII"), struct.Struct("<cII"), queue.Queue(), [0]
def lit():
    while len(t := sys.stdin.buffer.read(D.size)) == D.size:
        g, n, s, c = D.unpack(t)
        if g == b"X": annule[0] = n
        else: q.put((n, c, sys.stdin.buffer.read(s * s * 4)))
    os._exit(0)
threading.Thread(target=lit, daemon=True).start()
def dit(g, n, d): sys.stdout.buffer.write(R.pack(g, n, len(d)) + d); sys.stdout.buffer.flush()
while True:
    n, c, p = q.get()
    time.sleep(.3)
    if p[0] == 254: os._exit(1)
    if p[0] == 255: dit(b"E", n, "plus de mémoire".encode())
    else: dit(b"R", n, b"" if annule[0] >= n else p[:1] * (c * c * 4))
"""


class TestAffineur(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        programme = Path(self.temp.name) / "faux.py"
        programme.write_text(FAUX)
        for nom, valeur in {"PROGRAMME": programme, "PYTHON_HD": Path(sys.executable)}.items():
            remplace = mock.patch.object(affineur, nom, valeur)
            remplace.start()
            self.addCleanup(remplace.stop)
        self.a = affineur.Affineur()

    async def asyncTearDown(self):
        self.a.arrete()
        await self.a.processus.wait()
        self.temp.cleanup()

    def rend(self, gris):
        async def muet(_):
            pass

        return asyncio.create_task(self.a.rend(bytes([gris]) * 16, 2, 4, muet))

    async def test_annuler_plusieurs_fois_ne_decale_pas_les_reponses(self):
        self.assertEqual((await self.rend(1))[0], 1)
        t = self.rend(2)
        for _ in range(3):
            await asyncio.sleep(0.05)
            t.cancel()
        await asyncio.wait([t])
        self.assertTrue(t.cancelled())
        for gris in (3, 4):
            self.assertEqual((await self.rend(gris))[:1], bytes([gris]))

    async def test_encoder_une_photo(self):
        self.assertEqual(await self.a.encode(bytes([7]) * 16, 2), bytes([7]) * 16)

    async def test_la_raison_d_un_echec_remonte(self):
        with self.assertRaisesRegex(OSError, "plus de mémoire"):
            await self.rend(255)
        self.assertEqual((await self.rend(5))[0], 5)

    async def test_un_processus_mort_est_relance(self):
        with self.assertRaisesRegex(OSError, "arrêté"):
            await self.rend(254)
        self.assertEqual((await self.rend(6))[0], 6)


if __name__ == "__main__":
    unittest.main()
