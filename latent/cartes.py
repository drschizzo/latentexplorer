"""Les cartes enregistrées : un fichier JSON par carte, dans cartes/. Elles survivent au navigateur, et à son adresse.

La page décide de ce qu'une carte contient ; ici, on vérifie seulement que c'en est une.
"""

import json
import re
import time
from pathlib import Path

from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from .origine import notre_page

TAILLE_MAX = 8_000_000  # octets


def valide(carte) -> bool:
    return (isinstance(carte, dict) and isinstance(carte.get("nom"), str) and bool(carte["nom"].strip())
            and isinstance(carte.get("contenu"), dict) and bool(carte["contenu"].get("idees")))


class Cartes:
    def __init__(self, dossier: Path):
        self.dossier = dossier

    def fichier(self, id: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{16}", id):  # il vient de la page, et devient un chemin
            raise ValueError("carte inconnue")
        return self.dossier / f"{id}.json"

    def liste(self) -> list[dict]:
        """Sans leur contenu, la plus récente d'abord. Un fichier abîmé n'empêche pas de voir les autres."""
        cartes = []
        for f in self.dossier.glob("*.json"):
            try:
                c = json.loads(f.read_text())
            except (OSError, ValueError):
                continue
            if valide(c):
                cartes.append({"id": f.stem, "nom": c["nom"], "date": c.get("date", 0), "image": c.get("image", "")})
        return sorted(cartes, key=lambda c: c["date"], reverse=True)

    def enregistre(self, id: str, carte: dict) -> dict:
        if not valide(carte):
            raise ValueError("ce n'est pas une carte")
        fichier = self.fichier(id)
        self.dossier.mkdir(parents=True, exist_ok=True)
        carte = {"nom": carte["nom"].strip()[:80], "date": time.time(), "image": carte.get("image", ""), "contenu": carte["contenu"]}
        provisoire = fichier.with_suffix(".tmp")
        provisoire.write_text(json.dumps(carte, ensure_ascii=False))
        provisoire.replace(fichier)  # jamais une carte à moitié écrite
        return {"id": id, "nom": carte["nom"]}

    def supprime(self, id: str) -> None:
        """Mise de côté, pas détruite : on peut la reprendre à la main."""
        cote = self.dossier / "supprimees"
        cote.mkdir(parents=True, exist_ok=True)
        self.fichier(id).replace(cote / f"{id}.json")

    def adresses(self) -> list[Route]:
        async def toutes(_: Request) -> Response:
            return JSONResponse(self.liste())

        async def une(requete: Request) -> Response:
            id = requete.path_params["id"]
            try:
                if requete.method == "GET":
                    return JSONResponse(json.loads(self.fichier(id).read_text()))
                if not notre_page(requete.headers):
                    return Response(status_code=403)
                if requete.method == "DELETE":
                    self.supprime(id)
                    return Response(status_code=204)
                corps = await requete.body()
                if len(corps) > TAILLE_MAX:
                    raise ValueError("carte trop grosse")
                return JSONResponse(self.enregistre(id, json.loads(corps)))
            except FileNotFoundError:
                return JSONResponse({"raison": "carte introuvable"}, 404)
            except ValueError as erreur:
                return JSONResponse({"raison": str(erreur)}, 400)

        return [Route("/cartes", toutes), Route("/cartes/{id}", une, methods=["GET", "PUT", "DELETE"])]
