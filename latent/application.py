"""Les adresses du serveur : la page, ses données et le WebSocket /ws."""

import asyncio
import contextlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

from starlette.applications import Starlette
from starlette.routing import Mount, WebSocketRoute
from starlette.staticfiles import StaticFiles
from starlette.websockets import WebSocket

from .affineur import Affineur
from .chemins import DONNEES, PAGE
from .peintre import Peintre
from .session import Session


class Fichiers(StaticFiles):
    """Sans ça, le navigateur garde l'ancienne version de la page après une mise à jour."""

    def file_response(self, *a, **k):
        reponse = super().file_response(*a, **k)
        reponse.headers["Cache-Control"] = "no-cache"
        return reponse


def application(modele: Path, gpu: bool) -> Starlette:
    fil = ThreadPoolExecutor(1, thread_name_prefix="modele")  # un seul fil : le modèle ne se partage pas

    @contextlib.asynccontextmanager
    async def vie(app: Starlette):
        app.state.peintre = asyncio.get_running_loop().run_in_executor(fil, Peintre, modele, gpu)
        app.state.affineur = Affineur()
        yield
        app.state.affineur.arrete()
        fil.shutdown(wait=False, cancel_futures=True)

    async def session(ws: WebSocket) -> None:
        # Un navigateur laisse n'importe quel site ouvrir une connexion vers localhost : on n'accepte que notre page.
        if urlsplit(ws.headers.get("origin", "")).netloc != ws.headers.get("host"):
            await ws.close()
            return
        await ws.accept()
        await Session(ws, app.state.peintre, app.state.affineur, fil).suit()

    app = Starlette(
        routes=[
            WebSocketRoute("/ws", session),
            Mount("/donnees", Fichiers(directory=DONNEES)),
            Mount("/", Fichiers(directory=PAGE, html=True)),
        ],
        lifespan=vie,
    )
    return app
