"""Explorateur latent : une page web et un WebSocket devant le modèle.

Chaque idée a un texte et une graine, qui choisit sa version. Une image = un mélange des idées, pondérées par leur
distance dans un espace 3D, dont la carte montre une coupe : on interpole leurs textes encodés et leurs bruits.
Le client envoie l'état complet ; seul le dernier état reçu compte. Quand rien ne bouge, le serveur remplit la carte
de vignettes, une par une, pour rester disponible.
"""

import argparse
import asyncio
import contextlib
import math
import struct
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

import torch
import torch.nn.functional as F
import uvicorn
from starlette.applications import Starlette
from starlette.responses import FileResponse, Response
from starlette.routing import Route, WebSocketRoute
from starlette.websockets import WebSocket
from tiny_image_gen import flow
from tiny_image_gen.engine import Engine
from tiny_image_gen.model import TextKV
from tiny_image_gen.sample import Generator

ICI = Path(__file__).parent
ENTETE = struct.Struct("<IIIf")  # genre (0 image, 1 vignette de la carte, 2 version, 3 HD), numéro de demande, index de vignette, millisecondes
VIGNETTE = 128
PAUSE = 0.25  # secondes de calme avant de dessiner des vignettes
INDIVIDU = 0.7  # ce que « variété » = 1 ajoute au texte encodé, en écarts-types
PENTE = 4.0  # plus c'est haut, plus chaque idée garde un territoire net autour d'elle ; page.html a la même


def hasard(graine: int, *forme: int) -> torch.Tensor:
    return torch.randn(*forme, generator=torch.Generator().manual_seed(graine))


def motif(graine: int, points: int) -> torch.Tensor:
    """Un bruit lisse dans l'espace : c'est ce qui déplace la composition et la lumière."""
    x = F.interpolate(hasard(graine, 1, 128, points, points), size=16, mode="bicubic", align_corners=True)
    return x / x.std()


@lru_cache(256)
def base(graine: int) -> tuple[torch.Tensor, torch.Tensor]:
    """Le bruit de départ et quatre directions de dérive : deux par axe."""
    g = 1000 * graine
    return hasard(graine, 1, 128, 16, 16), torch.cat([motif(g + 11, 3), motif(g + 12, 6), motif(g + 13, 3), motif(g + 14, 6)])


def bruit(graine: int, u: float, v: float, force: float) -> torch.Tensor:
    """La dérive (u, v) tourne sur un tore : amplitude constante, donc on peut glisser sans fin sans casser l'image."""
    z, d = base(graine)
    poids = torch.tensor([math.cos(u), math.sin(u), math.cos(v), math.sin(v)]) / math.sqrt(2)
    return z + force * torch.einsum("i,ichw->chw", poids, d)[None]


def poids(idees: list[dict], point: list[float]) -> list[float]:
    w = [(sum((i[a] - p) ** 2 for a, p in zip("xyz", point)) + 1e-5) ** (-PENTE / 2) for i in idees]
    total = sum(w)
    return [p / total for p in w]


