// L'onglet « Évolution » : on choisit l'image qu'on préfère, et d'autres en naissent. Le mélange choisi s'affiche en grand à la
// place de celui du curseur, jusqu'à ce que le curseur bouge ou qu'on modifie la carte ; « Garder comme idée » le pose sur la carte.
import { livres } from './bibliotheque.js';
import { borne } from './espace.js';
import { annonce, contenuSimple, e, ecoute, essai, passager, recetteIci, sceneDe } from './etat.js';
import { portee, recolte } from './evolution.js';
import { memorise } from './historique.js';
import { detail } from './melange.js';
import { montre, surVignette, veut } from './vignettes.js';

const $ = s => document.querySelector(s), grille = $('#portee'), NOMBRE = 31;
let colonnes = 0, minuteur = 0;

const vivier = () => [...contenuSimple(), ...(e.audace > .3 ? livres() : [])];
function nait(parent, montre = true) { e.evolution = {parent, rang:(e.evolution?.rang ?? 0) + 1, enfants:portee(parent.parents, vivier(), e.audace, NOMBRE)}; passager.essai = montre; annonce('evolution'); }
function commence() { e.evolution = null; nait(recolte(recetteIci()), false); } // c'est déjà l'image du curseur
// Tant qu'on n'a rien choisi, ce sont des variantes de l'image : elles suivent le curseur et la carte, après un moment de calme.
// Ensuite la lignée vit sa vie, et garde ses idées même si on les retire de la carte.
function suit() {
  clearTimeout(minuteur); if (e.onglet !== 'evolution' || !colonnes || e.evolution?.rang !== 1) return;
  minuteur = setTimeout(() => {
    if (e.onglet !== 'evolution' || e.evolution?.rang !== 1 || essai()) return; if (passager.lecture) return suit();
    if (JSON.stringify(recolte(recetteIci()).parents) !== JSON.stringify(e.evolution.parent.parents)) commence();
  }, 500);
}

function rafraichit() {
  if (e.onglet !== 'evolution' || !colonnes) return veut('evolution', []);
  if (!e.evolution) return commence();
  const {parent, enfants, rang} = e.evolution, l = [parent, ...enfants.slice(0, 2*colonnes-1)]; grille.style.setProperty('--colonnes', colonnes);
  while (grille.children.length > l.length) grille.lastChild.remove();
  while (grille.children.length < l.length) { const b = document.createElement('button'), v = document.createElement('span'); v.className = 'vignette'; b.append(v); grille.append(b); }
  l.forEach((i,k) => {
    const b = grille.children[k]; b.title = `${k ? '' : rang > 1 ? 'Choisie : ' : 'Départ : '}${detail(i.parents)}`; b.setAttribute('aria-label', b.title); b.setAttribute('aria-pressed', !k && !!essai());
    b.onclick = () => { if (!k) { passager.essai = true; return annonce('evolution'); } memorise('choisir une variante'); nait(i); };
  });
  etatLignee(); $('#audace').value = e.audace;
  veut('evolution', l.map(sceneDe)); illustre();
}
// La lignée reste là quand l'image revient au curseur : il faut dire laquelle des deux on voit.
function etatLignee() {
  const {rang, parent} = e.evolution, v = !!essai(), carte = new Set(contenuSimple().map(i => i.texte)), hors = [...new Set(parent.parents.filter(i => !carte.has(i.texte)).map(i => i.nom))]; grille.firstChild?.setAttribute('aria-pressed', v); $('#repart').disabled = v;
  $('#generation').textContent = $('#generation').title = rang > 1 && !v ? 'L’image suit le curseur. Cliquez une variante pour reprendre la lignée.' : `${rang > 1 ? `Génération ${rang}. ` : ''}${hors.length && rang > 1 ? `Hors de la carte : ${hors.join(', ')}. ` : ''}Cliquez votre préférée, d’autres en naissent.${e.audace > .3 ? ' La bibliothèque s’invite.' : ''}`;
}
function illustre() { if (e.onglet === 'evolution' && e.evolution) [e.evolution.parent, ...e.evolution.enfants].slice(0, grille.children.length).forEach((i,k) => montre(grille.children[k].firstChild, sceneDe(i))); }

$('#renouvelle').onclick = () => { memorise('d’autres variantes'); if (e.evolution.rang === 1 && !essai()) return commence(); const {parent, rang} = e.evolution; e.evolution.rang = rang - 1; nait(parent, passager.essai); };
$('#repart').onclick = () => { memorise('repartir de cette image'); commence(); };
$('#audace').oninput = ev => { e.audace = +ev.target.value; etatLignee(); };
$('#audace').onchange = () => $('#renouvelle').click();
surVignette(illustre); ecoute('evolution monde onglet idees', rafraichit); ecoute('point', () => { if (e.onglet === 'evolution' && e.evolution) etatLignee(); });
ecoute('point monde idees evolution onglet', suit);
ecoute('onglet', () => { passager.essai = e.onglet === 'evolution' && !!e.evolution && passager.essai; });
new ResizeObserver(() => { const c = borne(Math.floor(grille.clientWidth/92), 3, 16); if (grille.clientWidth && c !== colonnes) { colonnes = c; rafraichit(); } }).observe(grille);
