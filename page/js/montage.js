// L'éditeur de trajets : des points de passage sur une ligne de temps, qu'on joue, qu'on déplace et qu'on recale.
import { borne, ecart, hybrides } from './espace.js';
import { ajoute, chemin, duree, propose, regleDuree, reglePause, regleTemps, retire } from './chemin.js';
import { annonce, e, ecoute, passager, scene, trajetVide } from './etat.js';
import { arrete, pose } from './curseur.js';
import { pleine } from './melange.js';
import { memorise } from './historique.js';
import { demarre, dessineOnde, heure, poulsA } from './musique.js';
import { trajetSuit } from './carte.js';
import { montre, surVignette, veut } from './vignettes.js';

const $ = s => document.querySelector(s), piste = $('#piste'), bande = $('#bande'), tete = $('#tete'), marge = 34;
const points = () => e.trajet.points, secondes = t => t.toFixed(1).replace('.', ',');
let parSeconde = 40, echelleFigee = false, parcours = null;

// Le trajet calculé, refait seulement quand le trajet ou les idées changent.
const lieu = t => (parcours ??= chemin(e.trajet, e.trajet.regulier ? e.idees : null))?.(t);
ecoute('trajet monde idees', () => parcours = null);

// Parcourir le trajet emporte le curseur : on garde l'endroit où il était, s'il n'était pas déjà sur le trajet.
function quitte() { const p = lieu(passager.tete); if (p && ecart(p, e) > .005) memorise('parcourir le trajet'); }

// Place la tête de lecture, et le curseur avec elle.
function va(t) { passager.tete = t; const p = lieu(t); if (p) pose(p); montreTete(); }
function choisit(k, sansAller) { arrete(); passager.point = k; annonce('trajet'); if (k >= 0 && !sansAller) { quitte(); va(points()[k].t); } }
function modifie(f, nom = 'modifier le trajet') { memorise(nom); f(); annonce('trajet'); }

// --- Lecture
let dernier = 0;
function joue() {
  if (passager.lecture) return arrete();
  if (points().length < 2) return;
  arrete(); quitte(); if (passager.tete >= duree(e.trajet) - .05) passager.tete = 0;
  passager.lecture = true; passager.point = -1; annonce('lecture', 'trajet'); dernier = performance.now(); demarre(passager.tete); requestAnimationFrame(image);
}
function image(t) {
  if (!passager.lecture) return;
  const fin = duree(e.trajet); let ici = heure() ?? passager.tete + Math.min(.25, Math.max(0, t-dernier)/1000); dernier = t;
  if (ici >= fin) { if (e.trajet.boucle) { ici %= fin; demarre(ici); } else { va(fin); return arrete(); } }
  passager.pouls = poulsA(ici); va(ici);
  const x = marge + ici*parSeconde; if (x > piste.scrollLeft + piste.clientWidth - 40 || x < piste.scrollLeft) piste.scrollLeft = x - 60;
  requestAnimationFrame(image);
}
ecoute('lecture', () => { if (!passager.lecture && passager.pouls) { passager.pouls = null; annonce('point'); } // à l'arrêt, l'image revient sans le sursaut
  $('#joue').textContent = passager.lecture ? 'Pause' : 'Lire'; $('#joue').setAttribute('aria-pressed', passager.lecture); });

