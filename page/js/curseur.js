// Déplacer le curseur, tout de suite ou en glissant, et tourner la vue.
import { VUE, borne, tourne } from './espace.js';
import { ENTIERE, annonce, e, ecoute, passager } from './etat.js';

let glissade = 0;
export const arrete = () => { glissade++; if (passager.lecture) { passager.lecture = false; annonce('lecture'); } };
// Le curseur reste dans le cube : au-delà, l'image ne change presque plus.
export function pose({x, y, z}) { const c = v => borne(v, -.55, .55); Object.assign(e, {x:c(x), y:c(y), z:c(z)}); passager.essai = false; annonce('point'); }
export function pivote(a, b) { e.vue = tourne(e.vue, a, b); annonce('vue'); }
export function vueEntiere() { e.vue = VUE; e.loupe = {...ENTIERE}; annonce('vue'); }

// Aller quelque part en traversant ce qui en sépare.
export function glisse({x, y, z}) {
  arrete(); const a = {x:e.x, y:e.y, z:e.z}, debut = performance.now(), moi = glissade;
  const pas = () => {
    if (moi !== glissade) return;
    const t = document.hidden ? 1 : Math.min(1, (performance.now()-debut)/800), s = t*t*(3-2*t);
    pose({x:a.x+(x-a.x)*s, y:a.y+(y-a.y)*s, z:a.z+(z-a.z)*s}); if (t < 1) setTimeout(pas, 16);
  };
  pas();
}
ecoute('idees', () => glissade++);
