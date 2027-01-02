// Annuler et rétablir : les idées, le trajet, les réglages et la place du curseur, dans une seule pile.
import { ecart } from './espace.js';
import { CLES_CARTE, annonce, e, passager } from './etat.js';
import { arrete, glisse } from './curseur.js';

const MAX = 80, GROUPE = 1000, CLES = [...CLES_CARTE, 'avant'];
const passe = [], futur = [];
const contenu = () => JSON.stringify(CLES.map(c => e[c] ?? null));
const photo = nom => ({nom, contenu:contenu(), x:e.x, y:e.y, z:e.z, tete:passager.tete, point:passager.point, essai:passager.essai});
const pareil = p => p.contenu === contenu() && ecart(p, e) < 1e-4;

// À appeler juste avant de changer quelque chose. Avec un `groupe`, les petits gestes qui se suivent (frappe, molette) n'en font qu'un.
export function memorise(nom, groupe) {
  const d = passe.at(-1), t = Date.now(); futur.length = 0;
  if (groupe && d?.groupe === groupe && t - d.quand < GROUPE) d.quand = t;
  else { passe.push({...photo(nom), groupe, quand:t}); if (passe.length > MAX) passe.shift(); }
  bouton();
}
function rend(p) {
  arrete(); Object.assign(passager, {tete:p.tete, point:p.point, essai:p.essai});
  if (p.contenu !== contenu()) {
    const c = passager.choisie, avant = JSON.stringify(e.idees);
    JSON.parse(p.contenu).forEach((v,k) => e[CLES[k]] = v);
    if (JSON.stringify(e.idees) !== avant) { // de nouveaux objets : retrouver l'idée choisie, à sa place ou à son texte
      passager.choisie = c && (e.idees.find(i => ecart(i, c) < 1e-9) ?? e.idees.find(i => i.texte === c.texte)) || null; annonce('idees');
    }
    annonce('monde', 'trajet', 'evolution');
  }
  // Une variante ne dépend pas du curseur : il retourne à sa place d'un coup, sans la quitter.
  if (p.essai) { Object.assign(e, {x:p.x, y:p.y, z:p.z}); annonce('point', 'evolution'); } else if (ecart(p, e) > 1e-4) glisse(p); else annonce('point');
}
function passeDe(source, cible) {
  while (source.length && pareil(source.at(-1))) source.pop(); // un geste resté sans effet
  const p = source.pop(); if (p) { cible.push(photo(p.nom)); rend(p); } bouton();
}
export const annule = () => passeDe(passe, futur);
export const retablit = () => passeDe(futur, passe);

function bouton() {
  if (typeof document === 'undefined' || !document.querySelector) return;
  const b = document.querySelector('#annule'), d = passe.at(-1); b.disabled = !d; b.title = d ? `Annuler : ${d.nom} (cmd+Z)` : 'Rien à annuler';
}
// Dans un champ de texte, cmd+Z reste celui du navigateur.
if (typeof document !== 'undefined') {
  document.querySelector('#annule').onclick = annule; bouton();
  addEventListener('keydown', ev => {
    if (ev.key.toLowerCase() !== 'z' || !(ev.metaKey || ev.ctrlKey) || ev.target.matches('textarea, input[type=number], input[type=search]') || document.querySelector('dialog[open]')) return;
    ev.preventDefault(); ev.shiftKey ? retablit() : annule();
  });
}
