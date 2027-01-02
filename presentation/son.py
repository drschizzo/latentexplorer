"""La musique du film : un arpège de piano où une seule note change à chaque mesure, comme les images ; cordes et batterie.
Instruments échantillonnés de Logic et GarageBand.   python3 presentation/son.py <sortie.wav>"""
import glob
import os
import re
import subprocess
import sys

import numpy as np
from exs import zones
from scenario import APPLI, ESPACE, FIN, FINAL, MONDES, TITRE
from scipy.io import wavfile
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import butter, fftconvolve, sosfilt

R, BAR, N = 48000, 2.0, int(FIN * 2.0 * 48000)
L = N + 6 * R
LOGIC = "/Library/Application Support/Logic/"
CORDES = "/Library/Application Support/GarageBand/Instrument Library/Sampler/Sampler Files/String Ensemble/"
rng = np.random.default_rng(11)
bus = {k: np.zeros((2, L)) for k in ("piano", "cordes", "kit", "sub")}
salle = np.zeros((2, L))


def filtre(x, genre, f, ordre=2):
    return sosfilt(butter(ordre, np.array(f) / (R / 2), genre, output="sos"), x)


def pose(ou, x, t, g=1.0, pan=0.0, wet=0.2):
    i = int(round(t * R))
    if i < 0:
        x, i = x[..., -i:], 0
    n = min(x.shape[1], L - i)
    if n <= 0:
        return
    a = (np.clip(pan, -1, 1) + 1) * np.pi / 4
    v = x[:, :n] * np.array([[np.cos(a)], [np.sin(a)]]) * g * 1.414
    bus[ou][:, i:i + n] += v
    salle[:, i:i + n] += v * wet


