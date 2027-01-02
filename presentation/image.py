"""Le film, image par image, à partir de ce que les autres scripts ont préparé.
    python3 presentation/image.py <dossier> prepare                       une fois le mur en HD
    python3 presentation/image.py <dossier> <sortie.mp4>                  le film
    python3 presentation/image.py <dossier> <sortie.jpg> 2.5 7 31.2       une planche d'instants, en secondes"""
import functools
import json
import math
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np
import scenario as s
from scipy.ndimage import gaussian_filter1d
from PIL import Image, ImageDraw, ImageFilter, ImageFont

cv2.setNumThreads(1)
W, H, M = 1080, 1350, s.MESURE
D = Path(sys.argv[1])
FOND = np.array([14, 14, 13], np.float32)  # RVB partout
BLANC, OR = (255, 250, 240), (255, 216, 74)
POLICE = "/System/Library/Fonts/Avenir Next.ttc"
SUPER = 2  # taille des textes et des masques avant réduction


def lisse(x):
    x = min(max(x, 0), 1)
    return x * x * x * (x * (6 * x - 15) + 10)


def rampe(t, a, b):
    return min(max((t - a) / (b - a), 0), 1)


# ── Les briques
@functools.lru_cache(8)
def trame(monde, k):
    x = cv2.imread(str(D / f"f/{monde}-{k:04d}.jpg"))
    if x is None:  # pas encore en HD
        return np.array(np.load(D / f"{monde}-256.npy", mmap_mode="r")[k])
    x = cv2.cvtColor(x, cv2.COLOR_BGR2RGB)
    b = x.shape[0] // 64  # le recalage laisse un liseré
    return np.ascontiguousarray(x[b:-b, b:-b])


@functools.lru_cache(4)
def lieux(monde):
    """Où est le curseur à chaque image. Tout près d'une idée, l'image ne change presque plus et le trajet file : on adoucit ce
    qui s'affiche, sinon la loupe et la frise font un bond à chaque idée."""
    x = np.load(D / f"{monde}-lieux.npy") / M
    return gaussian_filter1d(np.r_[2 * x[0] - x[60:0:-1], x, 2 * x[-1] - x[-2:-62:-1]], 11)[60:-60]


@functools.lru_cache(400)
def etages(chemin):
    """Une image et ses réductions par deux, pour la poser à n'importe quelle taille sans crénelage."""
    x = cv2.cvtColor(cv2.imread(str(chemin)), cv2.COLOR_BGR2RGB)
    l = [x]
    while l[-1].shape[0] > 16:
        l.append(cv2.resize(l[-1], None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA))
    return l


def masque(u, v, cote, rayon):
    """L'opacité d'un carré arrondi centré en 0, bords adoucis sur un pixel."""
    r = rayon * cote
    q = np.maximum(np.abs(u) - cote / 2 + r, 0), np.maximum(np.abs(v) - cote / 2 + r, 0)
    d = np.hypot(*q) - r + np.minimum(np.maximum(np.abs(u) - cote / 2 + r, np.abs(v) - cote / 2 + r), 0)
    return np.clip(0.5 - d, 0, 1)


