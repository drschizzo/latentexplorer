// L'état de l'application, son enregistrement dans le navigateur, et les annonces de changement entre modules.
import { VUE, disposition, poids } from './espace.js';
import { DERIVE, melange, nomCourt, pleine, recette } from './melange.js';

const CLE = 'explorateur-latent', VERSION = 2;
const DEPART = {variete:.4, derive:.2, idees:[
  {texte:'a red fox in fresh snow, soft morning light'},
  {texte:'a white owl on a branch, soft morning light'},
  {texte:'a lighthouse on a cliff at sunset, oil painting'},
  {texte:'a glass teapot full of flowers, studio photo'},
  {texte:'a small robot made of brass, 3d render'},
  {texte:'a village street in the rain, watercolor'}]};

// graine : la version choisie. La planche montre d'abord `garde`, puis les graines qui suivent `debut`. u, v : la dérive.
export const neuve = i => ({graine:1, garde:1, debut:2, u:DERIVE, v:DERIVE, ...i});
// Le zoom de la carte, et son décalage en parts de sa taille. Il ne change aucune image.
export const ENTIERE = {zoom:1, x:0, y:0};
export const range = l => { const d = disposition(l.length); return l.map((i,k) => Object.assign(i, d[k])); };
export const trajetVide = () => ({points:[], boucle:false, retour:3, regulier:true});

// Ce qui appartient à une carte : on le retrouve en la rouvrant, et « Carte précédente » le rend. `carte` : sous quel nom elle est enregistrée.
export const CLES_CARTE = ['idees', 'trajet', 'variete', 'derive', 'couleurs', 'teinte', 'evolution', 'carte'];
export const contenu = (s, cles = CLES_CARTE) => Object.fromEntries(cles.filter(c => s[c] != null).map(c => [c, s[c]]));

// Ce qui vient d'une ancienne version : avant la 3D, x et y allaient de 0 à 1 ; `avant` n'était que la liste des idées.
export function migre(s) {
  const plat = i => i.z === undefined && i.x !== undefined ? {...i, x:(i.x-.5)*1.05, y:i.y-.5, z:0} : i;
  let idees = s.idees.map(i => neuve(plat(i))); if (idees.some(i => i.x === undefined)) idees = range(idees);
  const p = plat({x:s.x, y:s.y, z:s.z}), point = p.x === undefined ? idees[0] : p;
  const avant = Array.isArray(s.avant) ? {idees:s.avant.map(i => neuve(plat(i)))} : s.avant;
  return {version:VERSION, x:point.x, y:point.y, z:point.z, vue:s.vue ?? VUE, loupe:s.loupe ?? {...ENTIERE}, hd:s.hd ?? true, variete:s.variete ?? .6, derive:s.derive ?? .39,
    onglet:s.onglet ?? 'versions', trajet:{...trajetVide(), ...s.trajet}, couleurs:s.couleurs ?? null, teinte:s.teinte ?? .2, evolution:s.evolution ?? null, audace:s.audace ?? .4, carte:s.carte ?? null, idees, avant:avant && {trajet:trajetVide(), ...avant}};
}

function lit() {
  try { const s = JSON.parse(localStorage[CLE]); if (s.idees.length) return migre(s); } catch {}
  return migre(DEPART);
}
export const e = typeof localStorage === 'undefined' ? migre(DEPART) : lit();
// Ce qui ne s'enregistre pas. choisie : l'idée dont on voit les versions ; lecture : le trajet défile ; peindre : glisser sur l'image y peint.
// essai : l'image montre la variante choisie dans l'onglet Évolution, et pas le mélange sous le curseur.
export const passager = {choisie:null, lecture:false, tete:0, point:-1, peindre:false, essai:false, pouls:null};

// Les annonces : 'point' (le curseur bouge), 'vue' (l'espace tourne), 'monde' (une image change quelque part),
// 'idees' (la liste change), 'peinture' (ce qu'on a peint sur l'image change), 'evolution', 'choix', 'trajet', 'lecture'.
const oreilles = [];
export const ecoute = (sujets, f) => oreilles.push([sujets.split(' '), f]);
export function annonce(...sujets) {
  for (const [voulus, f] of oreilles) if (voulus.some(s => sujets.includes(s))) f();
  enregistre();
}

