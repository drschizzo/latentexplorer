// La musique d'un trajet : la choisir, l'écouter pendant la lecture, et pousser la dérive avec ses basses. Le fichier est gardé par
// le serveur, dans musiques/ : la vidéo en a besoin, et on le retrouve en rechargeant la page.
import { caleSur, regleDuree } from './chemin.js';
import { annonce, e, ecoute, passager } from './etat.js';
import { arrete } from './curseur.js';
import { memorise } from './historique.js';
import { pouls, analyse } from './rythme.js';

const $ = s => document.querySelector(s), onde = $('#onde');
let chargee = {id:null}, demandee = null, sortie = null, source = null, zero = 0; // chargee : {id, son, rythme}
const voulue = () => e.trajet.musique, prete = () => voulue() && chargee.id === voulue().id;
const note = texte => $('#musique-etat').textContent = texte;

// On décode sans carte son : le navigateur n'en donne une qu'après un geste.
async function decode(octets) {
  const son = await new OfflineAudioContext(1, 1, 44100).decodeAudioData(octets), voie = new Float32Array(son.length);
  for (let c = 0; c < son.numberOfChannels; c++) son.getChannelData(c).forEach((v,k) => voie[k] += v/son.numberOfChannels);
  return {son, rythme:analyse(voie, son.sampleRate)};
}
async function choisit(fichier) {
  if (!fichier) return; arrete(); note('Écoute de la musique…'); $('#musique-zone').hidden = false;
  try {
    const octets = await fichier.arrayBuffer(), ecoutee = await decode(octets.slice(0)).catch(() => { throw new Error('ce fichier n’est pas une musique que le navigateur sait lire'); });
    const r = await fetch('musiques', {method:'POST', body:octets}).catch(() => null); if (!r?.ok) throw new Error((await r?.json().catch(() => null))?.raison ?? 'le serveur ne répond pas');
    const {id} = await r.json(); chargee = {id, ...ecoutee}; demandee = id;
    memorise('choisir une musique'); e.trajet.musique = {id, nom:fichier.name.replace(/\.[^.]+$/, ''), elan:voulue()?.elan ?? .4}; note(''); annonce('trajet');
  } catch (erreur) { affiche(); note(`Musique impossible : ${erreur.message}.`); $('#musique-zone').hidden = false; }
}
// Celle d'une carte rouverte, ou d'une page rechargée.
async function retrouve() {
  const m = voulue(); if (!m || e.onglet !== 'trajet' || demandee === m.id) return;
  demandee = m.id; note('Chargement…');
  try { const r = await fetch(`musiques/${m.id}`); if (!r.ok) throw 0; const ecoutee = await decode(await r.arrayBuffer()); if (demandee === m.id) { chargee = {id:m.id, ...ecoutee}; note(''); annonce('trajet'); } }
  catch { note('Fichier introuvable sur cet ordinateur.'); }
}
function affiche() {
  const m = voulue(); $('#musique-zone').hidden = !m; $('#musique-ajoute').hidden = !!m; onde.hidden = !prete(); if (!m) return;
  $('#musique-nom').textContent = $('#musique-nom').title = m.nom; $('#elan').value = m.elan;
  $('#cale').disabled = !prete() || !chargee.rythme.temps.length || e.trajet.points.length < 2; $('#toute').disabled = !prete() || e.trajet.points.length < 2;
}
// Les basses et les temps, sous les points du trajet. Appelé par montage.js, qui connaît l'échelle.
export function dessineOnde(marge, parSeconde) {
  if (!prete()) return; const {basses, temps} = chargee.rythme, large = chargee.son.duration*parSeconde, W = onde.width = Math.min(8000, Math.round(large)), H = onde.height = 26, x = onde.getContext('2d');
  onde.style.left = `${marge}px`; onde.style.width = `${large}px`; x.fillStyle = '#7fd1ff55';
  for (let k = 0; k < W; k++) { const v = basses[Math.floor(k/W*basses.length)]; x.fillRect(k, H - v*H, 1, v*H); }
  x.fillStyle = '#eceeea88'; if (parSeconde >= 22) temps.forEach(t => x.fillRect(Math.round(t/chargee.son.duration*W), 0, 1, 5));
}

// --- Pendant la lecture, c'est la musique qui donne l'heure.
export function demarre(t) {
  tais(); if (!prete()) return; sortie ??= new AudioContext(); sortie.resume();
  zero = sortie.currentTime + .03 - t; if (t >= chargee.son.duration) return;
  source = new AudioBufferSourceNode(sortie, {buffer:chargee.son}); source.connect(sortie.destination); source.start(sortie.currentTime + .03, t);
}
function tais() { source?.stop(); source = null; zero = null; }
export const heure = () => zero === null || sortie?.state !== 'running' ? null : Math.max(0, sortie.currentTime - zero - (sortie.outputLatency || 0));
export const poulsA = t => prete() && voulue().elan ? pouls(chargee.rythme, voulue().elan, t) : null;
ecoute('lecture', () => { if (!passager.lecture) tais(); });

$('#musique-fichier').onchange = ev => { choisit(ev.target.files[0]); ev.target.value = ''; };
$('#musique-retire').onclick = () => { arrete(); memorise('retirer la musique'); delete e.trajet.musique; note(''); annonce('trajet'); };
$('#elan').oninput = ev => { memorise('changer l’élan', 'elan'); e.trajet.musique.elan = +ev.target.value; annonce('trajet'); };
$('#cale').onclick = () => { arrete(); memorise('caler les points'); caleSur(e.trajet, chargee.rythme.temps); annonce('trajet'); };
$('#toute').onclick = () => { arrete(); memorise('changer la durée'); regleDuree(e.trajet, chargee.son.duration); annonce('trajet'); };
ecoute('trajet idees onglet', () => { affiche(); retrouve(); });
