// Ce que les figures et les images calculées d'avance ont en commun : les coups de pinceau, la lignée de l'évolution et la musique
// d'essai. Tout passe par le vrai code de l'application. Que des calculs : `outils/explications.py` lit ce module avec Node.
import { portee, recolte } from '../js/evolution.js';
import { melange } from '../js/melange.js';
import { N, peintCouleur, peintIdee, tache } from '../js/pinceau.js';
import { analyse, pouls } from '../js/rythme.js';

// Un objet peint dans la lavande : les centres possibles du pinceau, sur 9 colonnes et 7 lignes. Plus bas, le modèle ne sait plus
// quoi faire de l'objet, et y met des passants.
export const COLONNES = 9, LIGNES = 7, RAYON = .22, GAUCHE = .12, HAUT = .1, PAS = [(1-2*GAUCHE)/(COLONNES-1), .54/(LIGNES-1)];
export function zone(c, l) { const i = {}; peintIdee([i], i, tache(...[0, 0].flatMap(() => [GAUCHE + c*PAS[0], HAUT + l*PAS[1]]), RAYON)); return (i.zone ?? Array(N).fill(0)).map(v => v/100); }

// Un croquis en trois coups de pinceau : un ciel orange, un sol bleu, un soleil jaune.
export const FORCES = [0, .1, .2, .3, .4, .5];
export const croquis = [[[238,122,31], 0, .12, 1, .12, .3], [[35,82,196], 0, .85, 1, .85, .25], [[244,207,58], .72, .25, .72, .25, .11]]
  .reduce((c, [teinte, ...trait]) => peintCouleur(c, teinte, tache(...trait)), null);

// Une lignée : une image, ses six variantes, et les six variantes de chacune. Le hasard est fixé pour retrouver les mêmes.
function hasard(a) { return () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0)/2**32; }; }
const idee = (nom, texte) => ({nom, texte, graine:1, u:.8, v:.8});
const RENARD = idee('Renard', 'a red fox in fresh snow, soft morning light'), CHOUETTE = idee('Chouette', 'a white owl on a branch, soft morning light');
const VIVIER = [RENARD, CHOUETTE, idee('Tigre', 'portrait of a tiger, close-up, dark background'), idee('Phare', 'a lighthouse on a cliff at sunset, oil painting'),
  idee('Lavande', 'a field of lavender under a blue sky, photo'), idee('Statue', 'classical marble statue head, museum light'), idee('Robot', 'a small robot made of brass, 3d render')];
export const VARIANTES = 6;
const h = hasard(674);
const racine = recolte([{...RENARD, poids:.55}, {...CHOUETTE, poids:.45}]), enfants = portee(racine.parents, VIVIER, .5, VARIANTES, h);
export const lignee = [racine, ...enfants, ...enfants.flatMap(e => portee(e.parents, VIVIER, .5, VARIANTES, h))];

// Six secondes de musique : une basse à chaque temps, 120 par minute, sauf les temps 5 à 8, et un petit son aigu entre deux.
export const DUREE = 6, TAUX = 22050, IMAGES = 12, ELAN = .8; // images par seconde
export const son = (() => {
  const s = new Float32Array(DUREE*TAUX), souffle = hasard(3);
  const ajoute = (t, d, f) => { for (let i = 0; i < d*TAUX && t*TAUX + i < s.length; i++) s[Math.floor(t*TAUX) + i] += f(i/TAUX); };
  for (let k = 0; k < DUREE*2; k++) {
    if (k < 4 || k > 7) ajoute(k/2, .3, t => .8*Math.sin(2*Math.PI*(50*t + 6*(1 - Math.exp(-t*30))))*Math.exp(-t*11));
    ajoute(k/2 + .25, .05, t => .12*(2*souffle()-1)*Math.exp(-t*70));
  }
  return s;
})();
export const ecoute = analyse(son, TAUX), derive = t => pouls(ecoute, ELAN, t);

// Les scènes à dessiner, pour outils/explications.py.
export const scenes = () => ({zones:Array.from({length:COLONNES*LIGNES}, (_,k) => zone(k%COLONNES, Math.floor(k/COLONNES))), croquis, forces:FORCES,
  lignee:lignee.map(i => melange([i], [1])), pouls:Array.from({length:DUREE*IMAGES}, (_,k) => derive(k/IMAGES))});
