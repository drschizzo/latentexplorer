"""Les images de la page d'explications, toutes calculées par les vrais modèles.

    .venv/bin/python outils/explications.py            petit modèle : le mélange, les versions, la dérive
    .venv/bin/python outils/explications.py creation   petit modèle : forme et matière, peinture, évolution, musique (demande Node)
    .venv/bin/python outils/explications.py attention  petit modèle : ce que chaque couche lit de chaque prompt (demande Node)
    .venv-hd/bin/python outils/explications.py hd      modèle HD, à lancer ensuite : il part d'une image du premier
    .venv/bin/python outils/explications.py mesures    compare les images HD à l'original
"""
import hashlib
import itertools
import json
import math
import subprocess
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
}
FORMES = [  # une forme, une matière
    ("a grand piano, studio photo on a plain white background", "an object made of green moss and ferns, product photo, white background"),
    ("a wooden armchair, studio photo on a plain white background", "a faceted blue crystal perfume bottle, studio photo on a plain white background"),
    ("a glass teapot full of flowers, studio photo", "a small robot made of brass, 3d render"),
]
PEINTS = ["a hot air balloon, red and yellow, photo", "a grand piano, photo"]
CROQUIS = [T["phare"], "a field of lavender under a blue sky, photo"]
PLAN = [("tigre", -0.3, -0.3), ("pharaon", 0.3, -0.3), ("androide", -0.3, 0.3), ("statue", 0.3, 0.3)]


