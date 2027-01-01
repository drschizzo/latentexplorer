"""Les images de la page d'explications, toutes calculées par les vrais modèles.

    .venv/bin/python outils/explications.py            petit modèle
    .venv-hd/bin/python outils/explications.py hd      modèle HD, à lancer ensuite : il part d'une image du premier
    .venv/bin/python outils/explications.py mesures    compare les images HD à l'original
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
SORTIE = RACINE / "page" / "explications" / "images"
T = {
    "tigre": "portrait of a tiger, close-up, dark background",
    "pharaon": "golden pharaoh mask, blue stripes, black background",
    "statue": "classical marble statue head, museum light",
    "androide": "portrait of an android, white porcelain face, visible circuits",
    "phare": "a lighthouse on a cliff at sunset, oil painting",
    "renard": "a red fox in fresh snow, soft morning light",
    "court": "a tiger",
    "long": "a classical marble statue head of a young man with curly hair, seen from the front, soft museum light, grey background",
}
PLAN = [("tigre", -0.3, -0.3), ("pharaon", 0.3, -0.3), ("androide", -0.3, 0.3), ("statue", 0.3, 0.3)]


def planche(images, colonnes, cote, nom):
    lignes = math.ceil(len(images) / colonnes)
    o = Image.new("RGB", (colonnes * cote, lignes * cote))
    for k, i in enumerate(images):
        o.paste(i.resize((cote, cote), Image.LANCZOS), (k % colonnes * cote, k // colonnes * cote))
    o.save(SORTIE / nom, quality=82)


def petit():
    import torch

    from latent.chemins import MODELE
    from latent.peintre import Peintre, TextKV, bruit
    p = Peintre(MODELE, True)

    def scene(parts, variete=0.4, derive=0.2):
        return {"idees": [{"texte": T[n], "graine": g, "u": u, "v": v, "poids": w} for n, g, u, v, w in parts], "variete": variete, "derive": derive}

    def dessine(parts, **k):
        return Image.frombytes("RGBA", (256, 256), p.dessine(scene(parts, **k))[0]).convert("RGB")

    un = lambda n, g=1, u=0.8, v=0.8, w=1.0: (n, g, u, v, w)  # noqa: E731
    # Mélanger dans le modèle, de l'un à l'autre
    fondu = [dessine([un("tigre", w=1 - k / 20), un("pharaon", w=k / 20)] if 0 < k < 20 else [un("tigre" if k == 0 else "pharaon")]) for k in range(21)]
    planche(fondu, 7, 256, "fondu.jpg")
    fondu[9].save(SORTIE / "hybride-256.png")
    # Le plan à quatre idées, avec la formule de l'application
    n, images = 17, []
    for y in range(n):
        for x in range(n):
            ici = (x / (n - 1) - 0.5, y / (n - 1) - 0.5)
            w = [((a - ici[0]) ** 2 + (b - ici[1]) ** 2 + 1e-5) ** -2 for _, a, b in PLAN]
            images.append(dessine([un(i[0], w=q / sum(w)) for i, q in zip(PLAN, w) if q / sum(w) > 0.004]))
    planche(images, n, 160, "plan.jpg")
    # Du bruit à l'image : l'état et ce que le modèle devine, à chaque passage
    trajets = {}
    for nom in ("renard", "phare", "tigre"):
        texte, z = p.melange(scene([un(nom)]))
        z = z.to(p.g.device, p.g.dtype)
        niveaux, etats = p.g.sampling["levels"], []
        for t, t2 in zip(niveaux, niveaux[1:]):
            v = p.g.model.at(t)(z, z.new_full((1,), t, dtype=torch.float32), texte).to(z.dtype)
            etats.append((z, z - t * v))
            z = z + (t2 - t) * v
        trajets[nom] = [*etats, (z, z)]
    tous = torch.cat([z for l in trajets.values() for z in (l[-1][0],)]).float().cpu().permute(0, 2, 3, 1).reshape(-1, 128)
    moyenne, axes = tous.mean(0), torch.linalg.svd(tous - tous.mean(0), full_matrices=False)[2][:3]
    echelle = ((tous - moyenne) @ axes.T).abs().quantile(0.97, 0)
    image = lambda z: Image.fromarray(p.g.decode(z)[0].permute(1, 2, 0).cpu().numpy())  # noqa: E731
    with torch.no_grad():
        for nom, l in trajets.items():
            planche([image(z) for z, _ in l] + [image(x) for _, x in l], 4, 256, f"passes-{nom}.jpg")
            o = Image.new("RGB", (64, 16))
            for k, (z, _) in enumerate(l):
                c = ((z[0].float().cpu().permute(1, 2, 0) - moyenne) @ axes.T / echelle).clamp(-1, 1)
                o.paste(Image.fromarray(((c + 1) * 127.5).byte().numpy()), (k * 16, 0))
            o.save(SORTIE / f"grille-{nom}.png")
    # Les versions : graine sans et avec variété, puis la dérive sur son tore
    planche([dessine([un("phare", g)], variete=v) for v in (0, 1) for g in range(1, 7)], 6, 192, "versions.jpg")
    planche([dessine([un("phare", 1, x / 10 * 2 * math.pi, y / 10 * 2 * math.pi)], derive=0.6) for y in range(10) for x in range(10)], 10, 160, "derive.jpg")
    # Additionner les textes mot à mot, la méthode rejetée, contre les mettre côte à côte
    from tiny_image_gen import flow
    sommes, cotes = [], []
    for w in (0.3, 0.4, 0.5, 0.6, 0.7):
        a, b = p.encode(T["court"], 32), p.encode(T["long"], 32)
        masque = torch.arange(32)[None] < len(p.jetons(T["long"]))
        somme = TextKV((1 - w) * a.k + w * b.k, (1 - w) * a.v + w * b.v, masque.to(a.k.device))
        with torch.no_grad():
            z = bruit(1, 0.8, 0.8, 0.2).to(p.g.device, p.g.dtype)
            sommes.append(image(flow.sample(p.g.model, z, somme, levels=p.g.sampling["levels"])))
        cotes.append(dessine([un("court", w=1 - w), un("long", w=w)], variete=0))
    planche(sommes + cotes, 5, 224, "addition.jpg")
    # Les 128 nombres de chacune des 256 cases, une case par ligne
    nombres = trajets["tigre"][-1][0][0].float().cpu().reshape(128, 256).T
    Image.fromarray((nombres / 3 * 127.5 + 127.5).clamp(0, 255).byte().numpy()).save(SORTIE / "latent-tigre.png")


def hd():
    import gc

    import mlx.core as mx
    from mflux.models.flux2.variants.edit.flux2_klein_edit import Flux2KleinEdit
    from mflux.models.flux2.variants.txt2img.flux2_klein import Flux2Klein
    consigne = ("Restore this low-resolution image into a sharp, highly detailed version. "
                "Keep the same subject, face, pose, colors, lighting and composition.")
    source = SORTIE / "hybride-256.png"
    m = Flux2KleinEdit(model_path=str(RACINE / "affineur"))

    class Temoin:
        """Garde l'état du calcul après chaque passage."""
        etats, actif = [], False

        def call_before_loop(self, latents, **_):
            if self.actif:
                self.etats.append(latents)

        def call_in_loop(self, latents, **_):
            if self.actif:
                self.etats.append(latents)

    temoin = Temoin()
    m.callbacks.register(temoin)
    rend = lambda chemin, cote, graine=1: m.generate_image(  # noqa: E731
        seed=graine, prompt=consigne, num_inference_steps=2, height=cote, width=cote, guidance=1.0, image_paths=[chemin]).image.convert("RGB")
    temoin.actif = True
    i512 = rend(source, 512)
    temoin.actif = False
    etats = []
    for l in temoin.etats:
        d = m.vae.decode_packed_latents(l.reshape(1, 32, 32, -1).transpose(0, 3, 1, 2), tiling_config=None)
        d = np.array(d.astype(mx.float32)).squeeze()
        etats.append(Image.fromarray(((d.transpose(1, 2, 0) + 1) * 127.5).clip(0, 255).astype(np.uint8)))
    planche(etats, len(etats), 384, "hd-passes.jpg")
    i512.save("/tmp/latent-512.png")
    i512.save(SORTIE / "hybride-512.jpg", quality=90)
    i1024 = rend("/tmp/latent-512.png", 1024)
    i1024.save("/tmp/latent-1024.png")
    i1024.save(SORTIE / "hybride-1024.jpg", quality=88)
    rend("/tmp/latent-1024.png", 1536).save(SORTIE / "hybride-1536.jpg", quality=86)
    graines = [i512] + [rend(source, 512, g) for g in (2, 3, 4)]
    planche(graines, 4, 512, "hd-graines.jpg")
    del m
    gc.collect()
    mx.clear_cache()
    t = Flux2Klein(model_path=str(RACINE / "affineur"))
    sans = [t.generate_image(seed=g, prompt="a tiger wearing a golden pharaoh headdress with blue stripes, portrait, close-up, dark background",
                             num_inference_steps=4, height=512, width=512, guidance=1.0).image.convert("RGB") for g in (1, 2)]
    planche(sans, 2, 384, "hd-sans-reference.jpg")


