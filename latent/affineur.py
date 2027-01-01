"""Le rendu HD vu du serveur. Le calcul se fait dans affineur_mlx.py, un autre processus : il a ses propres
bibliothèques, et ne bloque pas le dessin en direct."""

import asyncio
import contextlib
import struct
from collections.abc import Awaitable, Callable
from pathlib import Path

from .chemins import AFFINEUR, PYTHON_HD

PROGRAMME = Path(__file__).with_name("affineur_mlx.py")
# Les mêmes que dans affineur_mlx.py, qui ne peut rien importer d'ici.
DEMANDE, REPONSE = struct.Struct("<cIII"), struct.Struct("<cII")


class Affineur:
    def __init__(self):
        self.processus, self.verrou, self.numero = None, asyncio.Lock(), 0
        self.disponible = PYTHON_HD.exists() and AFFINEUR.is_dir()

    async def rend(self, pixels: bytes, source: int, cote: int, avance: Callable[[float], Awaitable]) -> bytes:
        """De `source` à `cote` pixels de côté, en RGBA. Rien si le calcul a échoué ; l'annuler l'interrompt."""
        async with self.verrou:
            if self.processus is None or self.processus.returncode is not None:
                self.processus = await asyncio.create_subprocess_exec(
                    PYTHON_HD, PROGRAMME, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE
                )
            self.numero += 1
            numero, p = self.numero, self.processus
            p.stdin.write(DEMANDE.pack(b"G", numero, source, cote) + pixels)
            reponse = asyncio.ensure_future(self.lit(p, avance))
            try:
                return await asyncio.shield(reponse)
            except asyncio.CancelledError:
                p.stdin.write(DEMANDE.pack(b"X", numero, 0, 0))
                with contextlib.suppress(Exception):
                    await reponse  # sinon la prochaine demande lirait cette réponse-ci
                raise

    @staticmethod
    async def lit(p: asyncio.subprocess.Process, avance: Callable[[float], Awaitable]) -> bytes:
        while True:
            genre, _, n = REPONSE.unpack(await p.stdout.readexactly(REPONSE.size))
            if genre == b"R":
                return await p.stdout.readexactly(n)
            with contextlib.suppress(Exception):  # la page peut être partie
                await avance(n / 1000)

    def arrete(self) -> None:
        if self.processus and self.processus.returncode is None:
            self.processus.terminate()
