// La liste des idées : les écrire, en ajouter, en retirer, changer toute la carte. Rien ici ne déplace le curseur, sauf la
// vignette d'une idée, qui y va, et changer de carte.
import { placeLibre } from './espace.js';
import { annonce, contenu, e, ecoute, neuve, nom, passager, range, scene, trajetVide } from './etat.js';
import { arrete, glisse, vueEntiere } from './curseur.js';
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
  s.oninput = () => { memorise('modifier une idée', s); i.texte = s.value.replace(/\n/g, ' '); delete i.nom; annonce('monde'); };
  s.onkeydown = ev => { if (ev.key === 'Enter' && !ev.isComposing) { ev.preventDefault(); s.blur(); } };
  x.className = 'b'; x.textContent = '×'; x.title = 'Retirer'; x.setAttribute('aria-label', `Retirer l’idée ${k+1}`); x.disabled = e.idees.length < 2; x.onclick = () => retireIdee(i);
  // Une photo est apprise avec sa description : changer l'une sans l'autre n'aurait pas d'effet.
  if (i.photo) { s.readOnly = true; s.title = 'Pour changer la description, ajoutez de nouveau la photo'; }
  li.append(v, s, x); lignes.set(i, li); return li;
}
function liste() { lignes.clear(); $('#liste').replaceChildren(...e.idees.map(ligne)); $('#retour').hidden = !e.avant; illustre(); marque(); }
function illustre() { lignes.forEach((li,i) => montre(li.vignette, scene(i))); } // les mêmes images que la carte, qui les demande
function marque() {
  lignes.forEach((li,i) => li.classList.toggle('choisie', i === passager.choisie));
  if (matchMedia('(min-width:761px)').matches) lignes.get(passager.choisie)?.scrollIntoView({block:'nearest'});
}
export function retireIdee(i) { if (e.idees.length > 1) { memorise(`retirer « ${nom(i)} »`); e.idees.splice(e.idees.indexOf(i), 1); annonce('idees'); } }
export function ajouteIdee(donnees) {
  memorise('ajouter une idée'); const i = neuve({...donnees, ...placeLibre(e.idees)}); e.idees.push(i); passager.choisie = i; annonce('idees');
}
function pose(lieu) { passager.choisie = null; passager.point = -1; passager.tete = 0; vueEntiere(); Object.assign(e, {x:lieu.x, y:lieu.y, z:lieu.z}); annonce('idees'); }
// Remplace toute la carte ; l'ancienne, avec son trajet, reste sous « Carte précédente ».
export function remplaceCarte(nouvelles) {
  arrete(); memorise('changer de carte'); e.avant = contenu(e); e.idees = range(nouvelles.map(neuve)); e.trajet = trajetVide(); e.carte = null;
  pose({x:0, y:0, z:0}); // au centre, tout se mélange
}
// Une carte entière, déjà passée par migre().
export function ouvreCarte(c, lieu = c) { arrete(); memorise('changer de carte'); const avant = contenu(e); Object.assign(e, {carte:null}, contenu(c), {avant}); pose(lieu); }
$('#ajout').onclick = () => { ajouteIdee({texte:''}); $('#liste li:last-child textarea').focus(); };
$('#retour').onclick = () => ouvreCarte(e.avant, e.avant.idees[0]);
$('#repartir').onclick = () => { arrete(); memorise('répartir les idées'); range(e.idees); vueEntiere(); annonce('idees'); };
ecoute('idees', liste); ecoute('choix', marque); ecoute('monde', illustre); surVignette(illustre);
