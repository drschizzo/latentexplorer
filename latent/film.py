"""Un trajet en vidéo. Un seul film à la fois, indépendant de la page : la recharger ne l'interrompt pas.

La page envoie la part de chaque idée, image par image. En HD, seules des images clés sont redessinées par le grand
modèle (5 à 30 s chacune) ; entre deux clés, leurs détails s'ajoutent aux images du petit modèle, qui portent le mouvement.
"""

import asyncio
import contextlib
import math
import os
import shutil
import tempfile
import time
import traceback
from collections.abc import Awaitable, Callable
from concurrent.futures import Executor
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from .affineur import Affineur
from .chemins import FILMS
from .musiques import fichier as fichier_musique

COTES = (256, 512, 1024)
CADENCES = (24, 30, 60)
IMAGES_MAX = 60 * 600
PAS_MESURE = 3  # images entre deux mesures du changement, avant de filmer
PAS_CLE = 12  # écart moyen par pixel, sur 255, entre deux images clés
TOLERANCE = 48  # écart au-delà duquel un détail ne correspond plus à l'image ; plus bas, le fondu entre clés palpite
# Lancé par double-clic, le serveur n'a pas le PATH du terminal.
AILLEURS = ("/opt/homebrew/bin", "/usr/local/bin", "~/miniconda3/bin", "~/opt/miniconda3/bin")


def ffmpeg() -> str | None:
    return shutil.which("ffmpeg") or shutil.which("ffmpeg", path=os.pathsep.join(os.path.expanduser(d) for d in AILLEURS))


def son(musique: Path, duree: float) -> tuple[str, ...]:
    """Le début de la musique, qui s'éteint avec l'image. Trop courte, elle laisse du silence, sans couper le film."""
    return ("-i", str(musique), "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "256k", "-t", f"{duree:.3f}",
            "-af", f"afade=t=out:st={max(0.0, duree - 0.8):.3f}:d=0.8")


def tableau(rgba: bytes, cote: int) -> np.ndarray:
    return np.frombuffer(rgba, np.uint8).reshape(cote, cote, 4)[..., :3]


def agrandit(image: np.ndarray, cote: int) -> np.ndarray:
    if image.shape[0] == cote:
        return image.astype(np.float32)
    return np.asarray(Image.fromarray(image).resize((cote, cote), Image.LANCZOS), np.float32)


def octets(image: np.ndarray) -> bytes:
    return np.clip(image + 0.5, 0, 255).astype(np.uint8).tobytes()


def repartit(n: int, arcs: list, mesures: list[int], cumul: list[float]) -> np.ndarray:
    """Où en est le trajet à chaque image, pour que l'image change à vitesse constante entre deux points de passage.

    Les parts régulières ne suffisent pas : par endroits, la même variation transforme l'image quatre fois plus vite."""
    lieux = np.arange(n, dtype=float)
    cumul = np.array(cumul) + 1e-3 * np.array(mesures)  # toujours croissant, même si rien ne change
    for debut, fin, calme_debut, calme_fin in arcs:
        k = np.arange(math.ceil(debut), min(math.floor(fin), n - 1) + 1)
        s = (k - debut) / max(fin - debut, 1e-6)
        # Partir de l'arrêt et y revenir en douceur : les mêmes courbes que `elan`, dans chemin.js.
        if calme_debut and calme_fin:
            s = s * s * (3 - 2 * s)
        elif calme_debut:
            s = s * s * (2 - s)
        elif calme_fin:
            s = s + s * s - s**3
        a, b = np.interp([debut, fin], mesures, cumul)
        lieux[k] = np.interp(a + s * (b - a), cumul, mesures)
    return lieux


def place_cles(cumul: np.ndarray) -> list[int]:
    """Une clé chaque fois que l'image a assez changé : beaucoup quand elle bascule, aucune pendant une pause."""
    cles = [0]
    for k in range(1, len(cumul)):
        suivant = cumul[min(k + 1, len(cumul) - 1)]
        if cumul[k] > cumul[cles[-1]] and (suivant - cumul[cles[-1]] > PAS_CLE or suivant == cumul[-1] == cumul[k]):
            cles.append(k)
            if cumul[k] == cumul[-1]:
                break
    if cles[-1] != len(cumul) - 1:
        cles.append(len(cumul) - 1)
    return cles


def sans_teinte(details: np.ndarray) -> np.ndarray:
    """Retire ce qui change sur de larges zones : d'une clé à l'autre, le grand modèle peut repeindre un ciel crème en
    bleu, et le film sauterait."""
    cote = details.shape[0]
    plans = [Image.fromarray(details[..., c]).resize((16, 16), Image.BOX).resize((cote, cote), Image.BICUBIC) for c in range(3)]
    return details - np.dstack([np.asarray(p, np.float32) for p in plans])


