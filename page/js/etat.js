// L'état de l'application, son enregistrement dans le navigateur, et les annonces de changement entre modules.
import { VUE, disposition, poids } from './espace.js';

const CLE = 'explorateur-latent', VERSION = 2;
const DEPART = {variete:.4, derive:.2, idees:[
  {texte:'a red fox in fresh snow, soft morning light'},
  {texte:'a white owl on a branch, soft morning light'},
  {texte:'a lighthouse on a cliff at sunset, oil painting'},
  {texte:'a glass teapot full of flowers, studio photo'},
  {texte:'a small robot made of brass, 3d render'},
  {texte:'a village street in the rain, watercolor'}]};

// graine : la version choisie. La planche montre d'abord `garde`, puis les graines qui suivent `debut`. u, v : la dérive.
export const neuve = i => ({graine:1, garde:1, debut:2, u:.8, v:.8, ...i});
// Le zoom de la carte, et son décalage en parts de sa taille. Il ne change aucune image.
export const ENTIERE = {zoom:1, x:0, y:0};
export const range = l => { const d = disposition(l.length); return l.map((i,k) => Object.assign(i, d[k])); };
export const trajetVide = () => ({points:[], boucle:false, retour:3, regulier:true});

// Ce qui appartient à une carte : on le retrouve en la rouvrant, et « Carte précédente » le rend. `carte` : sous quel nom elle est enregistrée.
export const CLES_CARTE = ['idees', 'trajet', 'variete', 'derive', 'carte'];
export const contenu = (s, cles = CLES_CARTE) => Object.fromEntries(cles.filter(c => s[c] != null).map(c => [c, s[c]]));

// Ce qui vient d'une ancienne version : avant la 3D, x et y allaient de 0 à 1 ; `avant` n'était que la liste des idées.
export function migre(s) {
  const plat = i => i.z === undefined && i.x !== undefined ? {...i, x:(i.x-.5)*1.05, y:i.y-.5, z:0} : i;
  let idees = s.idees.map(i => neuve(plat(i))); if (idees.some(i => i.x === undefined)) idees = range(idees);
  const p = plat({x:s.x, y:s.y, z:s.z}), point = p.x === undefined ? idees[0] : p;
  const avant = Array.isArray(s.avant) ? {idees:s.avant.map(i => neuve(plat(i)))} : s.avant;
  return {version:VERSION, x:point.x, y:point.y, z:point.z, vue:s.vue ?? VUE, loupe:s.loupe ?? {...ENTIERE}, hd:s.hd ?? true, variete:s.variete ?? .6, derive:s.derive ?? .39,
    onglet:s.onglet ?? 'versions', trajet:{...trajetVide(), ...s.trajet}, carte:s.carte ?? null, idees, avant:avant && {trajet:trajetVide(), ...avant}};
}

function lit() {
  try { const s = JSON.parse(localStorage[CLE]); if (s.idees.length) return migre(s); } catch {}
  return migre(DEPART);
}
export const e = typeof localStorage === 'undefined' ? migre(DEPART) : lit();
// Ce qui ne s'enregistre pas. choisie : l'idée dont on voit les versions ; lecture : le trajet défile.
export const passager = {choisie:null, lecture:false, tete:0, point:-1};

// Les annonces : 'point' (le curseur bouge), 'vue' (l'espace tourne), 'monde' (une image change quelque part),
// 'idees' (la liste change), 'choix', 'trajet', 'lecture'.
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
export const ideesPleines = () => { const l = e.idees.filter(i => i.texte.trim()); return l.length ? l : e.idees.slice(0, 1); };
export function scene(point) {
  const idees = ideesPleines(), w = poids(idees, point);
  return {idees:idees.map((i,k) => part(i, w[k])).filter(i => i.poids > .004), variete:e.variete, derive:e.derive};
}
// Une version se montre sans sa dérive : la planche reste la même quand on fait glisser l'image.
export const sceneVersion = (idee, graine) => ({idees:[{...part(idee, 1), graine, u:.8, v:.8}], variete:e.variete, derive:e.derive});
const court = v => Math.round(v*1000)/1000;
const part = (i, w) => ({texte:i.texte.trim(), ...(i.photo && {photo:i.photo}), graine:i.graine, u:court(i.u), v:court(i.v), poids:court(w)});
export const nom = i => i.nom || i.texte || 'Idée vide';
