// Les petites images. Chacune est gardée sous la description exacte de ce qu'elle montre : on ne redessine que ce qui a
// changé, et une vignette périmée reste à l'écran jusqu'à ce que la nouvelle la remplace en fondu.
import { ecoute, passager } from './etat.js';
import { VIGNETTE, envoie, quand } from './serveur.js';

const MAX = 1500, CALME = 250;
const faites = new Map(), besoins = new Map(), lots = new Map();
const suites = [];
let numero = 0, minuteur = 0;
export const surVignette = f => suites.push(f);

const cle = scene => JSON.stringify(scene);
// `qui` annonce tout ce dont il a besoin, le plus important d'abord. Cela remplace sa demande précédente.
export function veut(qui, scenes) { besoins.set(qui, scenes.map(s => [cle(s), s])); programme(); }
function programme() { clearTimeout(minuteur); minuteur = setTimeout(demande, CALME); }
function demande() {
  if (passager.lecture) return;
  const manque = new Map([...besoins.values()].flat().filter(([c]) => !faites.has(c)));
  // Un lot vide annule ce que le serveur dessinait encore pour rien.
  if (envoie({genre:'vignettes', id:++numero, lot:[...manque.values()]})) lots.set(numero, [...manque.keys()]);
  for (const n of lots.keys()) if (n < numero - 20) lots.delete(n);
}
ecoute('lecture', programme); quand('pret', programme);
quand(VIGNETTE, ({id, n, pixels}) => {
  const c = lots.get(id)?.[n]; if (!c) return;
  const canvas = document.createElement('canvas'); canvas.width = pixels.width; canvas.height = pixels.height; canvas.getContext('2d').putImageData(pixels, 0, 0);
  faites.delete(c); faites.set(c, canvas); if (faites.size > MAX) faites.delete(faites.keys().next().value);
  suites.forEach(f => f());
});

// Montre la vignette d'une scène dans un élément (classe `vignette`), dès qu'elle existe.
export function montre(boite, scene) {
  const c = cle(scene), image = faites.get(c); boite.classList.toggle('attend', !image);
  if (!image || boite.montre === c) return;
  const calque = document.createElement('canvas'), avant = boite.querySelectorAll('canvas'); calque.width = image.width; calque.height = image.height;
  calque.getContext('2d').drawImage(image, 0, 0); boite.append(calque); boite.montre = c;
  calque.animate([{opacity:0}, {opacity:1}], {duration:avant.length ? 350 : 200}).finished.then(() => avant.forEach(a => a.remove()), () => {});
}
