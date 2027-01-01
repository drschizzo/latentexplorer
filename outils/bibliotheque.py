"""Dessine une vignette par idée de idees.txt, et écrit ce que lit la page : bibliotheque.json et bibliotheque.jpg."""

import json
import sys
from pathlib import Path

import torch
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from latent.chemins import DONNEES, MODELE  # noqa: E402
from latent.peintre import Peintre  # noqa: E402

COLONNES, TAILLE = 12, 128


def lit() -> tuple[list[dict], list[dict]]:
    idees, voyages, categorie = [], [], ""
    for ligne in (DONNEES / "idees.txt").read_text().splitlines():
        if ligne.startswith("## "):
            categorie = ligne[3:].strip()
        elif "|" in ligne and not ligne.startswith("#"):
            nom, suite = (x.strip() for x in ligne.split("|", 1))
            if categorie == "= Voyages":
                voyages.append({"nom": nom, "idees": [x.strip() for x in suite.split(",")]})
            else:
                idees.append({"nom": nom, "texte": suite, "categorie": categorie})
    noms = [i["nom"] for i in idees]
    assert len(set(noms)) == len(noms), "deux idées ont le même nom"
    for v in voyages:
        for nom in v["idees"]:
            assert nom in noms, f"voyage « {v['nom']} » : idée inconnue « {nom} »"
        v["idees"] = [noms.index(n) for n in v["idees"]]
    return idees, voyages


def main() -> None:
    idees, voyages = lit()
    peintre = Peintre(MODELE, True)
    planche = Image.new("RGB", (COLONNES * TAILLE, -(-len(idees) // COLONNES) * TAILLE))
    for n, i in enumerate(idees):
        # Les réglages par défaut de la page, graine 1 : la vignette montre ce qu'on obtient en cliquant.
        e = {"idees": [{"texte": i["texte"], "x": 0, "y": 0, "z": 0, "graine": 1, "u": 0.8, "v": 0.8}], "variete": 0.4, "derive": 0.2}
        pixels, _ = peintre.dessine(e, [0, 0, 0], TAILLE)
        vignette = Image.frombytes("RGBA", (TAILLE, TAILLE), pixels).convert("RGB")
        planche.paste(vignette, (n % COLONNES * TAILLE, n // COLONNES * TAILLE))
    planche.save(DONNEES / "bibliotheque.jpg", quality=88)
    (DONNEES / "bibliotheque.json").write_text(json.dumps({"colonnes": COLONNES, "idees": idees, "voyages": voyages}, ensure_ascii=False))
    print(len(idees), "idées,", len(voyages), "voyages")


if __name__ == "__main__":
    main()
