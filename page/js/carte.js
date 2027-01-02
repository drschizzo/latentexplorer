// L'espace des idées à l'écran : une image par idée, une par hybride, le curseur, le trajet. Tourner ou avancer ne
// redessine aucune image : elles sont accrochées à l'espace, pas à la vue.
import { VUE, borne, depuis, hybrides, profondeurs, vers } from './espace.js';
import { chemin, duree } from './chemin.js';
import { annonce, e, ecoute, essai, nom, partsIci, passager, scene } from './etat.js';
import { arrete, glisse, pivote, pose, vueEntiere } from './curseur.js';
import { ROLES, nomCourt, pleine } from './melange.js';
import { memorise } from './historique.js';
import { surImage, toile } from './image.js';
import { montre, surVignette, veut } from './vignettes.js';

const carte = document.querySelector('#carte'), fils = carte.querySelector('.fils'), ctx = fils.getContext('2d');
const viseur = carte.querySelector('.viseur'), direct = viseur.getContext('2d'), profondeur = document.querySelector('#profondeur'), entiere = document.querySelector('#entiere'), modeEmploi = document.querySelector('#trait-peint');
const FOCALE = 1.9, ZOOM = 5;
let taille = {w:0, h:0}, prevu = false;

// Assez petit pour qu'une idée au bord de l'espace reste entière, quelle que soit la vue.
const cote = () => .68*Math.min(taille.w, taille.h);
const recul = z => FOCALE/Math.max(.6, FOCALE + z);
const milieuEcran = () => [taille.w/2 + e.loupe.x*cote(), taille.h/2 + e.loupe.y*cote()];
const ecran = ([a,b,c]) => { const k = cote()*e.loupe.zoom*recul(c), [x,y] = milieuEcran(); return [x + a*k, y + b*k]; };
const monde = (x, y, z) => { const k = cote()*e.loupe.zoom*recul(z), [u,v] = milieuEcran(); return depuis(e.vue, [(x-u)/k, (y-v)/k, z]); };
const ou = ev => { const r = carte.getBoundingClientRect(); return [borne(ev.clientX-r.left, 0, r.width), borne(ev.clientY-r.top, 0, r.height)]; };

const va = lieu => { memorise('aller ailleurs'); glisse(lieu); };

// Un élément accroché à l'espace. `bouge` reçoit la position voulue quand on le fait glisser ; sans lui, glisser tourne la vue.
function accroche(classe, lieu, {clic, bouge, debut}) {
  const n = document.createElement('button'); n.className = classe; n.type = 'button';
  let depart, glisse_;
  if (bouge) {
    n.onpointerdown = ev => { ev.stopPropagation(); n.setPointerCapture(ev.pointerId); depart = [ev.clientX, ev.clientY]; glisse_ = false; arrete(); };
    n.onpointermove = ev => {
      if (!n.hasPointerCapture(ev.pointerId) || (!glisse_ && Math.hypot(ev.clientX-depart[0], ev.clientY-depart[1]) < 4)) return;
      if (!glisse_) debut?.(); glisse_ = true; bouge(monde(...ou(ev), vers(e.vue, lieu())[2]));
    };
  }
  n.onclick = () => { if (!glisse_ && !geste?.bouge) clic(); glisse_ = false; };
  carte.append(n); return n;
}
function image(n, legende) {
  const v = document.createElement('span'); v.className = 'vignette'; n.append(v); n.vignette = v;
  if (legende !== undefined) { const l = document.createElement('span'); l.className = 'legende'; n.append(l); n.legende = l; }
}

const surIdees = new Map(), surHybrides = new Map();
let melanges = [];
function recompose() {
  garde(surIdees, e.idees, i => i, i => {
    const n = accroche('accroche idee', () => i, {clic:() => { passager.choisie = i; annonce('choix'); va(i); }, debut:() => memorise('déplacer une idée'), bouge:p => { Object.assign(i, p); passager.essai = false; annonce('monde'); }});
    image(n, ''); n.title = 'Cliquer pour y aller, glisser pour la déplacer'; return n;
  });
  melange();
}
// Les voisinages changent quand une idée bouge ; un hybride garde son image tant que ses deux parents restent voisins.
const rangs = new WeakMap(); let rang = 0;
const marque = i => rangs.get(i) ?? (rangs.set(i, ++rang), rang);
function melange() {
  melanges = hybrides(e.idees).map(h => ({...h, cle:h.parents === e.idees ? 'centre' : h.parents.map(marque).sort().join('-')}));
  garde(surHybrides, melanges, h => h.cle, h => {
    const n = accroche('accroche hybride', () => h, {clic:() => va(n.lieu)}); image(n); return n;
  });
  melanges.forEach(h => { const n = surHybrides.get(h.cle); n.lieu = h; n.title = h.cle === 'centre' ? 'Toutes les idées' : h.parents.map(nom).join(' × '); n.setAttribute('aria-label', n.title); });
  veut('carte', [...e.idees, ...melanges].map(scene)); illustre();
}
function garde(table, liste, cle, cree) {
  const voulus = new Set(liste.map(cle));
  for (const [k,n] of table) if (!voulus.has(k)) { n.remove(); table.delete(k); }
  for (const x of liste) if (!table.has(cle(x))) table.set(cle(x), cree(x));
}
function illustre() {
  surIdees.forEach((n,i) => montre(n.vignette, scene(i)));
  surHybrides.forEach(n => montre(n.vignette, scene(n.lieu)));
}

