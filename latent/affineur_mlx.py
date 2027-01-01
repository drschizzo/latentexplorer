"""Rendu HD : redessine une image en plus grand avec FLUX.2 klein. Lancé par affineur.py, dans son propre environnement.

On lui montre l'image et on lui demande de la restaurer, sans dire ce qu'elle représente : il garde la personne, la pose
et les hybrides. Partir de l'image bruitée avec le prompt, l'autre méthode, change la personne.

Entrée : (genre, numéro, côté de la source, côté voulu), suivis de pixels RGBA pour 'G'. 'X' annule.
Sortie : ('P', numéro, avancement en millièmes), puis ('R', numéro, taille) et les pixels RGBA, ou ('E', numéro, taille) et
la raison de l'échec.

Mesures (M1 Max) : 512 en 5 s, 1024 en 22 s, 1536 en 67 s. En 2048 d'un seul tenant, plus de 4 minutes ; par morceaux
raccordés, les détails se dédoublent.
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

ETAPES = 2
CONSIGNE = (
    "Restore this low-resolution image into a sharp, highly detailed version. "
    "Keep the same subject, face, pose, colors, lighting and composition."
)
DEMANDE, REPONSE = struct.Struct("<cIII"), struct.Struct("<cII")  # les mêmes que dans affineur.py


class Annule(Exception):
    pass


def envoie(genre: bytes, numero: int, n: int, donnees: bytes = b"") -> None:
    sortie.write(REPONSE.pack(genre, numero, n) + donnees)
    sortie.flush()


class Veilleur:
    """mflux l'appelle après chaque étape : c'est là qu'on annonce l'avancement et qu'on peut s'arrêter."""

    en_cours = annule = faites = 0

    def call_in_loop(self, **_):
        if self.annule >= self.en_cours:
            raise Annule
        self.faites += 1
        envoie(b"P", self.en_cours, 1000 * self.faites // (ETAPES + 1))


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
        while len(tete := entree.read(DEMANDE.size)) == DEMANDE.size:
            genre, numero, source, cote = DEMANDE.unpack(tete)
            if genre == b"X":
                veilleur.annule = max(veilleur.annule, numero)
            else:
                travaux.put((numero, source, cote, entree.read(source * source * 4)))
        os._exit(0)  # le serveur est parti

    threading.Thread(target=ecoute, daemon=True).start()
    with tempfile.TemporaryDirectory() as dossier:
        chemin = Path(dossier) / "source.png"
        while True:
            veilleur.en_cours, source, cote, pixels = travaux.get()
            veilleur.faites = 0
            donnees = b""
            try:
                if veilleur.annule < veilleur.en_cours:
                    Image.frombytes("RGBA", (source, source), pixels).convert("RGB").save(chemin)
                    image = modele.generate_image(
                        seed=1, prompt=CONSIGNE, num_inference_steps=ETAPES, height=cote, width=cote, guidance=1.0,
                        image_paths=[chemin],
                    ).image
                    donnees = image.convert("RGBA").tobytes()
            except Annule:
                pass
            except Exception as erreur:
                traceback.print_exc()
                raison = (str(erreur) or type(erreur).__name__).encode()
                envoie(b"E", veilleur.en_cours, len(raison), raison)
                continue
            envoie(b"R", veilleur.en_cours, len(donnees), donnees)


if __name__ == "__main__":
    main()