// Plusieurs onglets partagent l'enregistrement : seul celui où l'on agit écrit, les autres se rechargent quand on y revient.
let agi = false, perime = false, prevu = 0;
function enregistre() { if (agi && !prevu) prevu = setTimeout(ecris, 300); }
function ecris() { clearTimeout(prevu); prevu = 0; if (agi) localStorage[CLE] = JSON.stringify(e); }
if (typeof window !== 'undefined') {
  for (const t of ['pointerdown', 'keydown', 'wheel', 'input', 'click']) addEventListener(t, () => agi = true, {capture:true, passive:true});
  addEventListener('storage', ev => { if (ev.key === CLE) { agi = false; perime = true; } });
  addEventListener('focus', () => { if (perime) location.reload(); });
  addEventListener('pagehide', ecris);
}

// Ce qu'on demande au serveur : les idées qui comptent à cet endroit, avec leur part. C'est aussi la clé des vignettes :
// bouger une idée lointaine ne périme pas une image où elle ne compte pas.
export const ideesPleines = () => { const l = e.idees.filter(pleine); return l.length ? l : e.idees.slice(0, 1); };
export function scene(point) {
  const idees = ideesPleines(); return {idees:melange(idees, poids(idees, point)), variete:e.variete, derive:e.derive};
}
// L'image en direct et la vidéo portent en plus ce qu'on a peint. Les vignettes non : la carte montre les idées telles quelles.
export const reglages = () => ({variete:e.variete, derive:e.derive, ...(e.couleurs && {couleurs:e.couleurs, teinte:e.teinte})});
export function scenePeinte(point) { const idees = ideesPleines(); const [a,b] = passager.pouls ?? [0,0]; // la musique, pendant la lecture
  return {idees:melange(idees, poids(idees, point), true).map(i => a || b ? {...i, u:i.u + a, v:i.v + b} : i), ...reglages()};
}
// La scène d'une seule idée, où qu'elle soit.
export const sceneDe = idee => ({idees:melange([idee], [1]), variete:e.variete, derive:e.derive});
export const essai = () => passager.essai && e.onglet === 'evolution' && e.evolution?.parent || null;
// La peinture est sur l'image, quoi qu'il y ait dessous : le mélange du curseur, ou une variante.
export const peintes = () => e.idees.filter(i => i.zone && pleine(i));
export function sceneVivante() {
  const i = essai(); if (!i) return scenePeinte(e);
  const p = peintes(); return {idees:melange([i, ...p], [1, ...p.map(() => 0)], true), ...reglages()};
}
// La part de chaque idée de la carte dans l'image ; null quand l'image montre une variante, qui ne dépend pas du curseur.
export function partsIci() { if (essai()) return null; const l = ideesPleines(), w = poids(l, e); return new Map(l.map((i,k) => [i, w[k]])); }
// Ce que montre l'image, en mots. Les parts infimes ne se voient pas : on ne les cite pas.
export function legende() {
  const i = essai(), l = i ? i.parents.map(p => [p.poids, p.nom]) : [...partsIci()].map(([i,w]) => [w, nomCourt(i)]);
  const cites = l.filter(([w]) => w >= .03).sort((a,b) => b[0]-a[0]);
  const peint = [...peintes().map(nomCourt), ...(e.couleurs ? ['couleurs'] : [])];
  return {variante:!!i, melange:cites.map(([w,n]) => `${Math.round(w*100)} % ${n}`).join(' · '), peint:peint.join(', ')};
}
// Ce que montre l'image, en recette ; et toutes les idées simples de la carte.
export function recetteIci() { const i = essai(), l = i ? [i] : ideesPleines(); return recette(l, i ? [1] : poids(l, e)); }
export const contenuSimple = () => e.idees.filter(pleine).flatMap(i => recette([i], [1]));
// Une version se montre sans sa dérive : la planche reste la même quand on fait glisser l'image.
export const sceneVersion = (idee, graine) => sceneDe({...idee, graine, u:DERIVE, v:DERIVE});
export const nom = i => i.nom || i.texte || 'Idée vide';