def planche(images, colonnes, cote, nom):
    lignes = math.ceil(len(images) / colonnes)
    o = Image.new("RGB", (colonnes * cote, lignes * cote))
    for k, i in enumerate(images):
        o.paste(i.resize((cote, cote), Image.LANCZOS), (k % colonnes * cote, k // colonnes * cote))
    o.save(SORTIE / nom, quality=82)


def image_de(peintre, scene):
    return Image.frombytes("RGBA", (256, 256), peintre.dessine(scene)[0]).convert("RGB")


def petit():
    import torch

    from latent import passe
    from latent.chemins import MODELE
    from latent.peintre import Peintre, TextKV, bruit
    p = Peintre(MODELE, True)

    def scene(parts, variete=0.4, derive=0.2):
        return {"idees": [{"texte": T[n], "graine": g, "u": u, "v": v, "poids": w} for n, g, u, v, w in parts], "variete": variete, "derive": derive}

    def dessine(parts, **k):
        return image_de(p, scene(parts, **k))

    un = lambda n, g=1, u=0.8, v=0.8, w=1.0: (n, g, u, v, w)  # noqa: E731
    # Mélanger dans le modèle, de l'un à l'autre
    fondu = [dessine([un("tigre", w=1 - k / 20), un("pharaon", w=k / 20)] if 0 < k < 20 else [un("tigre" if k == 0 else "pharaon")]) for k in range(21)]
    planche(fondu, 7, 256, "fondu.jpg")
    fondu[11].save(SORTIE / "hybride-256.png")
    # Le plan à quatre idées, avec la formule de l'application
    n, images = 17, []
    for y in range(n):
        for x in range(n):
            ici = (x / (n - 1) - 0.5, y / (n - 1) - 0.5)
            w = [((a - ici[0]) ** 2 + (b - ici[1]) ** 2 + 1e-5) ** -2 for _, a, b in PLAN]
            images.append(dessine([un(i[0], w=q / sum(w)) for i, q in zip(PLAN, w) if q / sum(w) > 0.004]))
    planche(images, n, 224, "plan.jpg")
    planche([i for k, i in enumerate(images) if k // n % 2 == 0 and k % n % 2 == 0], n // 2 + 1, 96, "plan-fond.jpg")
    # L'espace en volume, puis à plat, comme dans figures.js : les six idées, et le mélange au milieu de chacune des 15 paires
    noms, r, z = ("tigre", "pharaon", "statue", "androide", "phare", "renard"), 0.42, 0.28
    rond = lambda a, z: (r * math.sin(a), -r * math.cos(a), z)  # noqa: E731
    volume = [rond(2 * math.pi * k / 3, -z) for k in range(3)] + [rond(2 * math.pi * (k + 0.5) / 3, z) for k in range(3)]
    images = [dessine([un(i)]) for i in noms]
    for places in (volume, [rond(math.pi * k / 3, 0) for k in range(6)]):
        for a, b in itertools.combinations(range(6), 2):
            milieu = [(u + v) / 2 for u, v in zip(places[a], places[b])]
            w = [(math.dist(i, milieu) ** 2 + 1e-5) ** -2 for i in places]
            images.append(dessine([un(i, w=q / sum(w)) for i, q in zip(noms, w) if q / sum(w) > 0.004]))
    planche(images, 6, 128, "espace.jpg")
    # Du bruit à l'image : l'état et ce que le modèle devine, à chaque passage
    trajets = {}
    for nom in ("renard", "phare", "tigre", "hybride"):
        texte, z, _ = p.melange(scene([un("tigre", w=0.45), un("pharaon", w=0.55)] if nom == "hybride" else [un(nom)]))
        z = z.to(p.g.device, p.g.dtype)
        niveaux, etats = p.g.sampling["levels"], []
        for t, t2 in zip(niveaux, niveaux[1:]):
            with torch.no_grad():
                v = passe.passe(p.g.model.at(t), z, t, texte).to(z.dtype)
            etats.append((z, z - t * v))
            z = z + (t2 - t) * v
        trajets[nom] = [*etats, (z, z)]
    tous = torch.cat([z for nom, l in trajets.items() if nom != "hybride" for z in (l[-1][0],)]).float().cpu().permute(0, 2, 3, 1).reshape(-1, 128)
    moyenne, axes = tous.mean(0), torch.linalg.svd(tous - tous.mean(0), full_matrices=False)[2][:3]
    echelle = ((tous - moyenne) @ axes.T).abs().quantile(0.97, 0)
    image = lambda z: Image.fromarray(p.g.decode(z)[0].permute(1, 2, 0).cpu().numpy())  # noqa: E731
    with torch.no_grad():
        for nom, l in trajets.items():
            if nom != "hybride":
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
    for w in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7):
        a, b = p.encode(T["court"], 32), p.encode(T["pharaon"], 32)
        masque = torch.arange(32)[None] < len(p.jetons(T["pharaon"]))
        somme = TextKV((1 - w) * a.k + w * b.k, (1 - w) * a.v + w * b.v, masque.to(a.k.device))
        with torch.no_grad():
            z = bruit(1, 0.8, 0.8, 0.2).to(p.g.device, p.g.dtype)
            sommes.append(image(flow.sample(p.g.model, z, somme, levels=p.g.sampling["levels"])))
        cotes.append(dessine([un("court", w=1 - w), un("pharaon", w=w)], variete=0))
    planche(sommes + cotes, 7, 224, "addition.jpg")
    # Les 128 nombres de chacune des 256 cases, une case par ligne
    nombres = trajets["tigre"][-1][0][0].float().cpu().reshape(128, 256).T
    Image.fromarray((nombres / 3 * 127.5 + 127.5).clamp(0, 255).byte().numpy()).save(SORTIE / "latent-tigre.png")


def scenes_de_la_page():
    """Le texte JSON des scènes de `page/explications/essais.js`, donc du code de la page."""
    code = "import('./page/explications/essais.js').then(m => console.log(JSON.stringify(m.scenes())))"
    return subprocess.run(["node", "-e", code], cwd=RACINE, capture_output=True, text=True, check=True).stdout.strip()


def idee(texte, poids=1.0, **plus):
    return {"texte": texte, "graine": 1, "u": 0.8, "v": 0.8, "poids": poids, **plus}


def creation():
    """Ce qu'on fait à partir des idées."""
    from latent import peintre
    from latent.chemins import MODELE
    p = peintre.Peintre(MODELE, True)
    scenes = scenes_de_la_page()
    e = json.loads(scenes)

    def dessine(*idees, **plus):
        return image_de(p, {"idees": list(idees), "variete": 0.3, "derive": 0.2, **plus})

    # Forme et matière : chaque idée seule, le mélange ordinaire, puis de 0 à 6 couches pour la forme
    images, normal = [], peintre.FORME
    for forme, matiere in FORMES:
        images += [dessine(idee(forme)), dessine(idee(matiere)), dessine(idee(forme, 0.5), idee(matiere, 0.5))]
        for peintre.FORME in range(peintre.COUCHES + 1):
            images.append(dessine(idee(forme, 0.5, effet=(1, 0.02)), idee(matiere, 0.5, effet=(0.02, 1))))
        peintre.FORME = normal
    planche(images, 10, 256, "forme.jpg")
    # Peindre : une montgolfière, puis un piano, à 63 endroits de la lavande, puis un croquis de plus en plus suivi
    planche([dessine(idee(CROQUIS[1]), idee(t, 0.0, zone=z)) for t in PEINTS for z in e["zones"]], 9, 176, "pinceau.jpg")
    planche([dessine(idee(t), couleurs=e["croquis"], teinte=f) for t in CROQUIS for f in e["forces"]], len(e["forces"]), 256, "croquis.jpg")
    # L'évolution et la musique
    planche([image_de(p, {"idees": i, "variete": 0.4, "derive": 0.2}) for i in e["lignee"]], 7, 192, "lignee.jpg")
    planche([dessine({**idee(T["phare"]), "u": 0.8 + u, "v": 0.8 + v}, derive=0.6) for u, v in e["pouls"]], 9, 192, "musique.jpg")
    # Un test vérifie que ces images sont encore celles que le code de la page demanderait.
    (SORTIE / "scenes.txt").write_text(hashlib.sha256(scenes.encode()).hexdigest() + "\n")


def attention():
    """Pour trois scènes, et chacune des 3 × 6 couches d'attention : la part de son attention que chaque case donne à chacun des
    deux prompts, en millièmes, moyennée sur les 16 têtes. Le reste va aux cases de l'image."""
    import tiny_image_gen.model as modele

    from latent.chemins import MODELE
    from latent.peintre import Peintre
    p, lus, vraie = Peintre(MODELE, True), [], modele.attend
    zone = json.loads(scenes_de_la_page())["zones"][2 * 9 + 4]

    def attend(q, k, v, masque):
        if q.shape[2] == 256:  # une couche de l'image, pas l'encodage d'un prompt
            scores = q.float().unflatten(1, (8, 2)) @ k.float()[:, :, None].transpose(-1, -2) / 8
            biais = masque.float().view(1, 1, 2, 256, -1) if masque.shape[2] > 1 else masque.float()[:, :, None]
            lus.append((scores + biais).softmax(-1).mean((0, 1, 2)).cpu())
        return vraie(q, k, v, masque)

    modele.attend = attend
    piano, mousse = FORMES[0]
    sujets = [[idee(T["tigre"], 0.45), idee(T["pharaon"], 0.55)], [idee(piano, 0.5, effet=(1, 0.02)), idee(mousse, 0.5, effet=(0.02, 1))],
              [idee(CROQUIS[1]), idee(PEINTS[0], 0.0, zone=zone)]]
    images, mesures = [], []
    for idees in sujets:
        lus.clear()
        images.append(image_de(p, {"idees": idees, "variete": 0.3, "derive": 0.2}))
        n, total = (len(p.jetons(i["texte"])) for i in idees), 0
        bornes = [(total, total := total + k) for k in n]
        mesures.append([[(a[:, x:y].sum(1) * 1000).round().int().tolist() for x, y in bornes] for a in lus])
    planche(images, 3, 256, "attention.jpg")
    (SORTIE / "attention.json").write_text(json.dumps(mesures, separators=(",", ":")))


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
        etats, niveaux, actif = [], None, False

        def call_before_loop(self, latents, config, **_):
            if self.actif:
                self.niveaux = config.scheduler.sigmas.tolist()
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
    etats, l, t = [], temoin.etats, temoin.niveaux
    print("niveaux de bruit :", t)
    # Ce que le modèle devine à chaque passage : l'image au bout de la direction qu'il vient d'indiquer.
    devine = [a - (b - a) * (t[k] / (t[k + 1] - t[k])) for k, (a, b) in enumerate(zip(l, l[1:]))]
    for l in [*l, *devine, l[-1]]:
        d = m.vae.decode_packed_latents(l.reshape(1, 32, 32, -1).transpose(0, 3, 1, 2), tiling_config=None)
        d = np.array(d.astype(mx.float32)).squeeze()
        etats.append(Image.fromarray(((d.transpose(1, 2, 0) + 1) * 127.5).clip(0, 255).astype(np.uint8)))
    planche(etats, 3, 384, "hd-passes.jpg")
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
    sans = [t.generate_image(seed=g, prompt="portrait of a tiger with a golden metallic face, white fur on the cheeks, striped golden and blue pharaoh headdress, close-up, black background",
                             num_inference_steps=4, height=512, width=512, guidance=1.0).image.convert("RGB") for g in (1, 2)]
    planche(sans, 2, 384, "hd-sans-reference.jpg")


def mesures():
    """Ce que le modèle HD garde et ce qu'il invente. Il déplace aussi un peu l'image : on cherche de combien."""
    from latent.recalage import decalage, deplace
    petite = Image.open(SORTIE / "hybride-256.png").convert("RGB")
    planche_ = Image.open(SORTIE / "hd-graines.jpg")
    graines = [planche_.crop((k * 512, 0, k * 512 + 512, 512)) for k in range(4)]
    sans = Image.open(SORTIE / "hd-sans-reference.jpg")
    bord = lambda i: np.asarray(i.convert("L"), float)[16:-16, 16:-16].ravel()  # noqa: E731
    reduit = lambda i: i.resize((256, 256), Image.BOX)  # noqa: E731
    accord = lambda i: float(np.corrcoef(bord(i), bord(petite))[0, 1])  # noqa: E731

    def recale(i):
        """L'image remise en place, et le déplacement en pixels (décalage et étirement en x, puis en y)."""
        p = decalage(i, petite)
        return deplace(reduit(i), p), (p * 256).round(1).tolist()

    def sans_bord(ecarts):
        """Noircit la bande que le recalage découvre : l'écart n'y veut rien dire."""
        b = len(ecarts) // 40
        o = np.zeros_like(ecarts)
        o[b:-b, b:-b] = ecarts[b:-b, b:-b]
        return o

    un = reduit(graines[0])
    un.save(SORTIE / "hd-reduite.png")
    for nom, i in (("hd-ecart.png", un), ("hd-ecart-recale.png", recale(graines[0])[0])):
        d = sans_bord(np.abs(np.asarray(i, float) - np.asarray(petite, float)).mean(2))
        Image.fromarray((d * 2).clip(0, 255).astype(np.uint8)).save(SORTIE / nom)
    # Recalés d'abord : sinon le décalage propre à chaque essai passerait pour un détail inventé.
    dispersion = np.array([np.asarray(deplace(g, decalage(g, petite)), float) for g in graines]).std(0).mean(2)
    dispersion = sans_bord(dispersion)
    Image.fromarray((dispersion * 4).clip(0, 255).astype(np.uint8)).save(SORTIE / "hd-dispersion.jpg", quality=88)
    for nom, images in (("avec l'image", graines), ("sans l'image", [sans.crop((k * 384, 0, k * 384 + 384, 384)) for k in (0, 1)])):
        for i in images:
            droite, p = recale(i)
            print(f"{nom} : {accord(reduit(i)):.2f}, puis {accord(droite):.2f} après recalage de {p}")


{"creation": creation, "attention": attention, "hd": hd, "mesures": mesures}.get("".join(sys.argv[1:]), petit)()
