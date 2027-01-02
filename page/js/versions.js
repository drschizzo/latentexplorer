// La planche : d'autres versions de l'idée choisie. Elle ne change que si on choisit une autre idée, pas quand on se déplace.
import { borne } from './espace.js';
import { annonce, e, ecoute, nom, partsIci, passager, sceneVersion } from './etat.js';
import { glisse } from './curseur.js';
import { pleine } from './melange.js';
import { memorise } from './historique.js';
import { proche } from './image.js';
import { montre, surVignette, veut } from './vignettes.js';

const $ = s => document.querySelector(s), planche = $('#planche');
let colonnes = 0;

function graines() {
  const i = passager.choisie, g = i.photo && i.garde !== 1 ? [1, i.garde] : [i.garde]; // la version 1 d'une photo est la photo même
  for (let s = i.debut; g.length < 2*colonnes; s++) if (!g.includes(s)) g.push(s);
  return g;
}
function rafraichit() {
  if (e.onglet !== 'versions' || !colonnes) return veut('versions', []);
  if (!e.idees.includes(passager.choisie)) passager.choisie = proche();
  const i = passager.choisie, g = graines();
  planche.style.setProperty('--colonnes', colonnes);
  while (planche.children.length > g.length) planche.lastChild.remove();
  while (planche.children.length < g.length) {
    const b = document.createElement('button'), v = document.createElement('span'); v.className = 'vignette'; b.append(v); planche.append(b);
    b.onclick = () => {
      memorise('changer de version'); passager.choisie.graine = +b.dataset.g; annonce('monde'); // sans déplacer le curseur : la carte et la liste montrent le choix
    };
  }
  g.forEach((s,k) => { const b = planche.children[k]; b.dataset.g = s; b.setAttribute('aria-label', `Version ${s}`); b.setAttribute('aria-pressed', s === i.graine); });
  $('#sujet').textContent = $('#sujet').title = nom(i);
  veut('versions', pleine(i) ? g.map(s => sceneVersion(i, s)) : []); illustre();
}
function illustre() { if (e.onglet === 'versions' && passager.choisie) [...planche.children].forEach(b => montre(b.firstChild, sceneVersion(passager.choisie, +b.dataset.g))); }

$('#autres').onclick = () => { const i = passager.choisie; i.debut = Math.max(...graines()) + 1; i.garde = i.graine; annonce('choix'); };
surVignette(illustre); ecoute('monde idees choix onglet', rafraichit);
// Une idée qui ne compte pas ici peut changer de version sans que l'image bouge : on le dit, plutôt que de laisser croire à une panne.
ecoute('point monde idees choix onglet peinture', () => { const i = passager.choisie; $('#loin').hidden = e.onglet !== 'versions' || !i || !!i.zone || (partsIci()?.get(i) ?? 0) >= .03; });
$('#y-aller').onclick = () => { memorise('aller ailleurs'); glisse(passager.choisie); };
new ResizeObserver(() => { const c = borne(Math.floor(planche.clientWidth/92), 3, 16); if (planche.clientWidth && c !== colonnes) { colonnes = c; rafraichit(); } }).observe(planche);

// Les onglets du bas.
const onglets = [...document.querySelectorAll('[role=tab]')];
function montreOnglet() {
  onglets.forEach(o => { const actif = o.dataset.onglet === e.onglet; o.setAttribute('aria-selected', actif); o.tabIndex = actif ? 0 : -1; $('#'+o.getAttribute('aria-controls')).hidden = !actif; });
}
onglets.forEach((o,k) => {
  o.onclick = () => { e.onglet = o.dataset.onglet; annonce('onglet'); };
  o.onkeydown = ev => { if (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight') { const a = onglets[(k + (ev.key === 'ArrowLeft' ? onglets.length-1 : 1))%onglets.length]; a.click(); a.focus(); } };
});
ecoute('onglet', montreOnglet); montreOnglet();