def pose(toile, image, x, y, cote, rayon=0.08, ombre=0.0, opacite=1.0, bord=None, epais=0.0):
    """Pose une image carrée, centrée en (x, y), au sous-pixel près."""
    l = image if isinstance(image, list) else [image]
    src = next((i for i in reversed(l) if i.shape[0] >= cote), l[0])
    if src.shape[0] > 2 * cote:
        src = cv2.resize(src, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    demi = cote / 2 + epais + 2
    x0, x1, y0, y1 = max(0, int(x - demi)), min(W, int(x + demi) + 1), max(0, int(y - demi)), min(H, int(y + demi) + 1)
    if x0 >= x1 or y0 >= y1 or opacite <= 0:
        return
    k = src.shape[0] / cote
    A = np.array([[k, 0, (x0 + 0.5 - x + cote / 2) * k - 0.5], [0, k, (y0 + 0.5 - y + cote / 2) * k - 0.5]])
    p = cv2.warpAffine(src, A, (x1 - x0, y1 - y0), flags=(cv2.INTER_CUBIC if k < 1 else cv2.INTER_LINEAR) | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
    p = p * (1 - ombre) + FOND * ombre
    u, v = np.meshgrid(np.arange(x0, x1) + 0.5 - x, np.arange(y0, y1) + 0.5 - y)
    if bord is not None and epais > 0:
        b = (masque(u, v, cote + 2 * epais, rayon) * opacite)[..., None]
        toile[y0:y1, x0:x1] = toile[y0:y1, x0:x1] * (1 - b) + np.array(bord, np.float32) * b
    a = (masque(u, v, cote, rayon) * opacite)[..., None]
    toile[y0:y1, x0:x1] = toile[y0:y1, x0:x1] * (1 - a) + p * a


def ligne(toile, a, b, couleur, largeur, opacite):
    if opacite <= 0.01:
        return
    m = np.zeros((H, W), np.uint8)
    cv2.line(m, tuple(int(round(c * 16)) for c in a), tuple(int(round(c * 16)) for c in b), 255, max(1, int(round(largeur))), cv2.LINE_AA, 4)
    x, y, w, h = cv2.boundingRect(m)
    if w:
        q = (m[y:y + h, x:x + w].astype(np.float32) / 255 * opacite)[..., None]
        toile[y:y + h, x:x + w] = toile[y:y + h, x:x + w] * (1 - q) + np.array(couleur, np.float32) * q


@functools.lru_cache(300)
def texte(t, taille, couleur=BLANC, gras=True, halo=0.0):
    f = ImageFont.truetype(POLICE, taille * SUPER, index=2 if gras else 5)
    x0, y0, x1, y1 = f.getbbox(t, anchor="ls")
    b = int((taille * 0.6 + 6) * SUPER)
    im = Image.new("RGBA", (x1 - x0 + 2 * b, int(taille * 1.5 * SUPER) + 2 * b), (*couleur, 0))
    ImageDraw.Draw(im).text((im.width / 2, im.height / 2), t, font=f, fill=(*couleur, 255), anchor="mm")
    if halo:
        o = Image.new("RGBA", im.size, (0, 0, 0, 0))
        o.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(taille * 0.28 * SUPER)).point(lambda v: min(255, int(v * 2.2 * halo))))
        im = Image.alpha_composite(o, im)
    x = np.asarray(im.resize((im.width // SUPER, im.height // SUPER), Image.LANCZOS), np.float32)
    return x[..., :3], x[..., 3:] / 255


def ecrit(toile, t, x, y, taille, couleur=BLANC, gras=True, opacite=1.0, halo=0.0):
    if opacite <= 0:
        return
    c, a = texte(t, taille, couleur, gras, halo)
    h, w = a.shape[:2]
    fx, fy = x - w / 2, y - h / 2
    ix, iy = math.floor(fx), math.floor(fy)
    A = np.array([[1, 0, fx - ix], [0, 1, fy - iy]], np.float32)
    a = cv2.warpAffine(a, A, (w + 1, h + 1))[..., None] * opacite
    c = cv2.warpAffine(c, A, (w + 1, h + 1), borderMode=cv2.BORDER_REPLICATE)
    x0, y0, x1, y1 = max(0, ix), max(0, iy), min(W, ix + w + 1), min(H, iy + h + 1)
    if x0 < x1 and y0 < y1:
        a, c = a[y0 - iy:y1 - iy, x0 - ix:x1 - ix], c[y0 - iy:y1 - iy, x0 - ix:x1 - ix]
        toile[y0:y1, x0:x1] = toile[y0:y1, x0:x1] * (1 - a) + c * a


@functools.lru_cache(300)
def largeur(t, taille):
    return ImageFont.truetype(POLICE, taille, index=2).getlength(t)


def voile(toile, x, y, l, h, opacite):
    """Une pastille sombre sous une légende."""
    x0, x1, y0, y1 = max(0, int(x - l / 2 - 1)), min(W, int(x + l / 2 + 2)), max(0, int(y - h / 2 - 1)), min(H, int(y + h / 2 + 2))
    if x0 < x1 and y0 < y1:
        u, v = np.meshgrid(np.arange(x0, x1) + 0.5 - x, np.arange(y0, y1) + 0.5 - y)
        a = (np.clip(h / 2 - np.hypot(np.maximum(np.abs(u) - (l - h) / 2, 0), v) + 0.5, 0, 1) * opacite)[..., None]
        toile[y0:y1, x0:x1] = toile[y0:y1, x0:x1] * (1 - a) + FOND * a


def phrase(toile, t, m, debut, fin, y=1195, taille=76, couleur=BLANC):
    """Un texte du film, présent de la mesure `debut` à la mesure `fin`."""
    ecrit(toile, t, W / 2, y, taille, couleur, True, min(rampe(m, debut, debut + 0.15), 1 - rampe(m, fin - 0.18, fin)), 1.0)


# ── L'espace des visages
LIEUX = s.places("visages")
PAIRES = [(a, b) for a in range(8) for b in range(a + 1, 8) if b - a in (1, 7)]
LACET = (-0.25, 0.16)
ECHELLE = 740  # pixels par unité, une fois le recul fini
NOMS = [n for _, n in s.VISAGES] + ["Dragon"]
ARETES = [(a, a | b) for a in range(8) for b in (1, 2, 4) if not a & b]
COINS = np.array([[0.5 if n & b else -0.5 for b in (1, 2, 4)] for n in range(8)])


def rotation(lacet, tangage):
    c, d, e, f = math.cos(lacet), math.sin(lacet), math.cos(tangage), math.sin(tangage)
    return np.array([[1, 0, 0], [0, e, -f], [0, f, e]]) @ np.array([[c, 0, -d], [0, 1, 0], [d, 0, c]])


def espace(toile, n):
    m = n / M
    image = trame("visages", n)
    ou = lieux("visages")[n]
    point = s.curseur("visages", ou)
    # Le cadre : plein écran, puis un recul, puis on replonge dans l'image.
    plein, petit = H + 4.0, 320.0
    r = lisse(rampe(m, s.ESPACE - 0.1, s.ESPACE + 1.25)) * (1 - rampe(m, s.MONDES - 0.62, s.MONDES) ** 2.2)
    lentille = plein * (petit / plein) ** r
    echelle = lentille / petit * ECHELLE
    R = rotation(LACET[0] + LACET[1] * (m - s.ESPACE), 0.30)
    cible = point * (1 - 0.68 * r)
    focale = 2.1

    def ecran(p):
        x, y, z = R @ (np.asarray(p) - cible)
        k = focale / max(0.5, focale + z)
        return W / 2 + x * k * echelle, H / 2 - 62 * r + y * k * echelle, k, z

    if r > 0.002:
        halo = cv2.resize(cv2.GaussianBlur(cv2.resize(image, (54, 54), interpolation=cv2.INTER_AREA), (0, 0), 9), (H, H), interpolation=cv2.INTER_CUBIC)
        toile[:] = FOND + 0.11 * halo[:, (H - W) // 2:(H + W) // 2]
        coins = [ecran(c * 1.12) for c in COINS]
        for a, b in ARETES:
            ligne(toile, coins[a][:2], coins[b][:2], (236, 238, 234), 1, 0.13 * r)
        parts = s.parts(LIEUX, point)
        ici = ecran(point)
        for k in range(8):
            if parts[k] > 0.03:
                ligne(toile, ici[:2], ecran(LIEUX[k])[:2], OR, 1 + 7 * parts[k], 0.95)
        objets = [(ecran(LIEUX[k]), 180, 0.09, f"v-{k}", k) for k in range(8)]
        objets += [(ecran((LIEUX[a] + LIEUX[b]) / 2), 92, 0.5, f"v-{a}-{b}", None) for a, b in PAIRES]
        legendes = []
        for (x, y, k, z), cote, rayon, nom, rang in sorted(objets, key=lambda o: -o[0][3]):
            cote *= k * (echelle / ECHELLE) ** 0.8
            ombre = min(0.62, max(0, (z + 0.12) * 0.9))
            pose(toile, etages(D / f"isoles/{nom}.png"), x, y, cote, rayon, ombre)
            if rang is not None:
                legendes.append((NOMS[rang], x, y + cote / 2 + 20, (1 - 0.8 * ombre) * r))
        for nom, x, y, v in legendes:
            # Une légende s'efface quand la loupe passe sur elle.
            v *= rampe(max(abs(x - ici[0]) / 1.5, abs(y - ici[1] - 20)), lentille * 0.46, lentille * 0.62)
            ecrit(toile, nom, x, y, 26, BLANC, True, v, 1.0)
    pose(toile, image, *ecran(point)[:2], lentille, 0.07 * min(1, r * 3), bord=OR, epais=5 * min(1, r * 2))
    if r > 0.5:
        x, y = ecran(point)[:2]
        a = min(int(ou), len(s.VISAGES) - 2)
        b = a + 1  # les deux idées entre lesquelles on voyage
        pa = s.parts(LIEUX, point)
        pa = pa[a] / (pa[a] + pa[b])
        v = rampe(r, 0.6, 0.95)
        mots = [(f"{NOMS[a]} {100 * pa:.0f}%", 0.4 + 0.6 * pa), (f"{NOMS[b]} {100 - 100 * pa:.0f}%", 1 - 0.6 * pa)]
        larges = [largeur(t, 28) for t, _ in mots]
        gauche = x - (sum(larges) + 26) / 2
        voile(toile, x, y + lentille / 2 + 34, sum(larges) + 60, 46, 0.72 * v)
        ecrit(toile, mots[0][0], gauche + larges[0] / 2, y + lentille / 2 + 34, 28, OR, True, v * mots[0][1])
        ecrit(toile, mots[1][0], gauche + larges[0] + 26 + larges[1] / 2, y + lentille / 2 + 34, 28, OR, True, v * mots[1][1])
    phrase(toile, "Every image is a place.", m, 0.25, 1.95)
    phrase(toile, "Ideas are landmarks.", m, 2.55, 3.95, 1255)
    phrase(toile, "Everything in between exists.", m, 4.05, 5.6, 1255, 70)


# ── Les mondes, et leur frise
def mondes(toile, n):
    m = n / M
    debut = s.MONDES
    for monde in s.ORDRE:
        etapes = len(s.SUITE[monde]) - 1
        if m < debut + etapes:
            break
        debut += etapes
    k = n - debut * M
    image, ou = trame(monde, k), lieux(monde)[k]
    if monde == "cosmos":  # plein cadre, en avançant doucement
        pose(toile, image, W / 2, H / 2, (H + 6) * (1 + 0.035 * (m - debut)), 0)
        return
    toile[:] = FOND
    for rang, (_, nom) in enumerate(s.SUITE[monde]):
        x = W / 2 + (rang - ou) * 560
        if -200 < x < W + 200:
            pres = max(0, 1 - abs(rang - ou))
            if rang:
                ligne(toile, (x - 560 + 62, 1186), (x - 62, 1186), (236, 238, 234), 2, 0.25)
            pose(toile, etages(D / f"isoles/{monde}-{rang}.png"), x, 1186, 116 + 14 * pres, 0.12, 0.45 * (1 - pres))
            ecrit(toile, nom, x, 1292, 32, BLANC, True, 0.45 + 0.55 * pres)
    ligne(toile, (W / 2, 1080), (W / 2, 1112), OR, 5, 1)
    pose(toile, np.full((8, 8, 3), OR, np.uint8), W / 2, 1106, 20, 0.5)
    toile[:W] = cv2.resize(image, (W, W), interpolation=cv2.INTER_CUBIC)


# ── L'application, filmée en direct
def appli(toile, n):
    m = n / M
    k = n - s.APPLI * M
    toile[:] = FOND
    chemin = D / f"appli/{k:04d}.jpg"
    if chemin.exists():
        x = cv2.cvtColor(cv2.imread(str(chemin)), cv2.COLOR_BGR2RGB)
        toile[: x.shape[0]] = x[:H]
    phrase(toile, "Live. 62 ms per image.", m, s.APPLI + 0.1, s.APPLI + 1.5, 1272, 62)
    phrase(toile, "On a Mac. No cloud.", m, s.APPLI + 1.55, s.APPLI + 2.98, 1272, 62)


# ── Le final : une idée qu'on tape, puis le mur de métamorphoses, sans bord
PAS, VIGNETTE = 272, 320  # pixels d'une case à la fin du recul ; côté des images gardées pour le mur
SAISIE = "samurai helmet and mask"


@functools.lru_cache(1)
def mur():
    return np.load(D / "mur.npy", mmap_mode="r")


def melange(a, b, x):
    return a if x < 0.01 else cv2.addWeighted(a, 1 - x, b, x, 0)


def vivante(k, m, cote):
    """La métamorphose k, qui va et vient en quatre mesures, chacune à son heure."""
    # Presque à vitesse constante, sans aller jusqu'aux idées pures : ce sont les mélanges qui sont beaux.
    q = 24 + 17 * math.asin(0.93 * math.sin(2 * math.pi * (m / 4 + (k * 0.618) % 1))) / math.asin(0.93)
    i = min(int(q), 47)
    if cote > VIGNETTE:
        return melange(trame(f"mur{k:02d}", i), trame(f"mur{k:02d}", i + 1), q - i)
    return melange(mur()[k, i], mur()[k, i + 1], q - i)


def champ(toile, m):
    """Le champ où l'on tape, comme dans l'application."""
    v = rampe(m, 0.06, 0.2) * (1 - rampe(m, 1.5, 1.68))
    if v <= 0:
        return
    x0, y0, l, h = 130, 1160, 820, 100
    im = Image.new("RGBA", (l + 4, h + 4))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((1, 1, l + 2, h + 2), 16, fill=(28, 30, 29, 238), outline=(255, 216, 74, 255), width=3)
    f = ImageFont.truetype(POLICE, 46, index=5)
    ecrit_ = SAISIE[: int(rampe(m, 0.24, 0.92) * len(SAISIE) + 1e-6)]
    d.text((34, h / 2 + 2), ecrit_, font=f, fill=(*BLANC, 255), anchor="lm")
    if m < 0.95 or int(m * 4) % 2 == 0:
        x = 38 + f.getlength(ecrit_)
        d.rectangle((x, 26, x + 3, h - 24), fill=(*OR, 255))
    p = np.asarray(im, np.float32)
    o = p[..., 3:] / 255 * v
    toile[y0:y0 + h + 4, x0:x0 + l + 4] = toile[y0:y0 + h + 4, x0:x0 + l + 4] * (1 - o) + p[..., :3] * o
    ecrit(toile, "Type anything.", W / 2, 1070, 84, BLANC, True, v, 1.0)


def final(toile, n):
    mm = n / M
    m = mm - s.FINAL
    r = rampe(m, 1.45, 3.7)
    r = lisse(r) * 0.6 + r * r * (3 - 2 * r) * 0.4
    pas = (H + 4.0) * (PAS / (H + 4.0)) ** r * (1 - 0.06 * rampe(m, 3.2, 8))
    vide = 14 * rampe(r, 0, 0.5)
    # Une fois le recul lancé, les colonnes glissent, une vers le haut, une vers le bas.
    x = max(0, m - 1.9)
    glisse = 0.33 * (x - 0.9 * (1 - math.exp(-x / 0.9)))
    toile[:] = FOND
    c0, r0 = s.COLONNES // 2, s.RANGEES // 2
    for c in range(s.COLONNES):
        px = W / 2 + (c - c0) * pas
        if abs(px - W / 2) > W / 2 + pas / 2:
            continue
        for rang in range(s.RANGEES):
            y = rang - r0 + glisse * (1 if c % 2 else -1)
            y = (y + s.RANGEES / 2) % s.RANGEES - s.RANGEES / 2  # ce qui sort en bas rentre en haut
            py = H / 2 + y * pas
            if abs(py - H / 2) > H / 2 + pas / 2:
                continue
            k = rang * s.COLONNES + c
            if s.MUR[k] is None:
                q = 90 * lisse(rampe(m, 0.8, 1.75)) - 30 * (1 - math.cos(math.pi * max(0, m - 2.2) / 2)) / 2
                i = min(int(q), 89)
                vue = melange(trame("tape", i), trame("tape", i + 1), q - i)
            else:
                vue = vivante(k, m, pas - vide)
            pose(toile, vue, px, py, pas - vide, 0.07 * rampe(r, 0, 0.3))
    champ(toile, m)
    titre = lisse(rampe(m, s.TITRE - s.FINAL - 0.03, s.TITRE - s.FINAL + 0.3))
    ombre = rampe(m, 3.3, 3.8) * (1 - titre)
    if ombre > 0:
        toile *= 1 - (0.78 * ombre * np.clip((np.arange(H) - 930) / 300, 0, 1) ** 1.3)[:, None, None]
    toile *= 1 - 0.80 * titre
    phrase(toile, "Mix everything.", mm, s.FINAL + 3.5, s.TITRE + 0.1, 1215, 84)
    v = rampe(mm, s.TITRE + 0.12, s.TITRE + 0.4)
    ecrit(toile, "Latent Explorer", W / 2, 590, 116, BLANC, True, v, 1.0)
    ecrit(toile, "Stop prompting. Start wandering.", W / 2, 708, 50, OR, True, rampe(mm, s.TITRE + 0.35, s.TITRE + 0.6), 1.0)
    ecrit(toile, "github.com/drschizzo/latentexplorer", W / 2, 1215, 36, BLANC, False, rampe(mm, s.TITRE + 0.55, s.TITRE + 0.8), 1.0)
    toile *= 1 - rampe(mm, s.FIN - 0.16, s.FIN - 0.01)


def image(n):
    toile = np.empty((H, W, 3), np.float32)
    m = n / M
    (espace if m < s.MONDES else mondes if m < s.APPLI else appli if m < s.FINAL else final)(toile, n)
    return np.clip(toile + 0.5, 0, 255).astype(np.uint8)


def octets(n):
    return image(n).tobytes()


def prepare(refaire=False):
    """Les vignettes de la frise, et celles du mur."""
    for monde in s.ORDRE:
        for k in range(len(s.SUITE[monde])):
            c = D / f"isoles/{monde}-{k}.png"
            if not c.exists():
                Image.fromarray(np.load(D / f"{monde}-256.npy", mmap_mode="r")[k * M]).save(c)
    if refaire or not (D / "mur.npy").exists():
        x = np.lib.format.open_memmap(D / "mur.npy", "w+", np.uint8, (len(s.MUR), 49, VIGNETTE, VIGNETTE, 3))
        for k, paire in enumerate(s.MUR):
            for i in range(49 if paire else 0):
                v = trame(f"mur{k:02d}", i)
                x[k, i] = cv2.resize(v, (VIGNETTE, VIGNETTE), interpolation=cv2.INTER_AREA if v.shape[0] > VIGNETTE else cv2.INTER_CUBIC)


if __name__ == "__main__":
    sortie = sys.argv[2]
    prepare(sortie == "prepare")
    if sortie == "prepare":
        sys.exit()
    if len(sys.argv) > 3 and sortie.endswith(".jpg"):
        ns = [int(round(float(t) * s.IPS)) for t in sys.argv[3:]]
        with Pool(6) as p:
            v = [cv2.resize(x, (W // 2, H // 2), interpolation=cv2.INTER_AREA) for x in p.map(image, ns, 1)]
        v += [v[0] * 0] * (-len(v) % 5 if len(v) > 5 else 0)
        c = min(5, len(v))
        Image.fromarray(np.vstack([np.hstack(v[k:k + c]) for k in range(0, len(v), c)])).save(sortie, quality=90)
        sys.exit()
    total = s.FIN * M
    f = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(s.IPS), "-i", "-", "-i", str(D / "son.wav"),
                          "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-maxrate", "25M", "-bufsize", "25M", "-profile:v", "high",
                          "-g", "120", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart",
                          "-t", str(total / s.IPS), sortie], stdin=subprocess.PIPE)
    with Pool(7) as p:
        for k, o in enumerate(p.imap(octets, range(total), 4)):
            f.stdin.write(o)
            if k % 400 == 0:
                print(k, total, flush=True)
    f.stdin.close()
    sys.exit(f.wait())
