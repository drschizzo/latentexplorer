// Peindre sur l'image : avec une idée, qui prend la place peinte, ou avec une couleur, que le modèle suit à sa façon.
// La peinture appartient à la carte, pas à un point de l'espace : en déplaçant le curseur, le reste de l'image change autour.
import { annonce, e, ecoute, nom, passager, scene } from './etat.js';
import { memorise } from './historique.js';
import { toile } from './image.js';
import { pleine } from './melange.js';
import { N, gomme, peintCouleur, peintIdee, tache } from './pinceau.js';
import { infos, quand } from './serveur.js';
import { montre, surVignette } from './vignettes.js';

const $ = s => document.querySelector(s), calque = $('#pinceau'), ctx = calque.getContext('2d');
const COULEURS = {blanc:'#f4f1ea', noir:'#141414', rouge:'#c8201f', orange:'#ee7a1f', jaune:'#f4cf3a', vert:'#2f8a4a', bleu:'#2352c4', violet:'#6a2f9a'};
let outil = null, dernier = null, souris = null; // outil : une idée, une couleur '#rrggbb', ou 'gomme'
const rvb = c => [1,3,5].map(k => parseInt(c.slice(k, k+2), 16));
const peint = () => e.idees.some(i => i.zone) || !!e.couleurs;

// --- La palette
function bouton(valeur, titre, classe, contenu) {
  const b = document.createElement('button'); b.type = 'button'; b.className = classe; b.title = titre; b.setAttribute('aria-label', titre); b.valeur = valeur; b.onclick = () => choisit(valeur);
  if (contenu) b.append(contenu); return b;
}
function palette() {
  const idees = infos.pinceau ? e.idees.filter(pleine) : []; // le Neural Engine ne sait peindre que des couleurs
  $('#palette-idees').replaceChildren(...idees.map(i => { const v = document.createElement('span'); v.className = 'vignette'; const b = bouton(i, nom(i), 'ton', v); b.vignette = v; return b; }));
  if (outil === null || (typeof outil === 'object' && !idees.includes(outil))) outil = idees[0] ?? COULEURS.rouge;
  illustre(); marque();
}
function illustre() { for (const b of $('#palette-idees').children) montre(b.vignette, scene(b.valeur)); }
function choisit(o) { outil = o; marque(); }
function marque() {
  document.querySelectorAll('#palette button').forEach(b => b.setAttribute('aria-pressed', b.valeur === outil));
  $('#teinte-zone').hidden = !e.couleurs; $('#peint-vide').disabled = !peint(); $('#teinte').value = e.teinte;
}
$('#palette-couleurs').append(...Object.entries(COULEURS).map(([n,c]) => { const b = bouton(c, `Peindre en ${n}`, 'ton couleur'); b.style.background = c; return b; }));
$('#couleur').oninput = ev => { $('#couleur').parentNode.style.background = ev.target.value; choisit(ev.target.value); };
$('#couleur').onclick = ev => choisit(ev.target.value);
Object.assign($('#gomme'), {valeur:'gomme', onclick:() => choisit('gomme')});

// --- Les deux gestes sur l'image
function geste() {
  const p = passager.peindre; $('#derive-zone').hidden = p; $('#palette').hidden = !p; toile.classList.toggle('peindre', p);
  document.querySelectorAll('#geste button').forEach(b => b.setAttribute('aria-pressed', (b.dataset.geste === 'peindre') === p)); souris = null; dessine();
}
document.querySelectorAll('#geste button').forEach(b => b.onclick = () => { passager.peindre = b.dataset.geste === 'peindre'; geste(); });

const rayon = () => +$('#grosseur').value/2;
const ou = ev => { const r = toile.getBoundingClientRect(); return [(ev.clientX-r.left)/r.width, (ev.clientY-r.top)/r.height]; };
function coup(ev) {
  const p = ou(ev), t = tache(...(dernier ?? p), ...p, rayon()); dernier = p;
  if (outil === 'gomme') e.couleurs = gomme(e.idees, e.couleurs, t); else if (typeof outil === 'string') e.couleurs = peintCouleur(e.couleurs, rvb(outil), t); else peintIdee(e.idees, outil, t);
  annonce('peinture');
}
toile.addEventListener('pointerdown', ev => { if (!passager.peindre || ev.button) return; memorise(outil === 'gomme' ? 'gommer' : 'peindre'); dernier = null; souris = ou(ev); coup(ev); });
toile.addEventListener('pointermove', ev => { if (!passager.peindre) return; souris = ou(ev); if (toile.hasPointerCapture(ev.pointerId)) coup(ev); dessine(); });
for (const t of ['pointerup', 'pointercancel']) toile.addEventListener(t, () => { dernier = null; dessine(); });
toile.addEventListener('pointerleave', () => { souris = null; dessine(); });

// Le cercle du pinceau, et pendant qu'on peint, ce qui est déjà couvert par l'outil : l'image, elle, arrive un peu après.
function dessine() {
  const c = calque.width = calque.height = Math.round(calque.clientWidth*devicePixelRatio); if (!souris || !c) return;
  const zone = dernier && (typeof outil === 'object' ? outil.zone?.map(v => v/100) : outil !== 'gomme' && e.couleurs ? Array.from({length:N}, (_,n) => e.couleurs[4*n+3]/255) : null);
  if (zone) {
    const p = document.createElement('canvas'); p.width = p.height = 16; const x = p.getContext('2d'), d = x.createImageData(16, 16);
    zone.forEach((v,n) => d.data.set(typeof outil === 'object' ? [255,216,74,90*v] : [...e.couleurs.slice(4*n, 4*n+3), 110*v], 4*n)); x.putImageData(d, 0, 0); ctx.drawImage(p, 0, 0, c, c);
  }
  for (const [couleur, large] of [['#000a', 4], ['#fff', 2]]) { ctx.beginPath(); ctx.arc(souris[0]*c, souris[1]*c, rayon()*c, 0, 7); ctx.strokeStyle = couleur; ctx.lineWidth = large*devicePixelRatio; ctx.stroke(); }
}

$('#grosseur').oninput = () => { souris = [.5,.5]; dessine(); }; $('#grosseur').onchange = () => { souris = null; dessine(); };
$('#teinte').oninput = ev => { memorise('changer la force des couleurs', 'teinte'); e.teinte = +ev.target.value; annonce('peinture'); };
$('#peint-vide').onclick = () => { memorise('effacer la peinture'); e.idees.forEach(i => delete i.zone); e.couleurs = null; annonce('peinture'); };
ecoute('idees', palette); ecoute('monde', illustre); ecoute('monde peinture', marque); surVignette(illustre); quand('pret', palette); geste();
