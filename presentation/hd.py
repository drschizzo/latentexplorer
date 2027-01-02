"""Les trajets en HD : des images clés redessinées par le grand modèle, leurs détails ajoutés à toutes les autres (latent/film.py).
Chaque clé est gardée : on peut arrêter et reprendre. Tout en 512 d'abord, puis en 1024 ce qui est vu plein cadre.
    .venv/bin/python presentation/hd.py <dossier> <512 ou 1024> [monde, ou monde:dernière image]…"""
import asyncio
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent)]
import scenario as s  # noqa: E402
from latent.affineur import Affineur  # noqa: E402
from latent.film import agrandit, compose, place_cles, sans_teinte, tableau  # noqa: E402

dossier, COTE = Path(sys.argv[1]), int(sys.argv[2])


async def muet(_):
    pass


def tronçon(monde, a, b, x):
    """Les images de la clé a à la clé b, b comprise."""
    basses = np.load(dossier / f"{monde}-256.npy", mmap_mode="r")
    da, db = (np.load(dossier / f"cles/{monde}-{k}-{COTE}.npy").astype(np.float32) for k in (a, b))
    for k in range(a if a == 0 else a + 1, b + 1):
        image = compose(basses[k], basses[a], basses[b], da, db, x[k - a], COTE)
        Image.frombytes("RGB", (COTE, COTE), image).save(dossier / f"f/{monde}-{k:04d}.jpg", quality=96, subsampling=0)


async def main():
    (dossier / "cles").mkdir(exist_ok=True)
    affineur, debut = Affineur(), time.time()
    with ProcessPoolExecutor(3) as fils:
        for monde in sys.argv[3:] or list(s.SUITE):
            monde, _, derniere = monde.partition(":")
            basses = np.load(dossier / f"{monde}-256.npy", mmap_mode="r")
            cumul = np.cumsum([0] + [np.abs(basses[k].astype(np.int16) - basses[k - 1]).mean() for k in range(1, len(basses))])
            cles = place_cles(cumul)
            if derniere:
                cles = cles[: int(np.searchsorted(cles, int(derniere))) + 1]
            print(monde, len(cles), "clés", flush=True)
            for rang, k in enumerate(cles):
                if not (dossier / f"cles/{monde}-{k}-{COTE}.npy").exists():
                    pixels = np.dstack([basses[k], np.full((256, 256), 255, np.uint8)]).tobytes()
                    moyenne = dossier / f"cles/{monde}-{k}.rgba"
                    if not moyenne.exists():
                        moyenne.write_bytes(await affineur.rend(pixels, 256, 512, muet))
                    grand = moyenne.read_bytes()
                    if COTE > 512:
                        grand = await affineur.rend(grand, 512, COTE, muet)
                    details = sans_teinte(tableau(grand, COTE) - agrandit(basses[k], COTE))
                    np.save(dossier / f"cles/{monde}-{k}-{COTE}.npy", details.astype(np.float16))
                if rang:
                    a = cles[rang - 1]
                    fils.submit(tronçon, monde, a, k, (cumul[a : k + 1] - cumul[a]) / ((cumul[k] - cumul[a]) or 1))
                print(monde, rang + 1, len(cles), round(time.time() - debut), flush=True)
    affineur.arrete()
    print("fini", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
