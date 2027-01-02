// Faire naître des variantes d'un mélange, en calculs. Une variante est une recette, comme un mélange gardé : des parents et leurs parts.
import { DERIVE, nomRecette } from './melange.js';

const MAX = 8, EFFETS = [[1,.02], [.02,1]];
const normal = h => Math.sqrt(-2*Math.log(1 - h()))*Math.cos(2*Math.PI*h());
const tire = (l, h) => l[Math.floor(h()*l.length)];
// Un parent au hasard, selon sa part : changer celui qui compte à peine ne se verrait pas.
const pese = (p, h) => { let r = h()*p.reduce((s,i) => s + i.poids, 0); return p.find(i => (r -= i.poids) <= 0) ?? p[0]; };

// Ce qui peut changer d'une génération à l'autre. Chaque fonction modifie la liste `p` et rend false si elle n'a pas pu.
const MUTATIONS = {
  doses(p, a, h) { if (p.length < 2) return false; p.forEach(i => i.poids *= Math.exp((.4 + a)*normal(h))); },
  version(p, a, h) { const seul = pese(p, h); p.forEach(i => { if (a > .5 || i === seul) i.graine = 2 + Math.floor(h()*9998); }); },
  derive(p, a, h) { const i = pese(p, h); i.u += (.6 + 2*a)*normal(h); i.v += (.6 + 2*a)*normal(h); },
  apport(p, a, h, vivier) {
    const neuves = vivier.filter(i => !p.some(q => q.texte === i.texte && q.poids > .15)); if (!neuves.length) return false;
    const n = tire(neuves, h), deja = p.findIndex(q => q.texte === n.texte), part = .3 + .3*a; if (deja >= 0) p.splice(deja, 1); else if (p.length >= MAX) p.pop();
    p.forEach(i => i.poids *= 1 - part); p.push({graine:1, u:DERIVE, v:DERIVE, ...n, poids:part});
  },
  retrait(p, a, h) { if (p.length < 2) return false; p.splice(p.indexOf(pese(p, h)), 1); },
  roles(p, a, h) { // la forme de l'un, la matière de l'autre
    if (p.length < 2) return false; const [x,y] = [...p].sort((i,j) => j.poids-i.poids), dans = Math.floor(h()*2); x.effet = EFFETS[dans]; y.effet = EFFETS[1-dans]; y.poids = Math.max(y.poids, x.poids*.8);
  },
};
const SAGES = ['version', 'doses', 'derive'], OSEES = ['apport', 'version', 'roles', 'doses', 'apport', 'retrait', 'derive'];

// `n` variantes de `parents`. `audace`, de 0 à 1 : combien de changements, et lesquels. `vivier` : les idées simples qui peuvent s'inviter.
// On commence chaque fois par un changement différent, pour que la portée ne se ressemble pas.
export function portee(parents, vivier, audace, n, h = Math.random) {
  const choix = audace < .25 ? SAGES : OSEES;
  const avant = JSON.stringify(recolte(parents).parents);
  return Array.from({length:n}, (_,k) => {
    const p = parents.map(i => ({...i})); let faits = 0;
    for (let essai = 0; faits < 1 + Math.round(2*audace*h()) && essai < 9; essai++) if (MUTATIONS[essai ? tire(choix, h) : choix[k%choix.length]](p, audace, h, vivier) !== false) faits++;
    const v = recolte(p); if (JSON.stringify(v.parents) !== avant) return v;
    MUTATIONS.version(p, 1, h); return recolte(p); // rien n'avait changé
  });
}
export function recolte(p) {
  const total = p.reduce((s,i) => s + i.poids, 0), parents = p.map(i => ({...i, poids:Math.round(1000*i.poids/total)/1000})).filter(i => i.poids > .02).sort((a,b) => b.poids-a.poids);
  return {texte:nomRecette(parents), parents, graine:1, garde:1, debut:2, u:DERIVE, v:DERIVE};
}