// --- La ligne de temps
const reperes = [];
function repere(k) {
  const n = document.createElement('button'), v = document.createElement('span'), t = document.createElement('span'), p = document.createElement('span');
  n.className = 'repere'; n.type = 'button'; v.className = 'vignette'; t.className = 'temps'; p.className = 'pause'; n.append(p, v, t); Object.assign(n, {vignette:v, temps:t, pause:p});
  let x0, t0, bouge;
  n.onpointerdown = ev => { ev.stopPropagation(); n.setPointerCapture(ev.pointerId); x0 = ev.clientX; t0 = points()[k].t; bouge = false; };
  n.onpointermove = ev => {
    if (!n.hasPointerCapture(ev.pointerId) || (!bouge && Math.abs(ev.clientX-x0) < 4)) return;
    if (!bouge) { bouge = true; echelleFigee = true; choisit(k, true); memorise('déplacer un point'); }
    regleTemps(points(), k, t0 + (ev.clientX-x0)/parSeconde, e.trajet.suite); annonce('trajet'); va(points()[k].t);
  };
  n.onpointerup = n.onpointercancel = () => { if (bouge) { echelleFigee = false; annonce('trajet'); } };
  n.onclick = () => { if (!bouge) choisit(k); bouge = false; };
  n.onkeydown = ev => {
    const d = {ArrowLeft:-.1, ArrowRight:.1}[ev.key];
    if (d) { ev.preventDefault(); choisit(k, true); modifie(() => regleTemps(points(), k, points()[k].t + d, e.trajet.suite)); va(points()[k].t); }
    if (ev.key === 'Delete' || ev.key === 'Backspace') { ev.preventDefault(); choisit(k, true); supprime(); }
  };
  bande.insertBefore(n, tete); return n;
}
function affiche() {
  const l = points(), fin = duree(e.trajet), actif = e.onglet === 'trajet', p = l[passager.point];
  veut('trajet', actif ? l.map(scene) : []); if (!actif) return;
  while (reperes.length > l.length) reperes.pop().remove();
  while (reperes.length < l.length) reperes.push(repere(reperes.length));
  if (!echelleFigee) parSeconde = borne((piste.clientWidth - 2*marge - 20)/Math.max(fin, 8), 22, 90);
  bande.style.width = `${Math.max(piste.clientWidth, 2*marge + fin*parSeconde + 20)}px`;
  dessineOnde(marge, parSeconde); const pas = parSeconde > 55 ? 1 : parSeconde > 30 ? 2 : 5; bande.style.setProperty('--pas', `${pas*parSeconde}px`);
  $('#regle').replaceChildren(...Array.from({length:Math.floor((bande.clientWidth-marge)/(pas*parSeconde))+1}, (_,k) => { const s = document.createElement('span'); s.textContent = `${k*pas} s`; s.style.left = `${marge + k*pas*parSeconde}px`; return s; }));
  l.forEach((q,k) => {
    const n = reperes[k]; n.style.left = `${marge + q.t*parSeconde}px`; n.temps.textContent = k+1; n.pause.style.width = `${(q.pause||0)*parSeconde}px`;
    n.setAttribute('aria-pressed', k === passager.point); n.setAttribute('aria-label', `Point ${k+1}, à ${secondes(q.t)} secondes`); n.style.zIndex = k === passager.point ? 3 : 1;
  });
  const boucle = e.trajet.boucle && l.length > 1; $('#fin').hidden = !boucle; $('#fin').style.left = `${marge + fin*parSeconde}px`;
  illustre(); montreTete();

  $('#invite').hidden = l.length > 0; $('#joue').disabled = l.length < 2; $('#vide').disabled = !l.length;
  $('#boucle').checked = e.trajet.boucle; $('#regulier').checked = e.trajet.regulier; $('#suite').checked = !!e.trajet.suite;
  valeur($('#duree'), fin); $('#duree').disabled = l.length < 2;
  $('#fiche').hidden = !p; $('#reglages').hidden = !!p; $('#rang').textContent = `Point ${passager.point+1}`; $('#clique').hidden = !l.length;
  $('#instant').disabled = passager.point === 0; valeur($('#instant'), p?.t); valeur($('#arret'), p?.pause || 0);
}
const valeur = (champ, v) => { if (document.activeElement !== champ) champ.value = v === undefined ? '' : Math.round(v*100)/100; };
function illustre() { if (e.onglet === 'trajet') points().forEach((p,k) => { if (reperes[k]) montre(reperes[k].vignette, scene(p)); }); }
function montreTete() {
  tete.style.transform = `translateX(${marge + passager.tete*parSeconde}px)`; tete.hidden = !points().length;
  $('#horloge').textContent = `${secondes(passager.tete)} / ${secondes(duree(e.trajet))} s`;
}
// Cliquer ou glisser sur la ligne de temps parcourt le trajet.
const defile = ev => { const r = bande.getBoundingClientRect(); va(borne((ev.clientX-r.left-marge)/parSeconde, 0, duree(e.trajet))); };
piste.onpointerdown = ev => { if (!points().length || ev.offsetY > piste.clientHeight && ev.target === piste) return; quitte(); choisit(-1); piste.setPointerCapture(ev.pointerId); defile(ev); };
piste.onpointermove = ev => { if (piste.hasPointerCapture(ev.pointerId)) defile(ev); };