def mesures():
    """Ce que le modèle HD garde et ce qu'il invente. Il déplace aussi un peu l'image : on cherche de combien."""
    petite = Image.open(SORTIE / "hybride-256.png").convert("RGB")
    planche_ = Image.open(SORTIE / "hd-graines.jpg")
    graines = [planche_.crop((k * 512, 0, k * 512 + 512, 512)) for k in range(4)]
    sans = Image.open(SORTIE / "hd-sans-reference.jpg")
    bord = lambda i: np.asarray(i.convert("L"), float)[16:-16, 16:-16].ravel()  # noqa: E731
    reduit = lambda i: i.resize((256, 256), Image.BOX)  # noqa: E731
    accord = lambda i: float(np.corrcoef(bord(i), bord(petite))[0, 1])  # noqa: E731

    def bouge(i, sx, sy, dx, dy):
        return i.transform((256, 256), Image.AFFINE, (sx, 0, 128 - 128 * sx + dx, 0, sy, 128 - 128 * sy + dy), Image.BICUBIC)

    def recale(i):
        p, pas, mieux = [1, 1, 0, 0], [0.02, 0.02, 4, 4], accord(i)
        while pas[2] > 0.1:
            trouve = False
            for axe in range(4):
                for sens in (-1, 1):
                    q = list(p)
                    q[axe] += sens * pas[axe]
                    if (v := accord(bouge(i, *q))) > mieux:
                        mieux, p, trouve = v, q, True
            if not trouve:
                pas = [x / 2 for x in pas]
        return mieux, p

    un = reduit(graines[0])
    un.save(SORTIE / "hd-reduite.png")
    for nom, i in (("hd-ecart.png", un), ("hd-ecart-recale.png", bouge(un, *recale(un)[1]))):
        d = np.abs(np.asarray(i, float) - np.asarray(petite, float)).mean(2)
        Image.fromarray((d * 2).clip(0, 255).astype(np.uint8)).save(SORTIE / nom)
    dispersion = np.array([np.asarray(g, float) for g in graines]).std(0).mean(2)
    Image.fromarray((dispersion * 4).clip(0, 255).astype(np.uint8)).save(SORTIE / "hd-dispersion.jpg", quality=88)
    print(json.dumps({
        "avec l'image": [[round(accord(i), 2), round(recale(i)[0], 2), [round(float(x), 3) for x in recale(i)[1]]] for i in map(reduit, graines)],
        "sans l'image": [[round(accord(i), 2), round(recale(i)[0], 2)] for i in (reduit(sans.crop((k * 384, 0, k * 384 + 384, 384))) for k in (0, 1))],
    }, ensure_ascii=False))


{"hd": hd, "mesures": mesures}.get("".join(sys.argv[1:]), petit)()
