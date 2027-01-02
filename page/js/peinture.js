// Peindre sur l'image : avec une idée, qui prend la place peinte, ou avec une couleur, que le modèle suit à sa façon.
// La peinture appartient à la carte, pas à un point de l'espace : en déplaçant le curseur, le reste de l'image change autour.
import { annonce, e, ecoute, nom, partsIci, passager, scene } from './etat.js';
import { ecart } from './espace.js';
import { memorise } from './historique.js';
import { toile } from './image.js';
import { nomCourt, pleine } from './melange.js';
import { N, gomme, peintCouleur, peintIdee, tache } from './pinceau.js';
import { infos, quand } from './serveur.js';
import { montre, surVignette } from './vignettes.js';

const $ = s => document.querySelector(s), calque = $('#pinceau'), ctx = calque.getContext('2d');
const COULEURS = {blanc:'#f4f1ea', noir:'#141414', rouge:'#c8201f', orange:'#ee7a1f', jaune:'#f4cf3a', vert:'#2f8a4a', bleu:'#2352c4', violet:'#6a2f9a'};
let outil = null, dernier = null, souris = null, voir = null; // outil : une idée, une couleur '#rrggbb', ou 'gomme'. voir : l'idée dont on montre la place, ou 'tout'
const rvb = c => [1,3,5].map(k => parseInt(c.slice(k, k+2), 16));
const peint = () => e.idees.some(i => i.zone) || !!e.couleurs;

// --- La palette
function bouton(valeur, titre, classe, contenu) {
  const b = document.createElement('button'); b.type = 'button'; b.className = classe; b.title = titre; b.setAttribute('aria-label', titre); b.valeur = valeur; b.onclick = () => choisit(valeur);
  if (typeof valeur === 'object') montreAuSurvol(b, valeur);
  if (contenu) b.append(contenu); return b;
}
function palette() {
  const idees = infos.pinceau ? e.idees.filter(pleine) : []; // le Neural Engine ne sait peindre que des couleurs
  $('#palette-idees').replaceChildren(...idees.map(i => { const v = document.createElement('span'); v.className = 'vignette'; const b = bouton(i, nom(i), 'ton', v); b.vignette = v; return b; }));
  // Annuler refait les objets : on retrouve la même idée à sa place.
  if (outil !== null && typeof outil === 'object' && !idees.includes(outil)) outil = idees.find(i => ecart(i, outil) < 1e-9) ?? null;
  if (passager.peindre) parDefaut();
  illustre(); marque();
}
// Sans choix de l'utilisateur, l'idée qui compte le moins sous le curseur : peinte, elle se verra.
function parDefaut() {
  if (outil !== null) return;
  const l = partsIci(), part = i => l?.get(i) ?? 0, idees = infos.pinceau ? e.idees.filter(pleine) : []; outil = idees.length ? idees.reduce((a,b) => part(b) < part(a) ? b : a) : COULEURS.rouge;
}
function illustre() { for (const b of $('#palette-idees').children) montre(b.vignette, scene(b.valeur)); }
function choisit(o) { outil = o; marque(); }
function marque() {
  document.querySelectorAll('#palette button').forEach(b => { b.setAttribute('aria-pressed', b.valeur === outil); b.classList.toggle('peinte', !!b.valeur?.zone); });
  $('#teinte-zone').hidden = !e.couleurs; $('#gomme').disabled = !peint(); $('#teinte').value = e.teinte; aide();
}
function aide() {
  if (!passager.peindre) return;
  const deja = outil && typeof outil === 'object' && (partsIci()?.get(outil) ?? 0) > .9;
  $('#peint-aide').textContent = outil === 'gomme' ? 'Retire les idées et les couleurs peintes.'
    : deja ? `« ${nomCourt(outil)} » remplit déjà l’image : peignez-en une autre, ou éloignez le curseur.`
    : `${typeof outil === 'object' ? `Place « ${nomCourt(outil)} » où vous peignez` : 'Donne une couleur, que le modèle suit à sa façon'}. La peinture reste là quand le curseur bouge ; le reste de l’image suit le curseur.`;
}
// Montrer où c'est peint, au survol de l'idée dans la palette ou de la ligne sous l'image.
function montreAuSurvol(n, quoi) {
  for (const t of ['pointerenter', 'focus']) n.addEventListener(t, () => { voir = quoi; dessine(); });
  for (const t of ['pointerleave', 'blur']) n.addEventListener(t, () => { voir = null; dessine(); });
}
montreAuSurvol($('#source-peint'), 'tout');
$('#palette-couleurs').append(...Object.entries(COULEURS).map(([n,c]) => { const b = bouton(c, `Peindre en ${n}`, 'ton couleur'); b.style.background = c; return b; }));
$('#couleur').oninput = ev => { $('#couleur').parentNode.style.background = ev.target.value; choisit(ev.target.value); };
$('#couleur').onclick = ev => choisit(ev.target.value);
Object.assign($('#gomme'), {valeur:'gomme', onclick:() => choisit('gomme')});

