// La bibliothèque : donnees/idees.txt, dessiné par outils/bibliotheque.py.
import { e } from './etat.js';
import { arrete } from './curseur.js';
import { ajouteIdee, remplaceCarte, retireIdee } from './idees.js';

const $ = s => document.querySelector(s), fenetre = $('#biblio');
let biblio;
const idee = n => { const {texte, nom} = biblio.idees[n]; return {texte, nom}; };
export const livres = () => biblio ? biblio.idees.map(({texte, nom}) => ({texte, nom})) : []; // pour l'évolution
const presente = n => e.idees.find(i => !i.photo && !i.parents && i.texte === biblio.idees[n].texte);

function vignette(n) {
  const i = document.createElement('i'), c = biblio.colonnes, l = Math.ceil(biblio.idees.length/c);
  i.style.backgroundSize = `${c*100}% ${l*100}%`; i.style.backgroundPosition = `${n%c/(c-1)*100}% ${Math.floor(n/c)/(l-1)*100}%`; return i;
}
function coche() { fenetre.querySelectorAll('[data-n]').forEach(b => b.setAttribute('aria-pressed', !!presente(+b.dataset.n))); }
function livre(nom, contenu, clic) {
  const b = document.createElement('button'), s = document.createElement('span'); b.className = 'livre'; s.textContent = nom; b.append(contenu, s); b.onclick = clic; return b;
}
function rayon(titre, livres, classe = '') {
  const h = document.createElement('h3'), d = document.createElement('div'); h.textContent = titre; d.className = 'etagere ' + classe; d.append(...livres); $('#rayons').append(h, d);
}
function remplit() {
  rayon('Voyages', biblio.voyages.map(v => {
    const d = document.createElement('div'); d.append(...v.idees.map(vignette));
    const l = livre(v.nom, d, () => { remplaceCarte(v.idees.map(idee)); fenetre.close(); });
    l.dataset.cherche = simple([v.nom, ...v.idees.map(n => biblio.idees[n].nom)].join(' ')); return l;
  }), 'v');
  for (const c of new Set(biblio.idees.map(i => i.categorie))) rayon(c, biblio.idees.flatMap((i,n) => {
    if (i.categorie !== c) return [];
    const l = livre(i.nom, vignette(n), () => { const deja = presente(n); if (deja) retireIdee(deja); else ajouteIdee(idee(n)); coche(); });
    l.dataset.n = n; l.dataset.cherche = simple(`${i.nom} ${i.texte} ${c}`); l.title = i.texte; return [l];
  }));
}
// Sans accents ni majuscules, dans le nom ou le texte ; les voyages se cherchent aussi par leurs idées.
const simple = t => t.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
function cherche() {
  const mots = simple($('#cherche').value).split(/\s+/).filter(Boolean); let total = 0;
  document.querySelectorAll('#rayons .etagere').forEach(d => {
    let vus = 0; for (const b of d.children) { b.hidden = !mots.every(m => b.dataset.cherche.includes(m)); vus += !b.hidden; }
    d.hidden = d.previousSibling.hidden = !vus; total += vus;
  });
  $('#rien').hidden = total > 0;
}
$('#cherche').oninput = cherche;
$('#ouvre').onclick = () => { arrete(); $('#cherche').value = ''; cherche(); coche(); fenetre.showModal(); };
$('#ferme').onclick = () => fenetre.close();
fenetre.onclick = ev => { if (ev.target === fenetre) fenetre.close(); };
// Huit idées au hasard, chacune d'une catégorie différente.
$('#surprise').onclick = () => {
  const melange = l => l.map(v => [Math.random(), v]).sort((a,b) => a[0]-b[0]).map(p => p[1]);
  const categories = melange([...new Set(biblio.idees.map(i => i.categorie))]).slice(0, 8);
  remplaceCarte(categories.map(c => idee(melange(biblio.idees.flatMap((i,n) => i.categorie === c ? [n] : []))[0])));
};
fetch('donnees/bibliotheque.json').then(r => r.ok ? r.json() : null).then(b => { if (b) { biblio = b; remplit(); $('#ouvre').hidden = $('#surprise').hidden = false; } });
