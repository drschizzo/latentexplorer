// L'export d'un trajet en vidéo. Le serveur travaille seul : on peut continuer à explorer, ou même recharger la page.
import { duree, film } from './chemin.js';
import { arrete } from './curseur.js';
import { e, ecoute, ideesPleines, reglages } from './etat.js';
import { poulsA } from './musique.js';
import { envoie, infos, quand } from './serveur.js';

const $ = s => document.querySelector(s), fenetre = $('#film');
// Secondes par image et par image clé, mesurées sur un M1 Max : une estimation avant de lancer.
const IMAGE = .09, CLE = {512:6, 1024:29};
let nouvelles = null, demande = false;

const cote = () => +$('#film-cote').value, ips = () => +$('#film-ips').value, hd = () => $('#film-hd').checked && !$('#film-hd').disabled;
const enCours = () => demande || nouvelles?.etat === 'cours';
const temps = s => s < 60 ? `${Math.max(5, Math.ceil(s/5)*5)} s` : `${Math.ceil(s/60)} min`;
const prepare = () => film(e.trajet, ideesPleines(), ips());
const musique = () => e.trajet.musique ? {musique:e.trajet.musique.id, ...(poulsA(0) && {pouls:Array.from({length:prepare().images}, (_,k) => poulsA(k/ips()))})} : {};
// Le serveur place les clés selon les images ; avant de les voir, le changement des parts en donne une idée.
const clesEnviron = p => 2 + 7*p.slice(1).reduce((s,l,k) => s + l.reduce((d,w,i) => d + Math.abs(w - p[k][i]), 0), 0);
function affiche() {
  $('#exporte').disabled = e.trajet.points.length < 2 || !infos.pret; $('#exporte').textContent = enCours() ? `Export… ${Math.round((nouvelles?.part || 0)*100)} %` : 'Exporter en vidéo';
  if (!fenetre.open) return;
  const c = enCours(), n = nouvelles, petit = cote() === 256;
  $('#film-hd').disabled = c || petit || !infos.hd.length;
  for (const s of ['#film-cote', '#film-ips']) $(s).disabled = c;
  $('#film-lance').hidden = c; $('#film-stop').hidden = $('#film-jauge').hidden = !c; $('#film-lance').disabled = !infos.pret || !infos.film;
  $('#film-jauge').value = n?.part || 0;
  const fini = n?.etat === 'fini' && !c; $('#film-fini').hidden = !fini;
  if (fini) {
    const url = `films/${encodeURIComponent(n.nom)}`, v = $('#film-vue'), l = $('#film-lien');
    if (v.dataset.nom !== n.nom) { v.dataset.nom = n.nom; v.src = url; }
    l.href = url; l.download = n.nom; l.textContent = `Enregistrer (${(n.poids/1e6).toFixed(1).replace('.', ',')} Mo)`;
  }
  $('#film-etat').textContent = c ? (n?.reste == null ? 'Export lancé, estimation dans un instant…' : `Encore ${temps(n.reste)} environ. Vous pouvez fermer cette fenêtre.`)
    : !infos.pret ? 'Le serveur ne répond pas.' : !infos.film ? 'Il manque ffmpeg pour créer des vidéos : voir le README.'
    : n?.etat === 'rate' ? `Export impossible : ${n.raison}.` : n?.etat === 'arrete' ? `Export interrompu. ${estime()}` : estime();
}
function estime() {
  const p = prepare(), s = p.images*IMAGE + (hd() ? clesEnviron(p.parts)*CLE[cote()] : 0);
  return `Vidéo de ${duree(e.trajet).toFixed(1).replace('.', ',')} s, ${p.images} images. Comptez environ ${temps(s)}.`;
}
$('#exporte').onclick = () => { arrete(); fenetre.showModal(); affiche(); };
$('#film-ferme').onclick = () => fenetre.close();
fenetre.onclose = () => $('#film-vue').pause();
for (const s of ['#film-cote', '#film-ips', '#film-hd']) $(s).onchange = affiche;
$('#film-lance').onclick = () => {
  demande = envoie({genre:'film', cote:cote(), ips:ips(), ...reglages(), hd:hd(), ...prepare(), ...musique()}); nouvelles = null; affiche();
};
$('#film-stop').onclick = () => envoie({genre:'film_stop'});
quand('message', m => { if (m.film) { nouvelles = m.film; demande = false; affiche(); } });
quand('perdu', () => { nouvelles = null; demande = false; affiche(); });
quand('pret', affiche);
ecoute('trajet monde idees onglet', affiche);
affiche();