// Les points du trajet, numérotés.
const balises = [];
export const trajetSuit = {deplace:null, choisit:null}; // remplis par montage.js
function balise() {
  const points = e.trajet.points;
  while (balises.length > points.length) balises.pop().remove();
  while (balises.length < points.length) {
    const k = balises.length;
    balises.push(accroche('accroche balise', () => e.trajet.points[k], {
      clic:() => trajetSuit.choisit(k), debut:() => trajetSuit.choisit(k, true), bouge:p => trajetSuit.deplace(k, p)}));
  }
  balises.forEach((n,k) => { n.textContent = k+1; n.setAttribute('aria-label', `Point ${k+1} du trajet`); n.setAttribute('aria-pressed', k === passager.point); });
  const f = chemin(e.trajet), fin = duree(e.trajet);
  trace = f && points.length > 1 ? Array.from({length:points.length*16+1}, (_,k) => f(fin*k/(points.length*16))) : [];
}
let trace = [];

export const redessine = () => { if (!prevu) { prevu = true; requestAnimationFrame(dessine); } };
const COINS = [0,1,2,3,4,5,6,7].map(n => ({x:n&1?.5:-.5, y:n&2?.5:-.5, z:n&4?.5:-.5}));
const ARETES = [0,1,2,3,4,5,6,7].flatMap(a => [1,2,4].filter(b => !(a & b)).map(b => [a, a|b]));
const court = i => pleine(i) ? nomCourt(i) : nom(i);
function dessine() {
  prevu = false; if (!taille.w) return;
  const {w, h} = taille, dpr = devicePixelRatio, W = Math.round(w*dpr), H = Math.round(h*dpr);
  if (fils.width !== W || fils.height !== H) { fils.width = W; fils.height = H; }
  ctx.setTransform(dpr,0,0,dpr,0,0); ctx.clearRect(0,0,w,h);
  const ligne = (points, couleur, largeur) => { ctx.beginPath(); points.forEach(p => ctx.lineTo(...p)); ctx.strokeStyle = couleur; ctx.lineWidth = largeur; ctx.stroke(); };
  const coins = COINS.map(c => ecran(vers(e.vue, c))); ARETES.forEach(([a,b]) => ligne([coins[a], coins[b]], '#eceeea1f', 1));
  const ici = vers(e.vue, e), centre = ecran(ici), parts = partsIci(), peints = e.idees.filter(i => i.zone);
  // Un fil par idée qui participe à l'image, d'autant plus épais qu'elle compte ; en pointillé, celles qu'on a peintes, où qu'elles soient.
  // Aucun quand l'image montre une variante : elle ne dépend pas du curseur.
  if (parts) e.idees.forEach(i => {
    const bouts = [centre, ecran(vers(e.vue, i))], w = parts.get(i) ?? 0; if (w > .03) ligne(bouts, '#ffd84a', 1 + 5*w);
    else if (i.zone) { ctx.setLineDash([3, 6]); ligne(bouts, '#ffd84a', 2); ctx.setLineDash([]); }
  });
  viseur.classList.toggle('inactif', !parts); modeEmploi.hidden = !peints.length;
  if (trace.length) { const t = trace.map(p => ecran(vers(e.vue, p))); ligne(t, '#000a', 5); ligne(t, '#7fd1ff', 2.5); }

  // Les images grandissent moins vite que les distances : zoomer écarte celles qui se recouvrent.
  const unite = cote()*Math.sqrt(e.loupe.zoom)/128, place = (n, lieu, grandeur, ordre = 0) => {
    const p = vers(e.vue, lieu), [x,y] = ecran(p), r = recul(p[2]);
    n.style.transform = `translate(${x}px,${y}px)`; n.style.zIndex = Math.round(1000*r) + ordre;
    if (n.vignette) {
      const g = grandeur*unite*r; n.vignette.style.transform = `translate(-50%,-50%) scale(${g})`; n.vignette.style.setProperty('--ombre', borne((p[2]+.1)*.95, 0, .6));
      if (n.legende) n.legende.style.transform = `translate(-50%,${64*g - 11}px)`;
    }
  };
  e.idees.forEach((i,k) => { const n = surIdees.get(i); if (!n) return; place(n, i, .2); n.legende.textContent = i.role ? `${ROLES[i.role]} : ${court(i)}` : court(i); n.setAttribute('aria-pressed', i === passager.choisie); });
  melanges.forEach(m => place(surHybrides.get(m.cle), m, .11));
  balises.forEach((n,k) => place(n, e.trajet.points[k], 0, 3000));
  viseur.style.transform = `translate(${centre[0]}px,${centre[1]}px) translate(-50%,-50%) scale(${grosseur(ici[2])})`;
  [profondeur.min, profondeur.max] = profondeurs(e.vue, e); profondeur.value = ici[2];
  entiere.hidden = e.loupe.zoom === 1 && VUE.every((v,k) => Math.abs(v-e.vue[k]) < .01);
}