// --- Les deux gestes sur l'image
function geste() {
  const p = passager.peindre; if (p) parDefaut(); $('#derive-zone').hidden = p; $('#palette').hidden = !p; toile.classList.toggle('peindre', p);
  document.querySelectorAll('#geste button').forEach(b => b.setAttribute('aria-pressed', (b.dataset.geste === 'peindre') === p)); souris = null; marque(); dessine();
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

// Un voile jaune là où ces idées sont peintes, et les couleurs telles quelles.
function couvre(idees, couleurs) {
  const p = document.createElement('canvas'); p.width = p.height = 16; const x = p.getContext('2d'), d = x.createImageData(16, 16);
  for (let n = 0; n < N; n++) {
    const v = Math.min(1, idees.reduce((s,i) => s + (i.zone?.[n] ?? 0)/100, 0)), a = couleurs && e.couleurs ? e.couleurs[4*n+3] : 0;
    d.data.set(v*255 >= a ? [255,216,74,130*v] : [...e.couleurs.slice(4*n, 4*n+3), .7*a], 4*n);
  }
  x.putImageData(d, 0, 0); ctx.drawImage(p, 0, 0, calque.width, calque.height);
}
// Le cercle du pinceau, et pendant qu'on peint, ce qui est déjà couvert par l'outil : l'image, elle, arrive un peu après.
function dessine() {
  const c = calque.width = calque.height = Math.round(calque.clientWidth*devicePixelRatio); if (!c) return;
  if (voir) couvre(voir === 'tout' ? e.idees : [voir], voir === 'tout'); if (!souris) return;
  const zone = dernier && (typeof outil === 'object' ? outil.zone?.map(v => v/100) : outil !== 'gomme' && e.couleurs ? Array.from({length:N}, (_,n) => e.couleurs[4*n+3]/255) : null);
  if (zone) {
    const p = document.createElement('canvas'); p.width = p.height = 16; const x = p.getContext('2d'), d = x.createImageData(16, 16);
    zone.forEach((v,n) => d.data.set(typeof outil === 'object' ? [255,216,74,90*v] : [...e.couleurs.slice(4*n, 4*n+3), 110*v], 4*n)); x.putImageData(d, 0, 0); ctx.drawImage(p, 0, 0, c, c);
  }
  for (const [couleur, large] of [['#000a', 4], ['#fff', 2]]) { ctx.beginPath(); ctx.arc(souris[0]*c, souris[1]*c, rayon()*c, 0, 7); ctx.strokeStyle = couleur; ctx.lineWidth = large*devicePixelRatio; ctx.stroke(); }
}

$('#grosseur').oninput = () => { souris = [.5,.5]; dessine(); }; $('#grosseur').onchange = () => { souris = null; dessine(); };
$('#teinte').oninput = ev => { memorise('changer la force des couleurs', 'teinte'); e.teinte = +ev.target.value; annonce('peinture'); };
$('#peint-vide').onclick = () => { memorise('effacer la peinture'); e.idees.forEach(i => delete i.zone); e.couleurs = null; voir = null; dessine(); annonce('peinture'); };
ecoute('idees', palette); ecoute('monde', illustre); ecoute('monde peinture', marque); ecoute('point evolution onglet', aide); surVignette(illustre); quand('pret', palette); geste();
