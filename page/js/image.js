// L'image en direct, sa dérive, et le rendu HD à l'arrêt.
import { ecart } from './espace.js';
import { annonce, e, ecoute, essai, ideesPleines, nom, passager, sceneVivante } from './etat.js';
import { memorise } from './historique.js';
import { HD, IMAGE, envoie, infos, quand } from './serveur.js';

const $ = s => document.querySelector(s);
export const toile = $('#image');
const ctx = toile.getContext('2d');
let numero = 0, enVol = false, sale = true, rythme = 0, minuteurHD = 0;
const suites = [];
export const surImage = f => suites.push(f);
// Le rendu affiché : son numéro de demande, et le plus grand côté déjà obtenu.
export const rendu = {id:0, cote:256};

// Une seule demande à la fois : la suivante part au retour de l'image, avec l'état le plus récent.
function demande() {
  if (enVol || !sale || !infos.pret) return;
  const scene = sceneVivante(); // d'abord : si elle échouait après, on attendrait pour toujours une image jamais demandée
  sale = false; enVol = true; clearTimeout(minuteurHD); envoie({genre:'image', id:++numero, ...scene});
}
ecoute('point monde idees peinture evolution onglet', () => { sale = true; demande(); });
quand('pret', () => { enVol = false; sale = true; demande(); });
quand('perdu', () => { enVol = false; dit('Serveur arrêté. Nouvelle tentative…'); });

export const dit = texte => $('#etat').textContent = texte;
const bilan = suite => { dit(suite || `En direct, ${Math.round(rythme)} ms par image`); $('#etat').title = `${Math.round(rythme)} ms par image, ${infos.moteur}`; };
export const secondes = ms => `${(ms/1000).toFixed(1).replace('.', ',')} s`;
function affiche(pixels) {
  if (toile.width !== pixels.width) toile.width = toile.height = pixels.width;
  ctx.putImageData(pixels, 0, 0); suites.forEach(f => f());
}
quand(IMAGE, ({id, ms, pixels}) => {
  enVol = false; Object.assign(rendu, {id, cote:256}); affiche(pixels);
  rythme = rythme ? rythme*.6 + ms*.4 : ms; bilan(); demande(); prevoitHD();
});

// Après un moment de calme, un modèle plus gros redessine l'image. Le moindre mouvement l'interrompt.
export const aJour = () => !enVol && !sale && !passager.lecture;
function prevoitHD() {
  clearTimeout(minuteurHD);
  if (infos.hd.length && e.hd && !passager.lecture) minuteurHD = setTimeout(() => {
    if (aJour() && rendu.cote < 512 && envoie({genre:'hd', id:numero, cote:512})) bilan('Rendu HD en cours…');
  }, 900);
}
quand(HD, ({id, n, ms, pixels}) => {
  if (id !== numero || sale || n !== 512) return;
  rendu.cote = n; affiche(pixels); bilan(`HD en ${secondes(ms)}`);
});
quand('message', m => {
  if (m.erreur) { enVol = false; dit(m.erreur); demande(); } // ce qui a changé entre-temps n'attend pas le prochain geste
  if (m.hd_rate === numero) bilan(`Rendu HD impossible : ${m.raison}`);
});
ecoute('lecture', () => { if (!passager.lecture) prevoitHD(); });
function boutonHD() { $('#hd-zone').hidden = !infos.hd.length; $('#hd').checked = e.hd; }
quand('pret', boutonHD);
$('#hd').onchange = () => { e.hd = $('#hd').checked; if (e.hd) prevoitHD(); else { clearTimeout(minuteurHD); envoie({genre:'stop'}); bilan(); } annonce(); };

// Glisser sur l'image fait dériver l'idée la plus proche. Une idée encore vide n'est pas dans l'image : elle ne compte pas.
export const proche = () => essai() ?? ideesPleines().reduce((a,b) => ecart(b, e) < ecart(a, e) ? b : a);
function derive(dx, dy) { const i = proche(); memorise('faire dériver l’image', 'derive'); i.u += dx*.008; i.v += dy*.008; annonce('monde'); }
ecoute('point monde idees evolution onglet', () => { const t = essai() ? 'la variante choisie' : nom(proche()); $('#derive-sujet').textContent = $('#derive-sujet').title = t; });
toile.onpointerdown = ev => toile.setPointerCapture(ev.pointerId);
toile.onpointermove = ev => { if (!passager.peindre && toile.hasPointerCapture(ev.pointerId)) derive(ev.movementX, ev.movementY); };
toile.onkeydown = ev => {
  const f = {ArrowLeft:[-8,0], ArrowRight:[8,0], ArrowUp:[0,-8], ArrowDown:[0,8]}[ev.key]; if (!f) return;
  ev.preventDefault(); derive(...f);
};
export function telecharge(canvas) {
  canvas.toBlob(b => {
    const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = `latent-${canvas.width}-${Date.now()}.png`; a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  });
}
$('#png').onclick = () => telecharge(toile);
for (const r of ['variete', 'derive']) { ecoute('monde', () => $('#'+r).value = e[r]); $('#'+r).oninput = ev => { memorise('changer un réglage', r); e[r] = +ev.target.value; annonce('monde'); }; }