def ressemble(image: np.ndarray, cle: np.ndarray, cote: int) -> np.ndarray:
    """Entre 0 et 1, par endroits : l'image est-elle encore celle de la clé ?"""
    ecart = np.abs(image.astype(np.int16) - cle).max(2).astype(np.uint8)
    flou = Image.fromarray(ecart).filter(ImageFilter.GaussianBlur(2)).resize((cote, cote), Image.BILINEAR)
    return np.exp(-((np.asarray(flou, np.float32) / TOLERANCE) ** 2))[..., None]


def compose(image, cle_a, cle_b, da, db, x: float, cote: int) -> bytes:
    """Ajoute à l'image les détails de ses deux clés, chacun seulement là où il correspond encore : sinon, l'ancien
    motif resterait en filigrane."""
    wa, wb = (1 - x) * ressemble(image, cle_a, cote), x * ressemble(image, cle_b, cote)
    return octets(agrandit(image, cote) + 1.05 * (wa * da + wb * db) / (wa + wb + 0.05))


class Film:
    def __init__(self, peintre: asyncio.Future, affineur: Affineur, fil: Executor, dossier: Path = FILMS):
        self.peintre, self.affineur, self.fil, self.dossier = peintre, affineur, fil, dossier
        self.ffmpeg = ffmpeg()
        self.tache: asyncio.Task | None = None
        self.nouvelles: dict | None = None  # la dernière, pour une page qui arrive en cours de route
        self.auditeurs: set[Callable[[dict], Awaitable]] = set()

    async def annonce(self, **nouvelles) -> None:
        self.nouvelles = nouvelles
        for ecoute in list(self.auditeurs):
            with contextlib.suppress(Exception):  # une page peut être partie
                await ecoute({"film": nouvelles})

    def lance(self, m: dict) -> None:
        if not self.tache or self.tache.done():
            self.tache = asyncio.create_task(self.tourne(m))

    def arrete(self) -> None:
        if self.tache:
            self.tache.cancel()

    async def ferme(self) -> None:
        self.arrete()
        if self.tache:
            await asyncio.wait([self.tache])

    async def tourne(self, m: dict) -> None:
        chemin = encodeur = None
        try:
            if not self.ffmpeg:
                raise ValueError("ffmpeg est introuvable")
            cote, ips, total = m["cote"], m["ips"], m["images"]
            if cote not in COTES or ips not in CADENCES or not 0 < total <= min(IMAGES_MAX, len(m["parts"])):
                raise ValueError("réglages d'export invalides")
            musique = fichier_musique(m["musique"]) if m.get("musique") else None
            if musique and not musique.exists():
                raise ValueError("la musique est introuvable")
            await self.annonce(etat="cours", part=0.0, reste=None)
            self.dossier.mkdir(exist_ok=True)
            hd = bool(m["hd"])
            chemin = self.dossier / f"trajet-{time.strftime('%Y-%m-%d-%Hh%Mm%S')}-{cote}{'-hd' if hd else ''}.mp4"
            encodeur = await asyncio.create_subprocess_exec(
                self.ffmpeg, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{cote}x{cote}", "-r", str(ips),
                "-i", "-", *(son(musique, total / ips) if musique else ()), "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-crf", "17", "-preset", "medium",
                # Les réglages ordinaires font palpiter l'image, surtout à chaque image complète : on les espace de dix secondes.
                "-tune", "grain", "-bf", "0", "-g", str(10 * ips),
                "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-movflags", "+faststart", str(chemin), stdin=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            with contextlib.suppress(OSError):  # un Mac en veille arrêterait tout
                await asyncio.create_subprocess_exec("caffeinate", "-i", "-w", str(encodeur.pid))
            with contextlib.suppress(BrokenPipeError, ConnectionResetError):  # ffmpeg est mort : il dit pourquoi ci-dessous
                async for image in self.images(m, hd):
                    encodeur.stdin.write(image)
                    await encodeur.stdin.drain()
            encodeur.stdin.close()
            plaintes = await encodeur.stderr.read()
            if await encodeur.wait():
                raise OSError(f"ffmpeg a échoué ({plaintes.decode(errors='replace').strip()[-200:]})")
            await self.annonce(etat="fini", nom=chemin.name, poids=chemin.stat().st_size)
        except (Exception, asyncio.CancelledError) as erreur:
            if encodeur and encodeur.returncode is None:
                encodeur.kill()
                await encodeur.wait()
            if chemin:
                chemin.unlink(missing_ok=True)  # un film coupé n'est pas lisible
            if isinstance(erreur, asyncio.CancelledError):
                await self.annonce(etat="arrete")
            else:
                traceback.print_exc()
                await self.annonce(etat="rate", raison=str(erreur))

    async def images(self, m: dict, hd: bool):
        parts, cote = m["parts"], m["cote"]
        n = m["images"]
        mesures = list(range(0, len(parts), PAS_MESURE)) if m["arcs"] else []
        if mesures and mesures[-1] != len(parts) - 1:
            mesures.append(len(parts) - 1)
        lieux = np.arange(n, dtype=float)  # où en est le trajet à chaque image du film
        faites, temps, cles = {"image": 0, "cle": 0}, {"image": 0.0, "cle": 0.0}, []
        debut = time.monotonic()
        peintre = await asyncio.shield(self.peintre)
        boucle = asyncio.get_running_loop()
        vue: list = [None, None]  # pendant une pause, rien ne change
        pouls = m.get("pouls") or [(0.0, 0.0)] * n  # ce que la musique ajoute à la dérive, image par image

        async def basse(lieu: float, pousse: tuple[float, float] = (0.0, 0.0)) -> np.ndarray:
            depart = time.monotonic()
            k = min(int(lieu), len(parts) - 1)
            suite = parts[min(k + 1, len(parts) - 1)]
            ici = [round(a + (b - a) * (lieu - k), 6) for a, b in zip(parts[k], suite, strict=True)]
            if vue[0] != (ici, pousse):
                idees = [i | {"poids": w, "u": i["u"] + pousse[0], "v": i["v"] + pousse[1]} for i, w in zip(m["idees"], ici, strict=True) if w > 0 or "zone" in i]
                etat = {"idees": idees} | {c: m[c] for c in ("variete", "derive", "couleurs", "teinte") if c in m}
                pixels, _ = await boucle.run_in_executor(self.fil, peintre.dessine, etat, 256)
                vue[:] = (ici, pousse), tableau(pixels, 256)
            temps["image"] += time.monotonic() - depart
            faites["image"] += 1
            return vue[1]

        async def details(image: np.ndarray) -> np.ndarray:
            """Ce que le grand modèle ajoute à cette image."""
            depart = time.monotonic()
            pixels, source = np.dstack([image, np.full(image.shape[:2], 255, np.uint8)]).tobytes(), 256
            for taille in [t for t in COTES if 256 < t <= cote]:
                pixels, source = await self.affineur.rend(pixels, source, taille, self.muet), taille
            temps["cle"] += time.monotonic() - depart
            faites["cle"] += 1
            return await asyncio.to_thread(sans_teinte, tableau(pixels, cote) - agrandit(image, cote))

        async def point() -> None:
            restent = {"image": len(mesures) + n - faites["image"], "cle": len(cles) - faites["cle"]}
            # En HD, on ne sait combien de clés il faudra, et leur durée, qu'après les avoir placées.
            connu = not hd or faites["cle"] > 1
            reste = sum(q * temps[g] / faites[g] for g, q in restent.items() if q and faites[g]) if connu else None
            passe = time.monotonic() - debut
            await self.annonce(etat="cours", part=passe / (passe + reste) if connu else 0.0, reste=reste)

        if mesures:
            cumul, avant = [0.0], (await basse(0)).astype(np.int16)
            for k in mesures[1:]:
                image = (await basse(k)).astype(np.int16)
                cumul.append(cumul[-1] + np.abs(image - avant).mean())
                avant = image
                if not hd:
                    await point()
            lieux = repartit(n, m["arcs"], mesures, cumul)
        if not hd:
            for k in range(n):
                yield octets(agrandit(await basse(lieux[k], pouls[k]), cote))
                if k % 5 == 0:
                    await point()
            return
        with tempfile.TemporaryFile() as fichier:  # dix minutes de film feraient 3 Go en mémoire
            basses = np.memmap(fichier, np.uint8, "w+", shape=(n, 256, 256, 3))
            cumul = np.zeros(n)
            for k in range(n):
                basses[k] = await basse(lieux[k], pouls[k])
                if k:
                    cumul[k] = cumul[k - 1] + np.abs(basses[k].astype(np.int16) - basses[k - 1]).mean()
            cles += place_cles(cumul)
            a, da = 0, await details(basses[0])
            yield octets(agrandit(basses[0], cote) + da)
            for b in cles[1:]:
                db = await details(basses[b])
                for k in range(a + 1, b + 1):
                    x = (cumul[k] - cumul[a]) / ((cumul[b] - cumul[a]) or 1)
                    yield await asyncio.to_thread(compose, basses[k], basses[a], basses[b], da, db, x, cote)
                a, da = b, db
                await point()

    @staticmethod
    async def muet(_: float) -> None:
        pass
