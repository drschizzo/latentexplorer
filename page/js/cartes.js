// Les cartes enregistrées, sous un nom : des fichiers sur l'ordinateur, servis par latent/cartes.py. La carte en cours, elle,
// s'enregistre toute seule dans le navigateur (etat.js) : enregistrer sous un nom en garde une copie, qu'on met à jour quand on veut.
import { annonce, contenu, e, migre } from './etat.js';
import { arrete } from './curseur.js';
import { ouvreCarte } from './idees.js';
import { dit, toile } from './image.js';

const $ = s => document.querySelector(s), fenetre = $('#cartes'), nom = $('#carte-nom');
const identifiant = () => [...crypto.getRandomValues(new Uint8Array(8))].map(o => o.toString(16).padStart(2, '0')).join('');
const affiche = texte => $('#cartes-etat').textContent = texte;

async function demande(id = '', options) {
  const r = await fetch(`cartes${id && '/' + id}`, options).catch(() => null);
  if (!r?.ok) throw new Error((await r?.json().catch(() => null))?.raison ?? 'le serveur ne répond pas');
  return r.status === 204 ? null : r.json();
}
// Ce qu'on fait avec le serveur peut échouer : on le dit, au lieu de laisser croire que c'est fait.
const tente = (quoi, f) => async (...a) => { try { await f(...a); } catch (erreur) { affiche(`${quoi} : ${erreur.message}.`); if (!fenetre.open) dit(`${quoi} : ${erreur.message}.`); } };

function apercu() {
  const c = document.createElement('canvas'); c.width = c.height = 192; c.getContext('2d').drawImage(toile, 0, 0, 192, 192); return c.toDataURL('image/jpeg', .85);
}
// La carte telle qu'on l'écrit : sans son propre nom, et avec la place du curseur et la vue.
const telle = () => ({...contenu(e), carte:undefined, x:e.x, y:e.y, z:e.z, vue:e.vue, loupe:e.loupe});
const memeNom = () => e.carte && nom.value.trim() === e.carte.nom;
async function enregistre(titre, id) {
  e.carte = await demande(id, {method:'PUT', body:JSON.stringify({nom:titre, image:apercu(), contenu:telle()})}); annonce();
}
function bouton() { $('#carte-garde').textContent = memeNom() ? 'Mettre à jour' : 'Enregistrer'; $('#carte-garde').disabled = !nom.value.trim(); }

async function liste() {
  const cartes = await demande();
  $('#cartes-liste').replaceChildren(...cartes.map(c => {
    const li = document.createElement('li'), ouvre = document.createElement('button'), image = document.createElement('img'), titre = document.createElement('b'), date = document.createElement('span'), actions = document.createElement('div');
    image.alt = ''; if (c.image.startsWith('data:image/')) image.src = c.image; titre.textContent = c.nom; date.textContent = new Date(c.date*1000).toLocaleDateString('fr', {day:'numeric', month:'long', year:'numeric'});
    ouvre.className = 'carte-ouvre'; ouvre.title = `Ouvrir « ${c.nom} »`; ouvre.append(image, titre, date); ouvre.setAttribute('aria-current', c.id === e.carte?.id);
    ouvre.onclick = tente('Impossible d’ouvrir cette carte', async () => { ouvre_(await demande(c.id), c); });
    actions.append(petit('Exporter', `Enregistrer « ${c.nom} » dans un fichier, pour la garder ou la donner`, tente('Export impossible', async () => exporte(await demande(c.id)))),
      efface(c));
    li.append(ouvre, actions); return li;
  }));
  if (!cartes.length) affiche('Aucune carte enregistrée. Donnez un nom à la carte actuelle pour la retrouver plus tard.');
}
function petit(texte, titre, clic) { const b = document.createElement('button'); b.type = 'button'; b.className = 'lien'; b.textContent = texte; b.title = titre; b.onclick = clic; return b; }
// Deux clics : le premier demande confirmation, sur le bouton même.
function efface(c) {
  const b = petit('Supprimer', `Retirer « ${c.nom} » de la liste`, () => {
    if (b.sur) return tente('Suppression impossible', () => supprime(c))();
    b.sur = true; b.textContent = 'Supprimer, vraiment ?'; setTimeout(() => { b.sur = false; b.textContent = 'Supprimer'; }, 3000);
  });
  return b;
}
function ouvre_(fichier, source) {
  const c = migre(fichier.contenu); c.carte = source ? {id:source.id, nom:source.nom} : null; ouvreCarte(c); fenetre.close(); dit(`Carte « ${fichier.nom} » ouverte`);
}
function exporte(fichier) {
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(fichier)], {type:'application/json'}));
  a.download = `${fichier.nom.replace(/[\/:*?"<>|]/g, '-')}.json`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
async function supprime(c) {
  await demande(c.id, {method:'DELETE'}); if (e.carte?.id === c.id) { e.carte = null; annonce(); } affiche(''); await liste(); bouton();
}

const montre = tente('Cartes indisponibles', async () => { affiche(''); nom.value = e.carte?.nom ?? ''; bouton(); await liste(); });
$('#cartes-ouvre').onclick = () => { arrete(); fenetre.showModal(); montre(); };
$('#cartes-ferme').onclick = () => fenetre.close();
fenetre.onclick = ev => { if (ev.target === fenetre) fenetre.close(); };
nom.oninput = bouton;
$('#carte-form').onsubmit = ev => { ev.preventDefault(); garde(); };
const garde = tente('Enregistrement impossible', async () => {
  const t = nom.value.trim(); if (!t) return;
  await enregistre(t, memeNom() ? e.carte.id : identifiant()); await liste(); bouton(); affiche(`« ${t} » est enregistrée.`);
});
$('#carte-fichier').onchange = tente('Ce fichier n’est pas une carte', async ev => {
  const f = ev.target.files[0]; ev.target.value = ''; if (!f) return;
  let c; try { c = JSON.parse(await f.text()); if (!c.contenu.idees.length) throw 0; } catch { throw new Error('il ne contient pas d’idées'); }
  ouvre_({nom:String(c.nom ?? f.name), contenu:c.contenu});
});
// cmd+S met à jour la carte ouverte, ou demande un nom.
addEventListener('keydown', ev => {
  if (ev.key.toLowerCase() !== 's' || !(ev.metaKey || ev.ctrlKey)) return;
  ev.preventDefault(); if (document.querySelector('dialog[open]')) return;
  if (!e.carte) $('#cartes-ouvre').click(); else tente('Enregistrement impossible', async () => { await enregistre(e.carte.nom, e.carte.id); dit(`« ${e.carte.nom} » est à jour`); })();
});
