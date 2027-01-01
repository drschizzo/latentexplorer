// Ajouter une photo : la recadrer en carré, en proposer une description, et attendre que le serveur l'apprenne.
import { arrete } from './curseur.js';
import { ajouteIdee } from './idees.js';
import { envoie, infos, quand } from './serveur.js';

const $ = s => document.querySelector(s), fenetre = $('#photo'), vue = $('#photo-vue'), ctx = vue.getContext('2d', {willReadFrequently:true});
let chargee = false, enCours = false;
let demande = 0, ecrite = false; // la description demandée ; et si l'utilisateur a écrit la sienne, qu'on ne remplace pas

function affiche(texte = '', part = null) {
  $('#photo-etat').textContent = texte; $('#photo-jauge').hidden = !enCours;
  if (part === null) $('#photo-jauge').removeAttribute('value'); else $('#photo-jauge').value = part;
  vue.hidden = !chargee; $('#photo-invite').hidden = chargee;
  $('#photo-fichier').disabled = $('#photo-texte').disabled = enCours;
  $('#photo-lance').disabled = enCours || !chargee || !$('#photo-texte').value.trim();
  $('#photo-ferme').textContent = enCours ? 'Annuler' : 'Fermer';
}
async function charge(fichier) {
  if (!fichier || enCours) return;
  try {
    const image = await createImageBitmap(fichier), c = Math.min(image.width, image.height);
    ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, 256, 256); ctx.imageSmoothingQuality = 'high'; // le blanc : une image peut être transparente
    ctx.drawImage(image, (image.width-c)/2, (image.height-c)/2, c, c, 0, 0, 256, 256); image.close();
    chargee = true; $('#photo-texte').focus(); decris();
  } catch { affiche('Ce fichier n’est pas une image que le navigateur sait lire.'); }
}
function base64(octets) { let s = ''; for (let k = 0; k < octets.length; k += 8192) s += String.fromCharCode(...octets.subarray(k, k+8192)); return btoa(s); }

const pixels = () => base64(ctx.getImageData(0, 0, 256, 256).data);
function decris() {
  demande++; if (ecrite || !infos.descriptions) return affiche();
  $('#photo-texte').value = ''; affiche(envoie({genre:'decris', id:demande, pixels:pixels()}) ? 'Description en cours…' : '');
}

$('#photo-ouvre').onclick = () => { arrete(); chargee = ecrite = false; demande++; $('#photo-form').reset(); affiche(); fenetre.showModal(); };
$('#photo-ferme').onclick = () => fenetre.close();
fenetre.onclose = () => { if (enCours) { enCours = false; envoie({genre:'photo_stop'}); } };
$('#photo-fichier').onchange = ev => { charge(ev.target.files[0]); ev.target.value = ''; };
$('#photo-texte').oninput = () => { ecrite = !!$('#photo-texte').value.trim(); affiche(); };
$('#photo-texte').onkeydown = ev => { if (ev.key === 'Enter' && !ev.isComposing) { ev.preventDefault(); $('#photo-form').requestSubmit(); } };
$('#photo-zone').ondragover = ev => ev.preventDefault();
$('#photo-zone').ondrop = ev => { ev.preventDefault(); charge(ev.dataTransfer.files[0]); };
$('#photo-form').onsubmit = ev => {
  ev.preventDefault(); if ($('#photo-lance').disabled) return;
  enCours = envoie({genre:'photo', texte:$('#photo-texte').value.trim(), pixels:pixels()});
  affiche(enCours ? 'Préparation…' : 'Le serveur ne répond pas.');
};
quand('message', ({description, texte}) => {
  if (description !== demande || ecrite || enCours) return; // une autre photo, ou l'utilisateur a été plus rapide
  $('#photo-texte').value = texte; affiche(texte ? 'Description proposée : corrigez-la si elle se trompe.' : 'Pas de description proposée : écrivez la vôtre.');
});
quand('message', ({photo:p}) => {
  if (!p || !enCours) return; // annulée entre-temps
  if (p.etat === 'cours') return affiche(`Le modèle apprend la photo : ${Math.round(p.part*100)} %`, p.part);
  enCours = false;
  if (p.etat === 'rate') return affiche(`Photo impossible : ${p.raison}.`);
  fenetre.close(); ajouteIdee({texte:p.texte, photo:p.photo});
});
quand('perdu', () => { if (enCours) { enCours = false; affiche('Serveur arrêté : la photo n’a pas été ajoutée.'); } });
quand('pret', () => { $('#photo-ouvre').hidden = !infos.photos; });
