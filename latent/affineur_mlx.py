"""Rendu HD : redessine une image 256x256 en 512x512 avec FLUX.2 klein. Lancé par affineur.py, dans son propre environnement.

On lui montre l'image et on lui demande de la restaurer, sans dire ce qu'elle représente : il garde la personne, la pose
et les hybrides. Partir de l'image bruitée avec le prompt, l'autre méthode, change la personne.

Entrée : des messages (genre, numéro), suivis de pixels RGBA pour 'G'. 'X' annule. Sortie : (numéro, taille), puis RGBA.
"""

import os
import queue
import struct
import sys
import tempfile
import threading
import traceback
from pathlib import Path

os.environ["TQDM_DISABLE"] = "1"
# La sortie standard ne porte que les images : tout le reste part dans le terminal.
sortie = os.fdopen(os.dup(1), "wb")
os.dup2(2, 1)

import mlx.core as mx
from mflux.models.flux2.variants.edit.flux2_klein_edit import Flux2KleinEdit
from PIL import Image

COTE, ETAPES = 512, 2
CONSIGNE = (
    "Restore this low-resolution image into a sharp, highly detailed version. "
    "Keep the same subject, face, pose, colors, lighting and composition."
)
MESSAGE, REPONSE = struct.Struct("<cI"), struct.Struct("<II")


class Annule(Exception):
    pass


class Veilleur:
    en_cours = annule = 0

    def call_in_loop(self, **_):
        if self.annule >= self.en_cours:
            raise Annule


def main() -> None:
    modele = Flux2KleinEdit(model_path=str(Path(__file__).resolve().parent.parent / "affineur"))
    # La consigne ne change jamais : on l'encode une fois, puis on libère l'encodeur de texte (2 Go).
    encodee = modele._encode_prompt_pair(prompt=CONSIGNE, negative_prompt=" ", guidance=1.0)
    mx.eval([x for x in encodee if x is not None])
    modele._encode_prompt_pair = lambda **_: encodee
    modele.text_encoder = None
    mx.clear_cache()
    veilleur, travaux = Veilleur(), queue.Queue()
    modele.callbacks.register(veilleur)

    def ecoute() -> None:
        entree = sys.stdin.buffer
        while len(tete := entree.read(MESSAGE.size)) == MESSAGE.size:
            genre, numero = MESSAGE.unpack(tete)
            if genre == b"X":
                veilleur.annule = max(veilleur.annule, numero)
            else:
                travaux.put((numero, entree.read(256 * 256 * 4)))
        os._exit(0)  # le serveur est parti

    threading.Thread(target=ecoute, daemon=True).start()
    with tempfile.TemporaryDirectory() as dossier:
        chemin = Path(dossier) / "source.png"
        while True:
            veilleur.en_cours, pixels = travaux.get()
            donnees = b""
            try:
                if veilleur.annule < veilleur.en_cours:
                    Image.frombytes("RGBA", (256, 256), pixels).convert("RGB").save(chemin)
                    image = modele.generate_image(
                        seed=1, prompt=CONSIGNE, num_inference_steps=ETAPES, height=COTE, width=COTE, guidance=1.0,
                        image_paths=[chemin],
                    ).image
                    donnees = image.convert("RGBA").tobytes()
            except Annule:
                pass
            except Exception:
                traceback.print_exc()
            sortie.write(REPONSE.pack(veilleur.en_cours, len(donnees)) + donnees)
            sortie.flush()


if __name__ == "__main__":
    main()
