// L'onglet « Évolution » : on choisit l'image qu'on préfère, et d'autres en naissent. Le mélange choisi s'affiche en grand à la
// place de celui du curseur, jusqu'à ce que le curseur bouge ; « Garder comme idée » le pose sur la carte.
import { livres } from './bibliotheque.js';
import { borne } from './espace.js';
import { annonce, contenuSimple, e, ecoute, essai, passager, recetteIci, sceneDe } from './etat.js';
import { portee, recolte } from './evolution.js';
import { memorise } from './historique.js';
import { detail } from './melange.js';
import { montre, surVignette, veut } from './vignettes.js';

const $ = s => document.querySelector(s), grille = $('#portee'), NOMBRE = 31;
let colonnes = 0;

const vivier = () => [...contenuSimple(), ...(e.audace > .3 ? livres() : [])];
function nait(parent) { e.evolution = {parent, rang:(e.evolution?.rang ?? 0) + 1, enfants:portee(parent.parents, vivier(), e.audace, NOMBRE)}; passager.essai = true; annonce('evolution'); }
function commence() { e.evolution = null; nait(recolte(recetteIci())); }

function rafraichit() {
  if (e.onglet !== 'evolution' || !colonnes) return veut('evolution', []);
  if (!e.evolution) return commence();
  const {parent, enfants, rang} = e.evolution, l = [parent, ...enfants.slice(0, 2*colonnes-1)]; grille.style.setProperty('--colonnes', colonnes);
  while (grille.children.length > l.length) grille.lastChild.remove();
  while (grille.children.length < l.length) { const b = document.createElement('button'), v = document.createElement('span'); v.className = 'vignette'; b.append(v); grille.append(b); }
  l.forEach((i,k) => {
    const b = grille.children[k]; b.title = `${k ? '' : 'Choisie : '}${detail(i.parents)}`; b.setAttribute('aria-label', b.title); b.setAttribute('aria-pressed', !k);
    b.onclick = () => { if (!k) { passager.essai = true; return annonce('evolution'); } memorise('choisir une variante'); nait(i); };
  });
  $('#generation').textContent = rang > 1 ? `Génération ${rang}. ` : ''; $('#audace').value = e.audace; $('#repart').disabled = !!essai();
  veut('evolution', l.map(sceneDe)); illustre();
}
function illustre() { if (e.onglet === 'evolution' && e.evolution) [e.evolution.parent, ...e.evolution.enfants].slice(0, grille.children.length).forEach((i,k) => montre(grille.children[k].firstChild, sceneDe(i))); }

$('#renouvelle').onclick = () => { memorise('d’autres variantes'); const {parent, rang} = e.evolution; e.evolution.rang = rang - 1; nait(parent); };
$('#repart').onclick = () => { memorise('repartir de cette image'); commence(); };
$('#audace').oninput = ev => e.audace = +ev.target.value;
$('#audace').onchange = () => $('#renouvelle').click();
surVignette(illustre); ecoute('evolution monde onglet idees', rafraichit); ecoute('point', () => { if (e.onglet === 'evolution') $('#repart').disabled = !!essai(); });
ecoute('onglet', () => { passager.essai = e.onglet === 'evolution' && !!e.evolution && passager.essai; });
new ResizeObserver(() => { const c = borne(Math.floor(grille.clientWidth/92), 3, 16); if (grille.clientWidth && c !== colonnes) { colonnes = c; rafraichit(); } }).observe(grille);
