"""Le rendu HD vu du serveur. Le calcul se fait dans affineur_mlx.py, un autre processus : il a ses propres
bibliothèques, et ne bloque pas le dessin en direct."""

import asyncio
import contextlib
import struct
from collections.abc import Awaitable, Callable
from pathlib import Path

from .chemins import AFFINEUR, PYTHON_HD
from .recalage import recale

PROGRAMME = Path(__file__).with_name("affineur_mlx.py")
# Les mêmes que dans affineur_mlx.py, qui ne peut rien importer d'ici.
DEMANDE, REPONSE = struct.Struct("<cIII"), struct.Struct("<cII")


class Affineur:
    def __init__(self):
        self.processus, self.verrou, self.numero = None, asyncio.Lock(), 0
        self.lecture: asyncio.Future | None = None  # la réponse attendue, même si celui qui l'a demandée est parti
        self.disponible = PYTHON_HD.exists() and AFFINEUR.is_dir()

    async def rend(self, pixels: bytes, source: int, cote: int, avance: Callable[[float], Awaitable]) -> bytes:
        """De `source` à `cote` pixels de côté, en RGBA, superposé à l'original. OSError, avec la raison, si le calcul échoue ; l'annuler l'interrompt."""
        image = await self.demande(b"G", pixels, source, cote, avance)
        return await asyncio.to_thread(recale, image, cote, pixels, source)

    async def encode(self, pixels: bytes, cote: int) -> bytes:
        """L'image RGBA dans l'espace latent de FLUX.2, celui du petit modèle : des flottants, 128 × cote/16 × cote/16."""
        return await self.demande(b"V", pixels, cote, cote)

    async def demande(self, genre: bytes, pixels: bytes, source: int, cote: int, avance: Callable[[float], Awaitable] | None = None) -> bytes:
        async with self.verrou:
            if self.lecture:  # une demande annulée reçoit quand même sa réponse : la lire avant la nôtre
                await asyncio.wait([self.lecture])
            if self.processus is None or self.processus.returncode is not None:
                self.processus = await asyncio.create_subprocess_exec(
                    PYTHON_HD, PROGRAMME, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE
                )
            self.numero += 1
            numero, p = self.numero, self.processus
            p.stdin.write(DEMANDE.pack(genre, numero, source, cote) + pixels)
            self.lecture = asyncio.ensure_future(self.lit(p, numero, avance))
            try:
                return await asyncio.shield(self.lecture)
            except asyncio.CancelledError:
                p.stdin.write(DEMANDE.pack(b"X", numero, 0, 0))
                raise

    @staticmethod
    async def lit(p: asyncio.subprocess.Process, numero: int, avance: Callable[[float], Awaitable]) -> bytes:
        try:
            while True:
                genre, recu, n = REPONSE.unpack(await p.stdout.readexactly(REPONSE.size))
                if genre == b"P":
                    with contextlib.suppress(Exception):  # la page peut être partie
                        await avance(n / 1000)
                    continue
                donnees = await p.stdout.readexactly(n)
                if recu != numero:
                    continue
                if genre == b"E":
                    raise OSError(donnees.decode())
                return donnees
        except asyncio.IncompleteReadError:
            await p.wait()  # pour que la prochaine demande le relance
            raise OSError("le processus de rendu HD s'est arrêté") from None

    def arrete(self) -> None:
        if self.processus and self.processus.returncode is None:
            self.processus.terminate()
