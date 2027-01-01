"""Les adresses du serveur : la page, la bibliothèque et le WebSocket /ws."""

import asyncio
import contextlib
import struct
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

from starlette.applications import Starlette
from starlette.routing import Mount, WebSocketRoute
from starlette.staticfiles import StaticFiles
from starlette.websockets import WebSocket
from tiny_image_gen.engine import Engine

from .affineur import Affineur
from .chemins import DONNEES, PAGE
from .peintre import Peintre

ENTETE = struct.Struct("<IIIf")  # genre (0 image, 1 vignette de la carte, 2 version, 3 HD), numéro de demande, index de vignette, millisecondes
VIGNETTE = 128
PAUSE = 0.25  # secondes de calme avant de dessiner des vignettes


def ordre(colonnes: int, lignes: int) -> list[tuple[int, int, int]]:
    """Du grossier au fin : de grands carrés couvrent d'abord toute la carte, puis de plus petits les remplacent."""
    return [(c, l, pas) for pas in (4, 2, 1) for l in range(0, lignes, pas) for c in range(0, colonnes, pas)]


class Fichiers(StaticFiles):
    """Sans ça, le navigateur garde l'ancienne version de la page après une mise à jour."""

    def file_response(self, *a, **k):
        reponse = super().file_response(*a, **k)
        reponse.headers["Cache-Control"] = "no-cache"
        return reponse


def application(modele: Path, gpu: bool) -> Starlette:
    fil = ThreadPoolExecutor(1, thread_name_prefix="modele")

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
        boucle, arrive = asyncio.get_running_loop(), asyncio.Event()
        etat: dict | None = None
        cartes: list[dict | None] = [None, None]  # la carte des idées, la planche de versions
        restes: list[list] = [[], []]
        tour = 0
        derniere: tuple[int, bytes] = (0, b"")  # la dernière image envoyée, et son numéro
        hd: asyncio.Task | None = None

        async def travaille() -> None:
            nonlocal etat, tour, derniere
            try:
                p = await asyncio.shield(app.state.peintre)
            except Exception:
                traceback.print_exc()
                await ws.send_json({"erreur": "Le modèle n'a pas pu être chargé. Le détail est dans le terminal."})
                return
            await ws.send_json({"pret": "Neural Engine" if isinstance(p.g.model, Engine) else "GPU",
                                "hd": app.state.affineur.disponible})
            calme = 0.0
            while True:
                if etat is None:
                    attente = None if not any(restes) else max(0.0, calme + PAUSE - time.monotonic())
                    if attente is None or attente > 0:
                        arrive.clear()
                        with contextlib.suppress(TimeoutError):
                            await asyncio.wait_for(arrive.wait(), attente)
                        continue
                try:
                    if etat is not None:
                        e, etat = etat, None
                        pixels, ms = await boucle.run_in_executor(fil, p.dessine, e, e["point"])
                        await ws.send_bytes(ENTETE.pack(0, e["id"], 0, ms) + pixels)
                        derniere = (e["id"], pixels)
                        calme = time.monotonic()
                    else:
                        tour = 1 - tour if restes[1 - tour] else tour  # l'une puis l'autre
                        i, c = restes[tour].pop(0), cartes[tour]
                        if tour:
                            numero = i
                            c = c | {"idees": [c["idee"] | {"graine": c["graines"][i]}]}
                            point = [c["idee"][a] for a in "xyz"]
                        else:
                            colonne, ligne, pas = i
                            numero = colonne | ligne << 8 | pas << 16
                            point = [o + (colonne + pas / 2) * u + (ligne + pas / 2) * v
                                     for o, u, v in zip(c["coin"], c["u"], c["v"])]
                        genre = 1 + tour
                        pixels, ms = await boucle.run_in_executor(fil, p.dessine, c, point, VIGNETTE)
                        await ws.send_bytes(ENTETE.pack(genre, c["id"], numero, ms) + pixels)
                except (KeyError, TypeError, ValueError, StopIteration) as erreur:
                    traceback.print_exc()
                    await ws.send_json({"erreur": f"Image impossible : {erreur}"})

        async def affine(numero: int) -> None:
            while etat is not None or any(restes):  # les vignettes d'abord : tout partage le même GPU
                await asyncio.sleep(0.05)
            if derniere[0] != numero:
                return
            debut = time.perf_counter()
            try:
                pixels = await app.state.affineur.rend(derniere[1])
            except (OSError, asyncio.IncompleteReadError):
                traceback.print_exc()
                pixels = b""
            if pixels:
                await ws.send_bytes(ENTETE.pack(3, numero, 0, (time.perf_counter() - debut) * 1e3) + pixels)
            else:
                await ws.send_json({"hd_rate": numero})

        tache = asyncio.create_task(travaille())
        try:
            async for m in ws.iter_json():
                if m["genre"] in ("image", "hd", "stop") and hd:
                    hd.cancel()
                    hd = None
                if m["genre"] == "stop":
                    continue
                if m["genre"] == "hd":
                    if app.state.affineur.disponible:
                        hd = asyncio.create_task(affine(m["id"]))
                    continue
                if m["genre"] == "image":
                    etat = m
                else:
                    n = 1 if m["genre"] == "versions" else 0
                    cartes[n] = m
                    restes[n] = list(range(len(m["graines"][:48]))) if n else ordre(min(m["colonnes"], 24), min(m["lignes"], 24))
                arrive.set()
        finally:
            tache.cancel()
            if hd:
                hd.cancel()

    app = Starlette(
        routes=[WebSocketRoute("/ws", session), Mount("/donnees", Fichiers(directory=DONNEES)),
                Mount("/", Fichiers(directory=PAGE, html=True))],
        lifespan=vie,
    )
    return app
