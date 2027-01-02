// Sous l'image, ce qu'elle montre : le mélange du curseur ou une variante, et ce qu'on a peint par-dessus.
import { annonce, ecoute, legende, passager } from './etat.js';

const $ = s => document.querySelector(s);
const ecrit = (s, texte) => { if ($(s).textContent !== texte) $(s).textContent = $(s).title = texte; };
function affiche() {
  const {variante, melange, peint} = legende();
  ecrit('#source-quoi', variante ? 'Variante choisie' : 'Sous le curseur'); ecrit('#source-melange', melange);
  $('#source').classList.toggle('variante', variante); $('#au-curseur').hidden = !variante;
  $('#source-peint').hidden = !peint; ecrit('#source-peint-quoi', peint);
}
$('#au-curseur').onclick = () => { passager.essai = false; annonce('evolution'); };
ecoute('point monde idees peinture evolution onglet', affiche);
