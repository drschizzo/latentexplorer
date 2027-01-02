"""Une page connectée : reçoit ses demandes, décide quoi dessiner d'abord, et répond. Messages : docs/PROTOCOLE.md.

Ordre de priorité : l'image en direct, puis les vignettes quand rien ne bouge, puis les rendus HD.
Une photo s'apprend pas à pas, entre ces demandes.
"""

import asyncio
import base64
import contextlib
import struct
import time
import traceback
from concurrent.futures import Executor

from starlette.websockets import WebSocket

from . import descripteur, photos
from .affineur import Affineur
from .film import Film

IMAGE, VIGNETTE, HD = 0, 1, 2
ENTETE = struct.Struct("<IIIf")  # genre, numéro de demande, rang de la vignette ou côté du rendu HD, millisecondes
COTE_VIGNETTE = 128
LOT_MAX = 200
PAUSE = 0.25  # secondes de calme avant de dessiner des vignettes
COTES_HD = (512, 1024, 1536)  # chaque taille part de la précédente


class Session:
    def __init__(self, ws: WebSocket, peintre: asyncio.Future, affineur: Affineur, fil: Executor, film: Film):
        self.ws, self.peintre, self.affineur, self.fil, self.film = ws, peintre, affineur, fil, film
        self.arrive = asyncio.Event()
        self.etat: dict | None = None  # la prochaine image : seule la dernière demande compte
        self.lot: list[tuple[int, int, dict]] = []  # les vignettes qui restent : (numéro du lot, rang, état)
        self.rendus: tuple[int, dict[int, bytes]] = (0, {})  # la dernière image envoyée, par côté
        self.hd: asyncio.Task | None = None
        self.photo: asyncio.Task | None = None
        self.description: asyncio.Task | None = None  # gardée ici : sans référence, une tâche peut disparaître

    async def suit(self) -> None:
        """Jusqu'à la déconnexion."""
        tache = asyncio.create_task(self.travaille())
        try:
            async for m in self.ws.iter_json():
                self.recoit(m)
        finally:
            tache.cancel()
            self.film.auditeurs.discard(self.ws.send_json)
            self.annule_hd()
            self.annule_photo()

    def recoit(self, m: dict) -> None:
        match m.get("genre"):
            case "image":
                self.annule_hd()
                self.etat = m
            case "vignettes":
                self.lot = [(m["id"], rang, etat) for rang, etat in enumerate(m["lot"][:LOT_MAX])]
            case "hd" if self.affineur.disponible and m["cote"] in COTES_HD:
                self.annule_hd()
                self.hd = asyncio.create_task(self.affine(m["id"], m["cote"]))
            case "film":
                self.film.lance(m)
            case "film_stop":
                self.film.arrete()
            case "photo" if self.affineur.disponible:
                self.annule_hd()
                self.annule_photo()
                self.photo = asyncio.create_task(self.apprend(m))
            case "decris" if descripteur.disponible():
                self.description = asyncio.create_task(self.decrit(m))
            case "photo_stop":
                self.annule_photo()
            case "stop":
                self.annule_hd()
        self.arrive.set()

    def annule_hd(self) -> None:
        if self.hd:
            self.hd.cancel()
            self.hd = None

    def annule_photo(self) -> None:
        if self.photo:
            self.photo.cancel()
            self.photo = None

    async def dessine(self, etat: dict, cote: int) -> tuple[bytes, float]:
        peintre = await asyncio.shield(self.peintre)
        return await asyncio.get_running_loop().run_in_executor(self.fil, peintre.dessine, etat, cote)

    async def travaille(self) -> None:
        try:
            peintre = await asyncio.shield(self.peintre)
        except Exception:
            traceback.print_exc()
            await self.ws.send_json({"erreur": "Le modèle n'a pas pu être chargé. Le détail est dans le terminal."})
            return
        await self.ws.send_json({"pret": peintre.moteur, "hd": list(COTES_HD) if self.affineur.disponible else [],
                                 "film": bool(self.film.ffmpeg), "photos": self.affineur.disponible and peintre.photos,
                                 "descriptions": descripteur.disponible(), "pinceau": peintre.photos})
        self.film.auditeurs.add(self.ws.send_json)
        if self.film.nouvelles:
            await self.ws.send_json({"film": self.film.nouvelles})
        calme = 0.0
        while True:
            attente = 0.0 if self.etat else max(0.0, calme + PAUSE - time.monotonic()) if self.lot else None
            if attente != 0:
                self.arrive.clear()
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self.arrive.wait(), attente)
                continue
            try:
                if self.etat:
                    etat, self.etat = self.etat, None
                    pixels, ms = await self.dessine(etat, 256)
                    self.rendus = (etat["id"], {256: pixels})
                    await self.ws.send_bytes(ENTETE.pack(IMAGE, etat["id"], 0, ms) + pixels)
                    calme = time.monotonic()
                else:
                    numero, rang, etat = self.lot.pop(0)
                    pixels, ms = await self.dessine(etat, COTE_VIGNETTE)
                    await self.ws.send_bytes(ENTETE.pack(VIGNETTE, numero, rang, ms) + pixels)
            except (KeyError, TypeError, ValueError, StopIteration) as erreur:
                traceback.print_exc()
                await self.ws.send_json({"erreur": f"Image impossible : {erreur}"})

    async def affine(self, numero: int, cote: int) -> None:
        while self.etat or self.lot or (self.photo and not self.photo.done()):  # les vignettes et la photo d'abord : tout partage le même GPU
            await asyncio.sleep(0.05)
        if self.rendus[0] != numero:
            return
        rendus = self.rendus[1]
        for taille in COTES_HD[: COTES_HD.index(cote) + 1]:
            if taille in rendus:
                if taille == cote:  # la page ne l'a plus : elle a pu fermer la visionneuse
                    await self.ws.send_bytes(ENTETE.pack(HD, numero, taille, 0.0) + rendus[taille])
                continue
            debut = time.perf_counter()

            async def avance(part: float, taille: int = taille) -> None:
                await self.ws.send_json({"avance": numero, "cote": taille, "part": part})

            try:
                pixels = await self.affineur.rend(rendus[max(rendus)], max(rendus), taille, avance)
            except OSError as erreur:
                traceback.print_exc()
                await self.ws.send_json({"hd_rate": numero, "raison": str(erreur)})
                return
            rendus[taille] = pixels
            await self.ws.send_bytes(ENTETE.pack(HD, numero, taille, (time.perf_counter() - debut) * 1e3) + pixels)

    async def dans_le_fil(self, f, *a):
        return await asyncio.get_running_loop().run_in_executor(self.fil, f, *a)

    async def decrit(self, m: dict) -> None:
        """Propose une description. Un échec ne bloque rien : la page laisse l'écrire à la main."""
        texte = ""
        try:
            pixels = base64.b64decode(m["pixels"])
            if len(pixels) != photos.COTE**2 * 4:
                raise ValueError("photo illisible")
            texte = await self.dans_le_fil((await asyncio.shield(self.peintre)).decrit, pixels)
        except Exception:
            traceback.print_exc()
        with contextlib.suppress(Exception):  # la page peut être partie
            await self.ws.send_json({"description": m.get("id"), "texte": texte})

    async def apprend(self, m: dict) -> None:
        try:
            texte, pixels = m["texte"].strip(), base64.b64decode(m["pixels"])
            if not texte or len(pixels) != photos.COTE**2 * 4:
                raise ValueError("il manque la photo ou sa description")
            photo = photos.identifiant(pixels, texte)
            if not photos.apprise(photo):
                peintre = await asyncio.shield(self.peintre)
                if not peintre.photos:
                    raise ValueError("le Neural Engine ne sait pas apprendre une photo")
                latent = await self.affineur.encode(pixels, photos.COTE)
                apprentissage, part = await self.dans_le_fil(peintre.apprend, texte, latent), 0.0
                while part < 1:
                    part = await self.dans_le_fil(apprentissage.pas)
                    await self.ws.send_json({"photo": {"etat": "cours", "part": part}})
                await self.dans_le_fil(apprentissage.enregistre, photo, pixels)
            await self.ws.send_json({"photo": {"etat": "fini", "photo": photo, "texte": texte}})
        except Exception as erreur:
            traceback.print_exc()
            with contextlib.suppress(Exception):  # la page peut être partie
                await self.ws.send_json({"photo": {"etat": "rate", "raison": str(erreur) or type(erreur).__name__}})
