// Voir l'image en grand, et la faire redessiner en très haute résolution. Chaque taille repart de la précédente : on
// obtient la même image, plus fine.
import { arrete } from './curseur.js';
import { aJour, rendu, secondes, telecharge, toile } from './image.js';
import { HD, envoie, infos, quand } from './serveur.js';

const $ = s => document.querySelector(s), fenetre = $('#grand'), vue = $('#vue'), cadre = $('#cadre');
// Les durées mesurées sur un M1 Max, pour une jauge qui avance entre deux nouvelles du serveur.
const DUREES = {512:6, 1024:23, 1536:68};
let id = 0, but = 0, cours = null, horloge = 0;

const obtenu = () => vue.width;
const suivant = () => infos.hd.find(c => c > obtenu());
function affiche(source) { vue.width = vue.height = source.width; const c = vue.getContext('2d'); if (source instanceof ImageData) c.putImageData(source, 0, 0); else c.drawImage(source, 0, 0); }
function bilan(texte) {
  $('#taille').textContent = texte ?? `${obtenu()} × ${obtenu()} pixels`;
  const s = suivant(), b = $('#affine'); b.hidden = !s || !!but; if (s) b.textContent = `Affiner en ${s} × ${s} (environ ${duree(s)} s)`;
  $('#interrompt').hidden = $('#jauge').hidden = !but;
}
const duree = c => Math.round(infos.hd.filter(t => t > obtenu() && t <= c).reduce((s,t) => s + DUREES[t], 0)/5)*5 || 5;
function avance() {
  if (!cours) return;
  const p = Math.max(cours.part, Math.min(.96, (performance.now()-cours.debut)/1000/DUREES[cours.cote])); $('#jauge').value = p;
  bilan(`Rendu en ${cours.cote} × ${cours.cote}… ${Math.round(p*100)} %`);
}
function demande(cote) {
  if (!fenetre.open) return;
  but = cote; if (!aJour()) return setTimeout(demande, 100, cote); // la dernière image est encore en route
  id = rendu.id; cours = {cote:infos.hd.find(c => c > obtenu()), part:0, debut:performance.now()};
  envoie({genre:'hd', id, cote}); clearInterval(horloge); horloge = setInterval(avance, 200); avance();
}
function finit() { but = 0; cours = null; clearInterval(horloge); }
function interrompt() { if (but) envoie({genre:'stop'}); finit(); bilan(); }

quand('message', m => {
  if (!but) return;
  if (m.avance === id) { if (cours.cote !== m.cote) cours = {cote:m.cote, debut:performance.now()}; cours.part = m.part; avance(); }
  if (m.hd_rate === id) { finit(); bilan('Rendu impossible, le détail est dans le terminal'); }
});
quand('perdu', () => { if (but) { finit(); bilan('Le serveur s’est arrêté pendant le rendu'); } });
quand(HD, ({id:recu, n, ms, pixels}) => {
  if (!fenetre.open || recu !== id || !but) return;
  affiche(pixels);
  if (n >= but) { finit(); bilan(`${n} × ${n} pixels${ms ? `, en ${secondes(ms)}` : ''}`); } else { cours = {cote:infos.hd.find(c => c > n), part:0, debut:performance.now()}; avance(); }
});

$('#agrandit').onclick = () => { arrete(); affiche(toile); cadre.classList.remove('reel'); fenetre.showModal(); bilan(); if (infos.hd.length) demande(1024); };
quand('pret', () => { $('#agrandit').textContent = infos.hd.length ? 'Très haute résolution' : 'Agrandir'; if (fenetre.open) bilan(); });
$('#affine').onclick = () => demande(suivant());
$('#interrompt').onclick = interrompt;
$('#garde').onclick = () => telecharge(vue);
$('#quitte').onclick = () => fenetre.close();
fenetre.onclose = interrompt;
// Un clic agrandit deux fois (ou jusqu'à un pixel pour un pixel), là où on a cliqué.
vue.onclick = ev => {
  if (!cadre.classList.contains('reel')) vue.style.setProperty('--reel', `${Math.max(vue.width/devicePixelRatio, 2*Math.min(vue.clientWidth, vue.clientHeight))}px`);
  const x = ev.offsetX/vue.clientWidth, y = ev.offsetY/vue.clientHeight, reel = cadre.classList.toggle('reel');
  if (reel) cadre.scrollTo(x*vue.clientWidth - cadre.clientWidth/2, y*vue.clientHeight - cadre.clientHeight/2);
};