// --- Les commandes
function supprime() { const k = passager.point; if (k < 0) return; modifie(() => { retire(points(), k); passager.point = Math.min(k, points().length-1); }); if (passager.point >= 0) va(points()[passager.point].t); else { passager.tete = 0; montreTete(); } }
$('#joue').onclick = joue;
$('#ajoute').onclick = () => {
  arrete(); let k; const {x,y,z} = e, l = points();
  modifie(() => { k = ajoute(l, {x,y,z}, passager.tete); passager.point = k; }); passager.tete = l[k].t; montreTete();
};
$('#propose').onclick = () => { arrete(); modifie(() => { e.trajet = {...trajetVide(), boucle:true, regulier:e.trajet.regulier, musique:e.trajet.musique, points:propose(e.idees.filter(pleine), hybrides(e.idees))}; passager.point = -1; }); passager.tete = 0; joue(); };
$('#fiche-ferme').onclick = () => choisit(-1);
$('#vide').onclick = () => { arrete(); modifie(() => { e.trajet.points = []; passager.point = -1; }); passager.tete = 0; montreTete(); };
$('#replace').onclick = () => { const k = passager.point, {x,y,z} = e; modifie(() => Object.assign(points()[k], {x,y,z})); va(points()[k].t); };
$('#supprime').onclick = supprime;
for (const c of ['boucle', 'regulier', 'suite']) $('#'+c).onchange = ev => { arrete(); modifie(() => e.trajet[c] = ev.target.checked); va(Math.min(passager.tete, duree(e.trajet))); };
const nombre = (id, f) => $(id).onchange = ev => { const v = parseFloat(ev.target.value.replace(',', '.')); arrete(); if (v >= 0) modifie(() => f(v)); ev.target.blur(); affiche(); va(points()[passager.point]?.t ?? Math.min(passager.tete, duree(e.trajet))); };
nombre('#instant', v => regleTemps(points(), passager.point, v, e.trajet.suite));
nombre('#arret', v => reglePause(points(), passager.point, v));
nombre('#duree', v => regleDuree(e.trajet, v));

// Depuis l'espace : choisir un point, ou le déplacer là où il est.
trajetSuit.choisit = (k, sansAller) => { if (e.onglet !== 'trajet') { e.onglet = 'trajet'; annonce('onglet'); } choisit(k, sansAller); if (sansAller) memorise('déplacer un point'); };
trajetSuit.deplace = (k, p) => { Object.assign(points()[k], p); passager.tete = points()[k].t; annonce('trajet'); pose(p); };

// Ailleurs que dans un champ : espace pour jouer.
addEventListener('keydown', ev => {
  if (e.onglet !== 'trajet' || ev.target.matches('textarea, input:not([type=checkbox]):not([type=range])') || document.querySelector('dialog[open]')) return;
  if (ev.key === ' ' && !ev.target.matches('button, input')) { ev.preventDefault(); joue(); }
});
surVignette(illustre); ecoute('trajet monde idees onglet', affiche);
new ResizeObserver(affiche).observe(piste);
