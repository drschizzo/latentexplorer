// La liste des idées : les écrire, en ajouter, en retirer, changer toute la carte.
import { VUE, ecart, placeLibre } from './espace.js';
import { annonce, e, ecoute, neuve, passager, range, trajetVide } from './etat.js';
import { arrete, glisse } from './curseur.js';

const $ = s => document.querySelector(s);
function liste() {
  $('#liste').replaceChildren(...e.idees.map((i,k) => {
    const li = document.createElement('li'), s = document.createElement('input'), x = document.createElement('button');
    s.value = i.texte; s.placeholder = 'a sleeping cat, photo'; s.setAttribute('aria-label', `Idée ${k+1}`);
    s.onfocus = () => { if (passager.choisie !== i) { passager.choisie = i; annonce('choix'); } if (ecart(i, e) > .01) glisse(i); };
    s.oninput = () => { i.texte = s.value; delete i.nom; annonce('monde'); };
    x.className = 'b'; x.textContent = '×'; x.setAttribute('aria-label', `Retirer l’idée ${k+1}`); x.disabled = e.idees.length < 2; x.onclick = () => retireIdee(i);
    if (i.photo) { // apprise avec sa description : changer l'une sans l'autre n'aurait pas d'effet
      const p = document.createElement('img'); p.src = `photos/${i.photo}.jpg`; p.alt = ''; p.onclick = () => s.focus(); li.append(p); li.className = 'photo';
      s.readOnly = true; s.title = 'Pour changer la description, ajoutez de nouveau la photo';
    }
    li.append(s,x); return li;
  }));
  $('#retour').hidden = !e.avant;
}
export function retireIdee(i) { if (e.idees.length > 1) { e.idees.splice(e.idees.indexOf(i), 1); annonce('idees'); } }
export function ajouteIdee(donnees) {
  const i = neuve({...donnees, ...placeLibre(e.idees)}); e.idees.push(i); passager.choisie = i; annonce('idees'); glisse(i);
}
function pose(lieu) { passager.choisie = null; passager.point = -1; passager.tete = 0; e.vue = VUE; Object.assign(e, {x:lieu.x, y:lieu.y, z:lieu.z}); annonce('idees'); }
// Remplace toute la carte ; l'ancienne, avec son trajet, reste sous « Carte précédente ».
export function remplaceCarte(nouvelles) {
  arrete(); e.avant = {idees:e.idees, trajet:e.trajet}; e.idees = range(nouvelles.map(neuve)); e.trajet = trajetVide();
  pose({x:0, y:0, z:0}); // au centre, tout se mélange
}
$('#ajout').onclick = () => { ajouteIdee({texte:''}); $('#liste li:last-child input').focus(); };
$('#retour').onclick = () => { arrete(); const {idees, trajet} = e.avant; e.avant = {idees:e.idees, trajet:e.trajet}; Object.assign(e, {idees, trajet}); pose(e.idees[0]); };
$('#repartir').onclick = () => { arrete(); range(e.idees); pose({x:0, y:0, z:0}); };
ecoute('idees', liste);
