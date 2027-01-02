"""Les musiques des trajets, dans musiques/. Un fichier porte l'empreinte de son contenu : la même musique n'est gardée qu'une fois."""

import hashlib
import re
from pathlib import Path

from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Route

from .chemins import MUSIQUES
from .origine import notre_page

TAILLE_MAX = 200_000_000  # octets


def fichier(id: str, dossier: Path | None = None) -> Path:
    if not re.fullmatch(r"[0-9a-f]{16}", id):  # il vient de la page, et devient un chemin
        raise ValueError("musique inconnue")
    return (dossier or MUSIQUES) / id


async def ajoute(requete: Request) -> Response:
    if not notre_page(requete.headers):
        return Response(status_code=403)
    octets = bytearray()
    async for morceau in requete.stream():
        octets += morceau
        if len(octets) > TAILLE_MAX:
            return JSONResponse({"raison": "ce fichier est trop gros"}, 413)
    if not octets:
        return JSONResponse({"raison": "ce fichier est vide"}, 400)
    id = hashlib.sha256(octets).hexdigest()[:16]
    MUSIQUES.mkdir(exist_ok=True)
    if not (but := fichier(id)).exists():
        provisoire = but.with_suffix(".tmp")
        provisoire.write_bytes(octets)
        provisoire.replace(but)  # jamais un fichier à moitié écrit
    return JSONResponse({"id": id})


async def rend(requete: Request) -> Response:
    try:
        f = fichier(requete.path_params["id"])
    except ValueError:
        return Response(status_code=400)
    # Un type neutre : ce que contient le fichier ne doit jamais s'ouvrir comme une page.
    return FileResponse(f, media_type="application/octet-stream") if f.exists() else Response(status_code=404)


ADRESSES = [Route("/musiques", ajoute, methods=["POST"]), Route("/musiques/{id}", rend)]