class Peintre:
    def __init__(self, modele: Path, gpu: bool):
        self.g = Generator.load(modele, device="mps" if gpu else None)
        self.textes: dict[tuple[str, int], TextKV] = {}
        self.ids: dict[str, list[int]] = {}
        self.ecarts: dict[int, tuple] = {}
        self.echelles: dict[tuple[str, int], tuple[float, float]] = {}
        self.dessine({"idees": [{"texte": "", "x": 0, "y": 0, "z": 0, "graine": 0, "u": 0, "v": 0}], "variete": 1, "derive": 0}, [0, 0, 0])

    def jetons(self, texte: str) -> list[int]:
        if texte not in self.ids:
            if len(self.ids) > 5000:
                self.ids.clear()
            self.ids[texte] = self.g.tokenizer(texte, truncation=True, max_length=128)["input_ids"]
        return self.ids[texte]

    def encode(self, texte: str, longueur: int) -> TextKV:
        cle = (texte, longueur)
        if cle not in self.textes:
            if len(self.textes) >= 400:
                self.textes.pop(next(iter(self.textes)))
            jetons = self.jetons(texte)
            ids = torch.tensor([jetons + [0] * (longueur - len(jetons))])
            masque = (torch.arange(longueur) < len(jetons))[None]
            self.textes[cle] = self.g.model.encode_text(ids.to(self.g.device), masque.to(self.g.device))
        return self.textes[cle]

    def ecart(self, graine: int, modele: TextKV) -> tuple[torch.Tensor, torch.Tensor]:
        """Ce qui distingue une version d'une autre. Avec ce modèle distillé, changer le seul bruit de départ redonne
        presque la même image ; décaler un peu le texte encodé donne un autre individu."""
        if graine not in self.ecarts:
            if len(self.ecarts) >= 128:
                self.ecarts.pop(next(iter(self.ecarts)))
            forme = (*modele.k.shape[:3], 128, modele.k.shape[4])
            # Tirés pour la longueur maximale : la version reste la même quand le texte s'allonge.
            self.ecarts[graine] = tuple(hasard(1000 * graine + n, *forme).to(modele.k.device, modele.k.dtype) for n in (21, 22))
        n = modele.k.shape[3]
        return tuple(x[..., :n, :] for x in self.ecarts[graine])

    def melange(self, e: dict, point: list[float]) -> tuple[TextKV, torch.Tensor]:
        idees = e["idees"]
        # Même longueur pour tous les textes, pour que leur encodage ne change pas quand on en mélange d'autres.
        plus_long = max(len(self.jetons(i["texte"])) for i in idees)
        longueur = next(n for n in self.g.lengths if n >= plus_long)
        garde = [(w, i) for w, i in zip(poids(idees, point), idees) if w > 0.004]
        total = sum(w for w, _ in garde)
        z, rms, textes = 0, 0.0, []
        for w, i in garde:
            w, graine, cle = w / total, int(i["graine"]), (i["texte"], longueur)
            texte = self.encode(*cle)
            if cle not in self.echelles:
                self.echelles[cle] = (texte.k.float().std().item(), texte.v.float().std().item())
            k, v = texte.k, texte.v
            if e["variete"]:
                (dk, dv), (ek, ev) = self.ecart(graine, texte), self.echelles[cle]
                k, v = k + INDIVIDU * e["variete"] * ek * dk, v + INDIVIDU * e["variete"] * ev * dv
            textes.append((w, k, v, len(self.jetons(i["texte"]))))
            b = bruit(graine, i["u"], i["v"], e["derive"])
            z = z + w * b
            rms += w * b.square().mean().sqrt().item()
        # La moyenne de deux bruits est plus faible que chacun d'eux ; le modèle attend la pleine amplitude.
        z = z * (rms / z.square().mean().sqrt().item())
        return (self.boucle(textes, longueur) if isinstance(self.g.model, Engine) else self.cote_a_cote(textes)), z

    def cote_a_cote(self, textes: list[tuple]) -> TextKV:
        """Les textes se suivent, et chacun reçoit une part d'attention égale à son poids.

        Additionner les textes mot à mot ne marche pas : dès que leurs longueurs diffèrent, le modèle lit le
        remplissage du plus court comme des mots, et l'image casse."""
        k = torch.cat([k[..., :n, :] for _, k, _, n in textes], 3)
        v = torch.cat([v[..., :n, :] for _, _, v, n in textes], 3)
        # Un masque flottant s'ajoute aux scores d'attention. Le modèle y met 1 pour l'image, d'où le 1 ici aussi.
        masque = torch.cat([torch.full((1, n), 1 + math.log(w)) for w, _, _, n in textes], 1)
        vide = -k.shape[3] % 32  # peu de tailles différentes : le GPU prépare un programme pour chacune
        k, v = (F.pad(x, (0, 0, 0, vide)) for x in (k, v))
        return TextKV(k, v, F.pad(masque, (0, vide), value=-1e4).to(k.device, k.dtype))

    def boucle(self, textes: list[tuple], longueur: int) -> TextKV:
        """Pour le Neural Engine, qui n'accepte qu'un masque tout ou rien : chaque texte se répète pour remplir la
        longueur commune, puis on les additionne. Un peu moins fidèle."""
        k = v = 0
        for w, ki, vi, n in textes:
            places = [i if i < n else 1 + (i - 1) % max(1, n - 1) for i in range(longueur)] if n > 1 else [0] * longueur
            k, v = k + w * ki[..., places, :], v + w * vi[..., places, :]
        return TextKV(k, v, torch.ones(1, longueur, dtype=torch.bool))

    @torch.no_grad()
    def dessine(self, e: dict, point: list[float], taille: int = 256) -> tuple[bytes, float]:
        debut = time.perf_counter()
        texte, z = self.melange(e, point)
        latent = flow.sample(self.g.model, z.to(self.g.device, self.g.dtype), texte, levels=self.g.sampling["levels"])
        image = self.g.decode(latent).cpu()
        if taille != 256:
            image = F.avg_pool2d(image.float(), 256 // taille).round().to(torch.uint8)
        rgba = torch.full((taille, taille, 4), 255, dtype=torch.uint8)
        rgba[..., :3] = image[0].permute(1, 2, 0)
        return rgba.numpy().tobytes(), (time.perf_counter() - debut) * 1e3


def ordre(colonnes: int, lignes: int) -> list[tuple[int, int, int]]:
    """Du grossier au fin : de grands carrés couvrent d'abord toute la carte, puis de plus petits les remplacent."""
    return [(c, l, pas) for pas in (4, 2, 1) for l in range(0, lignes, pas) for c in range(0, colonnes, pas)]


class Affineur:
    """Le rendu HD, dans un autre processus : il a ses propres bibliothèques, et ne bloque pas le dessin en direct."""

    PYTHON, PROGRAMME = ICI / ".venv-hd/bin/python", ICI / "affineur.py"

    def __init__(self):
        self.processus, self.verrou, self.numero = None, asyncio.Lock(), 0
        self.disponible = self.PYTHON.exists() and (ICI / "affineur").is_dir()

    async def rend(self, pixels: bytes) -> bytes:
        """RGBA 512x512, ou rien si c'est annulé."""
        async with self.verrou:
            if self.processus is None or self.processus.returncode is not None:
                self.processus = await asyncio.create_subprocess_exec(
                    self.PYTHON, self.PROGRAMME, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)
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


def application(modele: Path, gpu: bool) -> Starlette:
    fil = ThreadPoolExecutor(1, thread_name_prefix="modele")

    @contextlib.asynccontextmanager
    async def vie(app: Starlette):
        app.state.peintre = asyncio.get_running_loop().run_in_executor(fil, Peintre, modele, gpu)
        app.state.affineur = Affineur()
        yield
        app.state.affineur.arrete()
        fil.shutdown(wait=False, cancel_futures=True)

    async def page(_):
        return FileResponse(ICI / "page.html", headers={"Cache-Control": "no-store"})

    async def fichier(requete):
        nom = requete.path_params["nom"]
        if nom not in ("bibliotheque.json", "bibliotheque.jpg") or not (ICI / nom).exists():
            return Response(status_code=404)
        return FileResponse(ICI / nom, headers={"Cache-Control": "no-cache"})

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

    app = Starlette(routes=[Route("/", page), Route("/{nom}", fichier), WebSocketRoute("/ws", session)], lifespan=vie)
    return app


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--modele", type=Path, default=ICI / "modele")
    a.add_argument("--port", type=int, default=8017)
    a.add_argument("--neural-engine", action="store_true", help="un peu plus lent sur M1 Max, mais laisse le GPU libre")
    a = a.parse_args()
    uvicorn.run(application(a.modele, not a.neural_engine), host="127.0.0.1", port=a.port, log_level="warning")
