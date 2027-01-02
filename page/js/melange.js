// De quoi une idée est faite, et ce que donne un mélange. Que des calculs.
// Une idée simple est un texte (ou une photo). Une idée gardée d'un mélange est une recette : `parents`, des idées simples avec
// leur `poids`, de somme 1. Le serveur ne connaît que des idées simples : on remplace toujours une recette par ce qu'elle contient.

export const DERIVE = .8; // la dérive de départ, sur les deux axes
const SEUIL = .004, MAX = 16; // ce qui pèse moins ne se voit pas, et chaque texte de plus ralentit l'image
const MAX_GARDES = 8, SEUIL_GARDE = .02;
const court = v => Math.round(v*1000)/1000;

export const pleine = i => !!i.parents || !!i.texte.trim();

// Ce qu'une idée donne au mélange : tout, seulement sa forme, ou seulement sa matière. Un effet est une paire [forme, matière]
// qui multiplie sa part. Jamais zéro : seule, ou au milieu d'idées du même rôle, elle doit encore donner une image.
const PEU = .02, EFFETS = {forme:[1, PEU], matiere:[PEU, 1]};
export const ROLES = {tout:'Tout', forme:'Forme', matiere:'Matière'};
function effet(i) {
  const [a,b] = i.effet ?? [1,1], [c,d] = EFFETS[i.role] ?? [1,1], x = [a*c, b*d].map(v => Math.max(.001, court(v)));
  return x.every(v => v === 1) ? {} : {effet:x};
}

// Changer la version ou la dérive d'une recette les change chez tous ses parents. La version 1 est le mélange gardé.
function composants(i) {
  if (!i.parents) return [{idee:{texte:i.texte.trim(), ...(i.photo && {photo:i.photo}), graine:i.graine, u:court(i.u), v:court(i.v), ...effet(i)}, nom:nomCourt(i), part:1}];
  return i.parents.flatMap(p => composants({...p, graine:p.graine + 7919*(i.graine-1), u:p.u + i.u - DERIVE, v:p.v + i.v - DERIVE, role:i.role}).map(c => ({...c, part:c.part*p.poids})));
}

// Pour ces idées : les idées simples qu'elles contiennent, chacune une seule fois, et une fonction qui donne leurs parts à
// partir de celles des idées. Deux recettes qui partagent un parent ne le font pas lire deux fois au modèle.
// `peinte` : avec ce qu'on a peint sur l'image. Une idée peinte compte même loin du curseur, et ne se confond pas avec une autre.
export function decompose(idees, peinte) {
  const rangs = new Map(), simples = [], liens = [];
  idees.forEach((i,k) => composants(i).forEach(({idee, nom, part}) => {
    if (peinte && i.zone) idee = {...idee, zone:i.zone.map(v => court(v*part/100))};
    const cle = JSON.stringify(idee) + (idee.zone ? k : ''); if (!rangs.has(cle)) { rangs.set(cle, simples.length); simples.push({idee, nom}); }
    liens.push([k, rangs.get(cle), part]);
  }));
  return {simples, parts(w) {
    const p = simples.map(() => 0); liens.forEach(([k, n, part]) => p[n] += w[k]*part);
    const garde = new Set(p.map((v,n) => n).filter(n => p[n] > SEUIL).sort((a,b) => p[b]-p[a]).slice(0, MAX));
    return p.map((v,n) => garde.has(n) || simples[n].idee.zone ? v : 0);
  }};
}
export function melange(idees, w, peinte) {
  const {simples, parts} = decompose(idees, peinte);
  return parts(w).flatMap((p,k) => p || simples[k].idee.zone ? [{...simples[k].idee, poids:court(p)}] : []);
}

// La recette d'un mélange, la plus forte part d'abord.
export function recette(idees, w) {
  const {simples, parts} = decompose(idees), l = parts(w).map((poids,k) => ({...simples[k].idee, nom:simples[k].nom, poids})).filter(p => p.poids > SEUIL_GARDE).sort((a,b) => b.poids-a.poids).slice(0, MAX_GARDES);
  const total = l.reduce((s,p) => s + p.poids, 0); return l.map(p => ({...p, poids:court(p.poids/total)}));
}
// « a red fox in fresh snow, soft light » -> « red fox ».
export const nomCourt = i => i.nom || i.texte.trim().replace(/^(an?|the) /i, '').split(/,| (?:in|on|at|of|with|made|under|by|and|full|standing|is|wearing) /i)[0].slice(0, 32) || 'sans nom';
export const nomRecette = parents => [...new Set(parents.map(p => p.nom))].slice(0, 2).join(' × ');
export const detail = parents => parents.map(p => `${Math.round(p.poids*100)} % ${p.nom}`).join(' · ');
