// La liste des idées : les écrire, en ajouter, en retirer, changer toute la carte. Rien ici ne déplace le curseur, sauf la
// vignette d'une idée, qui y va, et changer de carte.
import { ecart, placeLibre, poids } from './espace.js';
import { ROLES, detail, nomRecette } from './melange.js';
import { annonce, contenu, e, ecoute, essai, ideesPleines, neuve, nom, partsIci, passager, peintes, range, recetteIci, scene, trajetVide } from './etat.js';
import { arrete, glisse, pose as va, vueEntiere } from './curseur.js';
import { memorise } from './historique.js';
import { montre, surVignette } from './vignettes.js';

const $ = s => document.querySelector(s);
const lignes = new Map(); // idée -> sa ligne
const choisit = i => { if (passager.choisie !== i) { passager.choisie = i; annonce('choix'); } };
function ligne(i, k) {
  const li = document.createElement('li'), v = document.createElement('button'), s = document.createElement('textarea'), x = document.createElement('button');
  v.className = 'voir'; v.title = 'Aller à cette idée'; v.setAttribute('aria-label', `Aller à l’idée ${k+1}`); v.onclick = () => { choisit(i); memorise('aller ailleurs'); glisse(i); };
  li.vignette = document.createElement('span'); li.vignette.className = 'vignette'; v.append(li.vignette);
  s.rows = 1; s.value = i.texte; s.placeholder = 'a sleeping cat, photo'; s.setAttribute('aria-label', `Idée ${k+1}`);
  s.onfocus = () => choisit(i);
  s.oninput = () => { memorise('modifier une idée', s); i.texte = s.value.replace(/\n/g, ' '); delete i.nom; passager.essai = false; annonce('monde'); };
  s.onkeydown = ev => { if (ev.key === 'Enter' && !ev.isComposing) { ev.preventDefault(); s.blur(); } };
  x.className = 'b'; x.textContent = '×'; x.title = 'Retirer'; x.setAttribute('aria-label', `Retirer l’idée ${k+1}`); x.disabled = e.idees.length < 2; x.onclick = () => retireIdee(i);
  // Une photo est apprise avec sa description : changer l'une sans l'autre n'aurait pas d'effet.
  if (i.photo) { s.readOnly = true; s.title = 'Pour changer la description, ajoutez de nouveau la photo'; }
  li.dose = document.createElement('span'); li.dose.className = 'part'; li.append(v, s, li.dose, x);
  if (i.parents) { // un mélange gardé : son texte n'est qu'un nom, et on dit de quoi il est fait
    s.placeholder = 'Nom du mélange'; s.setAttribute('aria-label', `Nom du mélange ${k+1}`); const p = document.createElement('p'); p.className = 'recette'; p.textContent = detail(i.parents); li.append(p);
  }
  li.append(roles(i)); lignes.set(i, li); return li;
}
// Ce que l'idée donne au mélange. Visible seulement pour l'idée choisie, comme tout ce qui la règle.
function roles(i) {
  const d = document.createElement('div'); d.className = 'choix'; d.setAttribute('role', 'group'); d.setAttribute('aria-label', 'Ce que cette idée donne aux mélanges');
  const titres = {tout:'L’idée entière se mélange', forme:'Ses contours et sa composition, avec la matière des autres', matiere:'Ses couleurs et ses textures, sur la forme des autres'};
  const bouton = () => d.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', b.dataset.role === (i.role ?? 'tout')));
  d.append('Donne', ...Object.entries(ROLES).map(([r, texte]) => {
    const b = document.createElement('button'); b.type = 'button'; b.dataset.role = r; b.textContent = texte; b.title = titres[r];
    b.onclick = () => { memorise(`changer ce que donne « ${nom(i)} »`); if (r === 'tout') delete i.role; else i.role = r; passager.essai = false; bouton(); annonce('monde'); }; return b;
  })); bouton(); const c = document.createElement('p'); c.className = 'conseil'; c.textContent = 'Une matière se décrit mieux comme un objet : « an object made of green moss ».'; d.append(c); return d;
}
function liste() { lignes.clear(); $('#liste').replaceChildren(...e.idees.map(ligne)); $('#retour').hidden = !e.avant; illustre(); marque(); }
function illustre() { lignes.forEach((li,i) => montre(li.vignette, scene(i))); } // les mêmes images que la carte, qui les demande
// Sa part dans l'image. Une idée à 0 % peut changer sans que l'image bouge, sauf si on l'a peinte.
function parts() {
  const l = partsIci(); lignes.forEach((li,i) => {
    const w = l?.get(i) ?? 0, texte = [l && `${Math.round(w*100)} %`, i.zone && 'peinte'].filter(Boolean).join('\n');
    if (li.dose.textContent !== texte) li.dose.textContent = texte; li.dose.classList.toggle('nulle', w < .03 && !i.zone);
  });
}
function marque() {
  lignes.forEach((li,i) => li.classList.toggle('choisie', i === passager.choisie));
  if (!passager.peindre && matchMedia('(min-width:761px)').matches) // en peignant, la palette doit rester sous la main
    lignes.get(passager.choisie)?.scrollIntoView({block:'nearest'});
}
export function retireIdee(i) { if (e.idees.length > 1) { memorise(`retirer « ${nom(i)} »`); e.idees.splice(e.idees.indexOf(i), 1); passager.essai = false; annonce('idees'); } }
export function ajouteIdee(donnees) {
  memorise('ajouter une idée'); const i = neuve({...placeLibre(e.idees), ...donnees}); e.idees.push(i); passager.choisie = i; annonce('idees');
}
function pose(lieu) { passager.choisie = null; passager.essai = false; passager.point = -1; passager.tete = 0; vueEntiere(); Object.assign(e, {x:lieu.x, y:lieu.y, z:lieu.z}); annonce('idees'); }
// Remplace toute la carte ; l'ancienne, avec son trajet, reste sous « Carte précédente ».
export function remplaceCarte(nouvelles) {
  arrete(); memorise('changer de carte'); e.avant = contenu(e); e.idees = range(nouvelles.map(neuve)); e.trajet = trajetVide(); e.carte = e.couleurs = e.evolution = null;
  pose({x:0, y:0, z:0}); // au centre, tout se mélange
}
// Une carte entière, déjà passée par migre().
export function ouvreCarte(c, lieu = c) { arrete(); memorise('changer de carte'); const avant = contenu(e); Object.assign(e, {carte:null, couleurs:null, evolution:null}, contenu(c), {avant}); pose(lieu); }
// Garder le mélange sous le curseur. L'idée se pose là où il est : l'image ne change pas, et on peut aussitôt la mélanger à son tour.
$('#garder').onclick = () => {
  const parents = recetteIci(), variante = essai(), {x,y,z} = e, loin = !variante && e.idees.every(i => ecart(i, e) > .08);
  ajouteIdee({texte:nomRecette(parents), parents, ...(loin && {x,y,z})});
  if (variante) { arrete(); va(e.idees.at(-1)); } // le curseur la rejoint : l'image reste la même
};
ecoute('point monde idees peinture evolution onglet', () => { const b = $('#garder'), l = ideesPleines(), seul = !essai() && Math.max(...poids(l, e)) > .97; b.disabled = seul; b.title = seul ? 'Placez d’abord le curseur entre plusieurs idées' : `Fait de ce mélange une nouvelle idée, à mélanger à son tour${peintes().length || e.couleurs ? '. La peinture n’en fait pas partie : elle reste sur l’image' : ''}`; });
$('#ajout').onclick = () => { ajouteIdee({texte:''}); $('#liste li:last-child textarea').focus(); };
$('#retour').onclick = () => ouvreCarte(e.avant, e.avant.idees[0]);
$('#repartir').onclick = () => { arrete(); memorise('répartir les idées'); passager.essai = false; range(e.idees); vueEntiere(); annonce('idees'); };
ecoute('idees', liste); ecoute('point monde idees peinture evolution onglet', parts); ecoute('choix', marque); ecoute('monde', illustre); surVignette(illustre);
