"""Les adresses du serveur : la page, ses données et le WebSocket /ws."""

import asyncio
import contextlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from starlette.applications import Starlette
from starlette.routing import Mount, WebSocketRoute
from starlette.staticfiles import StaticFiles
from starlette.websockets import WebSocket

from .affineur import Affineur
from .cartes import Cartes
from .chemins import CARTES, DONNEES, FILMS, PAGE, PHOTOS
from .film import Film
from .musiques import ADRESSES as MUSIQUES
from .origine import notre_page
from .peintre import Peintre
from .session import Session


class Fichiers(StaticFiles):
    """Sans ça, le navigateur garde l'ancienne version de la page après une mise à jour."""

    def file_response(self, *a, **k):
        reponse = super().file_response(*a, **k)
        reponse.headers["Cache-Control"] = "no-cache"
        return reponse


def application(modele: Path, gpu: bool, cartes: Path = CARTES) -> Starlette:
    fil = ThreadPoolExecutor(1, thread_name_prefix="modele")  # un seul fil : le modèle ne se partage pas

    @contextlib.asynccontextmanager
    async def vie(app: Starlette):
        app.state.peintre = asyncio.get_running_loop().run_in_executor(fil, Peintre, modele, gpu)
        FILMS.mkdir(exist_ok=True)
        PHOTOS.mkdir(exist_ok=True)
        app.state.affineur = Affineur()
        app.state.film = Film(app.state.peintre, app.state.affineur, fil)
        yield
        await app.state.film.ferme()
        app.state.affineur.arrete()
        fil.shutdown(wait=False, cancel_futures=True)

    async def session(ws: WebSocket) -> None:
        if not notre_page(ws.headers):
            await ws.close()
            return
        await ws.accept()
        await Session(ws, app.state.peintre, app.state.affineur, fil, app.state.film).suit()

    app = Starlette(
        routes=[
            WebSocketRoute("/ws", session),
            *Cartes(cartes).adresses(),
            *MUSIQUES,
            Mount("/donnees", Fichiers(directory=DONNEES)),
            Mount("/films", Fichiers(directory=FILMS, check_dir=False)),
            Mount("/photos", Fichiers(directory=PHOTOS, check_dir=False)),
            Mount("/", Fichiers(directory=PAGE, html=True)),
        ],
        lifespan=vie,
    )
    return app