// Le curseur aussi rapetisse en s'éloignant.
const grosseur = z => borne(recul(z), .7, 1.4);
// Glisser le curseur le déplace face à nous ; glisser ailleurs tourne l'espace ; cliquer dans le vide y amène le curseur.
let geste = null;
carte.addEventListener('pointerdown', ev => {
  if (ev.target.closest('.fond, #entiere')) return;
  arrete(); const p = ou(ev), c = ecran(vers(e.vue, e)); geste = {cercle:Math.hypot(p[0]-c[0], p[1]-c[1]) < 38*grosseur(vers(e.vue, e)[2]), vide:ev.target === fils || ev.target === carte, depart:p, dernier:p, bouge:false};
});
carte.onpointermove = ev => {
  if (!geste || !ev.buttons) return;
  const p = ou(ev); if (!geste.bouge && Math.hypot(p[0]-geste.depart[0], p[1]-geste.depart[1]) < 4) return;
  if (!geste.bouge) { geste.bouge = true; carte.setPointerCapture(ev.pointerId); if (geste.cercle) memorise('déplacer le curseur'); }
  if (geste.cercle) pose(monde(...p, vers(e.vue, e)[2])); else pivote((p[0]-geste.dernier[0])*.007, (p[1]-geste.dernier[1])*.007);
  geste.dernier = p;
};
carte.onpointerup = ev => {
  if (geste && !geste.bouge && !geste.cercle && geste.vide) va(monde(...ou(ev), vers(e.vue, e)[2]));
  const fini = geste; setTimeout(() => { if (geste === fini) geste = null; }); // le clic arrive juste après
};
carte.onpointercancel = () => geste = null;
const avance = (a, b) => { memorise('déplacer le curseur', 'avance'); const q = vers(e.vue, e); pose(depuis(e.vue, [q[0]+a, q[1]+b, q[2]])); };
const enfonce = z => { arrete(); memorise('changer la profondeur', 'profondeur'); const q = vers(e.vue, e); pose(depuis(e.vue, [q[0], q[1], borne(z, ...profondeurs(e.vue, e))])); };
// Zoomer garde en place ce qui est sous la souris. À l'échelle 1, tout l'espace est visible et centré.
function zoome(facteur, [x, y] = [taille.w/2, taille.h/2]) {
  const l = e.loupe, c = cote(), zoom = borne(l.zoom*facteur, 1, ZOOM), f = zoom/l.zoom, bord = (zoom-1)*.6, [u,v] = [(x-taille.w/2)/c, (y-taille.h/2)/c];
  e.loupe = {zoom, x:borne(u - (u-l.x)*f, -bord, bord), y:borne(v - (v-l.y)*f, -bord, bord)}; annonce('vue');
}
// Pincer sur un pavé tactile arrive comme une molette avec ctrl, par plus petits pas.
carte.addEventListener('wheel', ev => { ev.preventDefault(); zoome(Math.exp(-borne(ev.deltaY*(ev.deltaMode ? 16 : 1), -60, 60)*(ev.ctrlKey ? .01 : .003)), ou(ev)); }, {passive:false});
carte.onkeydown = ev => {
  if (ev.target !== carte || ev.metaKey || ev.ctrlKey) return;
  const f = {ArrowLeft:[-1,0], ArrowRight:[1,0], ArrowUp:[0,-1], ArrowDown:[0,1]}[ev.key], z = {PageUp:1, PageDown:-1}[ev.key], g = {'+':1.25, '=':1.25, '-':.8}[ev.key]; if (!f && !z && !g) return;
  ev.preventDefault();
  if (g) zoome(g); else if (z) enfonce(vers(e.vue, e)[2] + z*.03); else if (ev.shiftKey) pivote(f[0]*.08, f[1]*.08); else { arrete(); avance(f[0]*.01, f[1]*.01); }
};
profondeur.oninput = () => enfonce(+profondeur.value);
entiere.onclick = vueEntiere;

surVignette(illustre);
surImage(() => essai() || direct.drawImage(toile, 0, 0, viseur.width, viseur.height));
ecoute('idees', recompose); ecoute('monde', melange); ecoute('trajet idees', balise); ecoute('point vue monde idees peinture evolution onglet choix trajet', redessine);
new ResizeObserver(() => { taille = {w:carte.clientWidth, h:carte.clientHeight}; redessine(); }).observe(carte);
