"""Le rendu HD vu du serveur. Le calcul se fait dans affineur_mlx.py, un autre processus."""

import asyncio
import contextlib
import struct
from pathlib import Path

from .chemins import AFFINEUR, PYTHON_HD

PROGRAMME = Path(__file__).with_name("affineur_mlx.py")


class Affineur:
    """Le rendu HD, dans un autre processus : il a ses propres bibliothèques, et ne bloque pas le dessin en direct."""

    def __init__(self):
        self.processus, self.verrou, self.numero = None, asyncio.Lock(), 0
        self.disponible = PYTHON_HD.exists() and AFFINEUR.is_dir()

    async def rend(self, pixels: bytes) -> bytes:
        """RGBA 512x512, ou rien si c'est annulé."""
        async with self.verrou:
            if self.processus is None or self.processus.returncode is not None:
                self.processus = await asyncio.create_subprocess_exec(
                    PYTHON_HD, PROGRAMME, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)
            self.numero += 1
            numero, p = self.numero, self.processus
            p.stdin.write(struct.pack("<cI", b"G", numero) + pixels)
            reponse = asyncio.ensure_future(self.lit(p))
            try:
                return await asyncio.shield(reponse)
            except asyncio.CancelledError:
                p.stdin.write(struct.pack("<cI", b"X", numero))
                with contextlib.suppress(Exception):
                    await reponse  # sinon la prochaine demande lirait cette réponse-ci
                raise

    @staticmethod
    async def lit(p) -> bytes:
        _, taille = struct.unpack("<II", await p.stdout.readexactly(8))
        return await p.stdout.readexactly(taille)

    def arrete(self) -> None:
        if self.processus and self.processus.returncode is None:
            self.processus.terminate()