def ouvre(p, debut=None, fin=None):
    o = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-f", "f32le", "-ac", "2", "-"], check=True, capture_output=True).stdout
    sr = int(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=sample_rate", "-of", "csv=p=0", p], check=True, capture_output=True, text=True).stdout.strip().strip(","))
    return np.frombuffer(o, np.float32).reshape(-1, 2).T, sr


class Banc:
    def __init__(self, exs, dossier, garde=lambda g: True):
        z, self.S, g = zones(LOGIC + "Sampler Instruments/" + exs)
        self.Z = [q for q in z if 0 <= q["group"] < len(g) and garde(g[q["group"]])]
        self.dossier, self.fichiers, self.cache = LOGIC + "EXS Factory Samples/" + dossier, {}, {}

    def prend(self, note, force, groupes=None):
        l = [z for z in self.Z if z["lo"] <= note <= z["hi"] and (not groupes or z["group"] in groupes)]
        loin = lambda z: max(z["vlo"] - force, force - z["vhi"], 0)
        m = min(map(loin, l))
        l = [z for z in l if loin(z) == m]
        z = l[rng.integers(len(l))]
        cle = (z["start"], note, z["sample"])
        if cle not in self.cache:
            nom = self.S[z["sample"]][0]
            if nom not in self.fichiers:
                self.fichiers[nom] = ouvre(self.dossier + nom)
            d, sr = self.fichiers[nom]
            y = d[:, z["start"]:min(z["end"], z["start"] + 9 * sr)]
            k = sr / R * (2 ** ((note - z["root"]) / 12) if z["lo"] != z["hi"] else 1)
            t = np.arange(0, y.shape[1] - 1, k)
            self.cache[cle] = np.stack([np.interp(t, np.arange(y.shape[1]), c) for c in y])
        return self.cache[cle]


def coupe(y, duree, chute):
    n = min(y.shape[1], int((duree + chute) * R))
    y = y[:, :n].copy()
    f = min(n, int(chute * R))
    y[:, -f:] *= np.linspace(1, 0, f) ** 1.6
    return y


piano = Banc("01 Acoustic Pianos/Steinway Grand Piano 2.exs", "01 Acoustic Pianos/", lambda g: g.startswith("1."))
kit = Banc("03 Drums & Percussion/04 Drum Kit Designer/Drum Kit Designer/Stereo/SoCal Kit.exs", "Drum Kit Designer Consolidated/Drum Kit Designer/Stereo/")
KICK, CAISSE, RIM, GRAVE, MEDIUM, CHARLEY, CRASH, CRASH2 = 36, 38, 37, 43, 47, 42, 49, 57

# Les cordes : un fichier par note enregistrée, nommé « 16n7aD#3 » ; n et f sont les deux nuances, M le marcato du milieu.
NOTES = {n: i for i, n in enumerate("C C# D D# E F F# G G# A A# B".split())}
prises = {}
for p in glob.glob(CORDES + "*.wav"):
    m = re.match(r"\d+([nfm])\d[ab]([A-G]#?)(-?\d)", os.path.basename(p))
    prises.setdefault("f" if m[1] == "f" else "n", {})[NOTES[m[2]] + 12 * (int(m[3]) + 1)] = p
ouvertes = {}


def corde(note, t, duree, g=1.0, attaque=0.35, nuance="n", pan=0.0):
    source = min(prises[nuance], key=lambda q: abs(q - note))
    p = prises[nuance][source]
    if p not in ouvertes:
        ouvertes[p] = ouvre(p)
    d, sr = ouvertes[p]
    k = sr / R * 2 ** ((note - source) / 12)
    x = np.arange(0, min(d.shape[1] - 1, (duree + 1.2) * R * k), k)
    y = np.stack([np.interp(x, np.arange(d.shape[1]), c) for c in d])
    y = coupe(y, duree, 0.9)
    a = int(attaque * R)
    y[:, :a] *= np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    pose("cordes", y, t - attaque * 0.4, g, pan, 0.45)


def touche(note, t, duree, force, g=1.0):
    force = int(np.clip(force + rng.normal(0, 4), 15, 126))
    y = coupe(piano.prend(note, force), duree, 0.28)
    pose("piano", y, t + rng.normal(0, 0.0025), g * (0.25 + 0.75 * force / 127), np.clip((note - 62) / 55, -0.5, 0.5), 0.28)


def tape(n, t, force, g=1.0, pan=0.0, wet=0.2):
    groupes = (8, 9) if n == CHARLEY else None
    pose("kit", kit.prend(n, int(np.clip(force + rng.normal(0, 4), 10, 127)), groupes), t + rng.normal(0, 0.002), g * (0.3 + 0.7 * force / 127), pan, wet)


def envers(t, duree, g):
    """Une cymbale à l'envers, qui aspire jusqu'à t."""
    y = kit.prend(CRASH, 90)[:, : int(duree * R)][:, ::-1] * np.linspace(0, 1, int(duree * R))[: kit.prend(CRASH, 90).shape[1]] ** 2
    pose("kit", y, t - y.shape[1] / R, g, 0, 0.3)


def sub(t, g, f=(70, 37), d=0.9):
    x = np.arange(int(d * R)) / R
    y = np.sin(2 * np.pi * np.cumsum(f[1] + (f[0] - f[1]) * np.exp(-x / 0.05)) / R) * np.exp(-x / (d * 0.32)) * np.minimum(1, x / 0.003)
    pose("sub", np.stack([y, y]), t, g, 0, 0)


# Chaque mesure : la basse, puis les cinq notes de l'arpège. Presque toujours, une seule bouge.
GRILLE = [
    (38, [57, 62, 64, 65, 69]), (36, [57, 62, 64, 67, 69]),
    (33, [57, 60, 64, 67, 69]), (41, [57, 60, 65, 67, 69]), (43, [58, 60, 65, 67, 69]), (34, [58, 62, 65, 67, 69]),
    (38, [57, 62, 65, 67, 69]), (38, [57, 62, 65, 67, 72]), (34, [57, 62, 65, 69, 72]), (41, [57, 60, 65, 69, 72]), (36, [55, 60, 65, 69, 72]),
    (33, [55, 60, 64, 69, 72]), (41, [57, 60, 64, 69, 72]), (34, [57, 62, 65, 69, 74]), (43, [57, 62, 67, 69, 74]), (33, [57, 61, 64, 69, 76]),
    (38, [57, 62, 65, 69, 74]), (34, [58, 62, 65, 69, 74]), (36, [60, 64, 67, 69, 74]),
    (38, [62, 65, 69, 74, 76]), (34, [62, 65, 69, 74, 77]), (41, [60, 65, 69, 72, 77]), (36, [60, 64, 67, 72, 79]), (34, [62, 65, 70, 74, 81]), (36, [64, 67, 72, 76, 84]),
]
DESSIN = [0, 2, 4, 1, 3, 4, 2, 3, 0, 2, 4, 1, 3, 4, 2, 3]  # accents 3 + 3 + 2
CHANT = {FINAL: 69, FINAL + 1: 74, FINAL + 2: 77, FINAL + 3: 79, FINAL + 4: 81, FINAL + 5: 84}

for m, (basse, arp) in enumerate(GRILLE):
    t = m * BAR
    # Le piano
    if m < ESPACE:
        f, pas = 84 + 4 * m, 1
    elif m < MONDES:
        f, pas = 74 + 3 * (m - ESPACE), 1
    elif m < 13:
        f, pas = 90, 1
    elif m < APPLI:
        f, pas = 62 + 9 * (m - 13), 1
    elif m < FINAL:
        f, pas = 66, 2  # l'application : plus d'air
    else:
        f, pas = 60 + 9 * (m - FINAL), 1
    for k in range(0, 16, pas):
        if m == FINAL and k % 4 and k < 8:
            continue  # une note, puis deux, puis toutes : comme le recul
        accent = 16 if k % 8 in (0, 3, 6) else 0
        touche(arp[DESSIN[k]], t + k * BAR / 16, 0.3 * pas, f + accent - 8, 0.62)
    if m != FINAL:
        touche(basse, t, 1.7, f + 14, 0.8)
        if f > 75:
            touche(basse - 12, t, 1.7, f + 6, 0.7)
            touche(basse, t + 0.75, 0.6, f - 4, 0.6)
            touche(basse, t + 1.25, 0.6, f + 2, 0.6)
    # Les cordes
    g = {0: 0, 1: 0}.get(m, 0.10 + 0.03 * (m - ESPACE) if m < MONDES else 0.16 if m < 13 else 0.3 if m < APPLI else 0.07 if m < FINAL else 0.08 + 0.055 * (m - FINAL))
    if g:
        corde(basse + (12 if basse < 36 else 0), t, BAR, g * 1.3, 0.25, "f" if g > 0.25 else "n", -0.1)
        for q, n in enumerate((arp[0], arp[2], arp[4])):
            corde(n, t, BAR, g * 0.8, 0.3, "f" if g > 0.25 else "n", (-0.4, 0.1, 0.4)[q])
    if 13 <= m < APPLI:
        corde((81, 82, 85)[m - 13], t, BAR, 0.24, 0.5, "n", 0.2)
    if m in CHANT:
        corde(CHANT[m], t, BAR, 0.07 + 0.06 * (m - FINAL), 0.3, "f", 0.15)
        corde(CHANT[m] + 12, t, BAR, 0.02 + 0.045 * (m - FINAL), 0.4, "n", -0.2)
    # La batterie
    b = BAR / 4
    if ESPACE <= m < MONDES:
        for q in (0, 1.5, 2.5) if m > ESPACE + 1 else (0,):
            tape(KICK, t + q * b, 88, 0.75)
        if m > ESPACE + 1:
            for k in range(8):
                tape(CHARLEY, t + k * b / 2, 44 + 16 * (k % 2), 0.28, 0.35)
            tape(RIM, t + 2 * b, 70, 0.5, -0.2)
    elif MONDES <= m < 13:
        for q in (0, 0.75, 1.5, 2.5, 3.25):
            tape(KICK, t + q * b, 112 if q in (0, 1.5, 2.5) else 78, 0.95)
        for q in (1, 3):
            tape(CAISSE, t + q * b, 104, 0.62, -0.05, 0.3)
        for k in range(16):
            tape(CHARLEY, t + k * b / 4, 74 if k % 4 == 2 else 40 + 10 * (k % 2 == 0), 0.3, 0.35)
        if m in (8, 10, 12):  # avant chaque nouveau monde, un tour de toms
            for k, n in enumerate((MEDIUM, MEDIUM, GRAVE, GRAVE)):
                tape(n, t + 3 * b + k * b / 4, 84 + 8 * k, 0.75, 0.3 - 0.2 * k)
    elif m < APPLI:
        for q in (0, 1.5) if m < 15 else np.arange(0, 4, 0.5):
            tape(GRAVE, t + q * b, 78 + 6 * q, 0.7, 0.2, 0.4)
    elif m < FINAL:
        for k in range(8):
            tape(CHARLEY, t + k * b / 2, 40 + 14 * (k % 2), 0.26, 0.35)
        for q in (1, 3):
            tape(RIM, t + q * b, 66, 0.42, -0.2)
        tape(KICK, t, 80, 0.7)
    else:
        x = m - FINAL
        if x >= 1:
            for q in (0, 1.5, 2.5) if x < 3 else (0, 1, 2, 3):
                tape(KICK, t + q * b, 74 + 9 * x, 0.55 + 0.09 * x)
        if x >= 2:
            pas = 2 if x == 2 else 4
            for k in range(4 * pas):
                tape(GRAVE if k % 3 else MEDIUM, t + k * b / pas, 40 + 12 * x + (18 if k % 8 in (0, 3, 6) else 0), 0.5, 0.25 if k % 3 else -0.25, 0.35)
        if x == 5:
            for k in range(16):
                tape(CAISSE, t + 2 * b + k * b / 8, 40 + 5 * k, 0.5, 0, 0.3)
    if m in (0, MONDES, 9, 11, APPLI):
        tape(CRASH if m != 11 else CRASH2, t, 100 if m != APPLI else 60, 0.42, -0.3, 0.3)
        sub(t, 0.75 if m != APPLI else 0.35)
    if m in (13, FINAL + 4, FINAL + 5):
        sub(t, 0.8, (80, 34), 1.5)
# La pluie d'images : de plus en plus de notes aiguës, jusqu'à ce que le mur soit entier.
t = FINAL * BAR + 1.0
while t < TITRE * BAR - 0.1:
    x = (t / BAR - FINAL) / (TITRE - FINAL)
    arp = GRILLE[int(t / BAR)][1]
    touche(int(arp[rng.integers(5)] + 12 * rng.integers(1, 3)), t, 0.4, 34 + 44 * x, 0.34)
    t += 0.5 * (0.07 ** x) * rng.uniform(0.7, 1.3)
for m, d, g in ((ESPACE, 1.2, 0.3), (MONDES, 1.5, 0.45), (13, 1.2, 0.35), (TITRE, 2.4, 0.6)):
    envers(m * BAR, d, g)
# Le dernier accord, en majeur, laissé sonner.
t = TITRE * BAR
for n, f in ((26, 112), (38, 112), (50, 98), (57, 92), (62, 96), (66, 98), (69, 98), (74, 104), (78, 106)):
    touche(n, t, 3.8, f, 0.75)
for n in (38, 50, 57, 66, 74, 81):
    corde(n, t, 2.4, 0.26, 0.12, "f", (n - 60) / 60)
tape(CRASH, t, 118, 0.6, -0.3, 0.4), tape(CRASH2, t, 110, 0.5, 0.35, 0.4), tape(KICK, t, 124, 1.1), sub(t, 1.1, (85, 33), 2.2)

# Le mélange
x = np.arange(int(2.4 * R)) / R
ir = np.stack([sum(filtre(rng.normal(0, 1, len(x)), "band", f) * np.exp(-x / d) for f, d in (([160, 600], 0.42), ([600, 2500], 0.38), ([2500, 9000], 0.22))) for _ in range(2)])
ir[:, : int(0.014 * R)] = 0
ir /= np.sqrt((ir**2).sum(1, keepdims=True))
humide = np.stack([fftconvolve(salle[k], ir[k])[:L] for k in range(2)])
niveaux = {"piano": 0.62, "cordes": 1.5, "kit": 1.9, "sub": 0.8}
for n in bus:
    print(f"{n:8} {np.sqrt((bus[n] ** 2).mean()) * niveaux[n]:.4f}  crête {np.abs(bus[n]).max() * niveaux[n]:.2f}")
mix = sum(bus[n] * g for n, g in niveaux.items()) + 0.5 * humide
mix = filtre(mix, "high", 30)[:, :N]
mix = mix + 0.3 * filtre(mix, "high", 1800, 1)
k = filtre(mix, "high", 60)  # sonie approchée, sans le grave
mix *= 10 ** (-15 / 20) / np.sqrt((k**2).mean() * 2)
pic = np.abs(mix).max(0)
w = int(0.004 * R)
mix *= uniform_filter1d(np.minimum(1, 0.82 / np.maximum(1e-6, maximum_filter1d(pic, 2 * w))), w)
fin = int(0.7 * R)
mix[:, -fin:] *= np.linspace(1, 0, fin) ** 1.3
wavfile.write(sys.argv[1], R, (mix.T * 32767).astype(np.int16))
