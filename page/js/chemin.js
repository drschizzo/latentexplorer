// Un trajet : des points de passage {x, y, z, t, pause}, t en secondes, rangés par t. Que des calculs.
// `pause` est le temps d'arrêt sur le point ; `retour`, la durée du dernier point au premier quand le trajet boucle.
import { ecart, poids } from './espace.js';
import { decompose } from './melange.js';

export const ECART_MIN = .2;
const PAS = 64;
const AXES = ['x', 'y', 'z'];
const depart = p => p.t + (p.pause || 0);

export const duree = ({points, boucle, retour}) => points.length ? depart(points.at(-1)) + (boucle && points.length > 1 ? retour : 0) : 0;

// La fonction temps -> position. Avec `idees` (le rythme régulier), l'image change à vitesse constante entre deux
// points : sinon elle reste figée près des idées et bascule d'un coup au milieu, là où les mélanges sont les plus beaux.
export function chemin(trajet, idees) {
  const {points, boucle} = trajet, n = points.length, fin = duree(trajet);
  if (!n) return null;
  const arcs = n < 2 ? [] : points.slice(0, boucle ? n : n-1).map((p,k) => {
    const q = points[(k+1)%n], t1 = k+1 < n ? q.t : fin;
    return {p, q, t0:depart(p), dt:Math.max(1e-3, t1 - depart(p)), calmeP:!!p.pause || (!boucle && k === 0), calmeQ:!!q.pause || (!boucle && k === n-2)};
  });
  arcs.forEach((a,k) => {
    a.va = tangente(k ? arcs[k-1] : boucle ? arcs.at(-1) : null, a, a.p);
    a.vb = tangente(a, k+1 < arcs.length ? arcs[k+1] : boucle ? arcs[0] : null, a.q);
    if (idees) a.table = regulier(a, idees);
  });
  return t => {
    if (!arcs.length || t <= points[0].t) return pos(points[0]);
    for (const a of arcs) {
      if (t < a.t0) return pos(a.p);
      if (t < a.t0 + a.dt) { const s = (t - a.t0)/a.dt; return courbe(a, a.table ? lis(a.table, elan(s, a.calmeP, a.calmeQ)) : s); }
    }
    return pos(boucle ? points[0] : points.at(-1));
  };
}
const pos = ({x,y,z}) => ({x,y,z});

// La vitesse au passage d'un point : celle des deux arcs, bornée pour ne pas dépasser le point, nulle s'il y a une pause.
function tangente(avant, apres, point) {
  const vitesse = a => AXES.map(k => (a.q[k]-a.p[k])/a.dt);
  if (!avant || !apres) return vitesse(avant || apres);
  if (point.pause) return [0,0,0];
  const a = vitesse(avant), b = vitesse(apres), v = a.map((_,k) => (a[k]*apres.dt + b[k]*avant.dt)/(avant.dt+apres.dt));
  const l = Math.hypot(...v), max = 2*Math.min(Math.hypot(...a), Math.hypot(...b));
  return l > max ? v.map(c => c*max/l) : v;
}
function courbe({p, q, dt, va, vb}, s) {
  const s2 = s*s, s3 = s2*s, h = [2*s3-3*s2+1, (s3-2*s2+s)*dt, 3*s2-2*s3, (s3-s2)*dt];
  return Object.fromEntries(AXES.map((k,i) => [k, h[0]*p[k] + h[1]*va[i] + h[2]*q[k] + h[3]*vb[i]]));
}
// Partir de l'arrêt et y revenir en douceur, et garder la vitesse aux points qu'on ne fait que traverser.
const elan = (s, calmeP, calmeQ) => calmeP && calmeQ ? s*s*(3-2*s) : calmeP ? s*s*(2-s) : calmeQ ? s + s*s - s*s*s : s;
function regulier(arc, idees) {
  const table = [0]; let avant = courbe(arc, 0), w = poids(idees, avant);
  for (let k = 1; k <= PAS; k++) {
    const ici = courbe(arc, k/PAS), w2 = poids(idees, ici);
    table.push(table.at(-1) + w2.reduce((s,v,i) => s + Math.abs(v-w[i]), 0) + .5*ecart(avant, ici)); avant = ici; w = w2;
  }
  return table;
}
function lis(table, s) {
  const but = s*table[PAS]; if (!but) return s;
  let k = 1; while (k < PAS && table[k] < but) k++;
  return (k - 1 + (but-table[k-1])/((table[k]-table[k-1]) || 1))/PAS;
}

// Déplace le point k au temps voulu. `suite` : ceux d'après suivent ; sinon, il reste entre ses voisins.
export function regleTemps(points, k, t, suite) {
  const p = points[k], min = k ? depart(points[k-1]) + ECART_MIN : 0, max = k+1 < points.length ? points[k+1].t - (p.pause || 0) - ECART_MIN : Infinity;
  t = k ? Math.max(min, suite ? t : Math.min(max, t)) : 0; // le premier point est le départ
  const d = t - p.t; points.forEach((q,i) => { if (i === k || (suite && i > k)) q.t = rond(q.t + d); });
}
// La pause pousse la suite : raccourcir le mouvement à sa place surprendrait.
export function reglePause(points, k, pause) {
  const d = Math.max(0, pause) - (points[k].pause || 0); points[k].pause = rond(Math.max(0, pause));
  points.forEach((q,i) => { if (i > k) q.t = rond(q.t + d); });
}
export function regleDuree(trajet, voulue) {
  const avant = duree(trajet); if (!avant) return;
  const f = Math.max(voulue, ECART_MIN*2*trajet.points.length)/avant;
  trajet.points.forEach(p => { p.t = rond(p.t*f); p.pause = rond((p.pause || 0)*f); }); trajet.retour = rond(trajet.retour*f);
}
// Amène chaque point sur le temps de la musique le plus proche, sans en mettre deux au même endroit. Le premier reste au départ.
export function caleSur({points}, temps) {
  for (let k = 1; k < points.length; k++) {
    const min = depart(points[k-1]) + ECART_MIN, t = temps.filter(t => t >= min).reduce((m,t) => m === null || Math.abs(t-points[k].t) < Math.abs(m-points[k].t) ? t : m, null);
    points[k].t = rond(t !== null && (Math.abs(t-points[k].t) < 1.5 || points[k].t < min) ? t : Math.max(min, points[k].t)); // hors de la musique, il reste où il est
  }
}
export function retire(points, k) {
  points.splice(k, 1); const t0 = points[0]?.t || 0; points.forEach(p => p.t = rond(p.t - t0));
}
// Ajoute un point au temps `t` ; au-delà de la fin ou sur un point existant, trouve la place la plus naturelle. Rend son rang.
export function ajoute(points, lieu, t, pas = 3) {
  const n = points.length; if (!n) { points.push({...lieu, t:0, pause:0}); return 0; }
  let k = points.findIndex(p => p.t > t + 1e-6); if (k < 0) k = n; if (k === 0) k = 1;
  const avant = points[k-1];
  if (k === n) t = Math.max(t, depart(avant) + (t > depart(avant) + ECART_MIN ? 0 : pas));
  else {
    const a = depart(avant), b = points[k].t;
    if (b - a < 2*ECART_MIN) { const d = 2*ECART_MIN - (b-a); for (let i = k; i < n; i++) points[i].t = rond(points[i].t + d); }
    if (t < a + ECART_MIN || t > points[k].t - ECART_MIN) t = (a + points[k].t)/2;
  }
  points.splice(k, 0, {...lieu, t:rond(t), pause:0}); return k;
}
const rond = t => Math.round(t*100)/100;

// Un trajet qui va d'hybride en hybride et passe par quelques idées, toujours vers le plus proche.
export function propose(idees, hybrides, hasard = Math.random) {
  const melange = l => l.map(v => [hasard(), v]).sort((a,b) => a[0]-b[0]).map(p => p[1]);
  const reste = [...melange(hybrides).slice(0, 5), ...melange(idees).slice(0, 3)];
  const points = []; let ici = reste.shift();
  for (let t = 0; ici; t += 3) {
    points.push({x:ici.x, y:ici.y, z:ici.z, t, pause:0});
    reste.sort((a,b) => ecart(a, ici) - ecart(b, ici)); ici = reste.shift();
  }
  return points;
}

// Le trajet pour la vidéo : la part de chaque idée, à chaque image, et les seules idées qui servent. `images` est le
// nombre d'images du film : une boucle a une ligne de plus, le retour au départ, qu'on ne filme pas deux fois.
// `arcs` (rythme régulier) : entre quelles images le serveur peut répartir le mouvement, et si on y part ou arrive à l'arrêt.
export function film(trajet, idees, ips) {
  const {points, boucle, regulier} = trajet, {simples, parts} = decompose(idees, true), lieu = chemin(trajet, regulier ? idees : null), images = Math.max(1, Math.round(duree(trajet)*ips) + (boucle ? 0 : 1));
  const tout = Array.from({length:images + (boucle ? 1 : 0)}, (_,k) => parts(poids(idees, lieu(k/ips))).map(w => Math.round(w*1e5)/1e5));
  const utiles = simples.map((_,i) => i).filter(i => simples[i].idee.zone || tout.some(l => l[i])), n = points.length;
  const arcs = !regulier || n < 2 ? [] : points.slice(0, boucle ? n : n-1).map((p,k) => {
    const q = points[(k+1)%n];
    return [depart(p)*ips, (k+1 < n ? q.t : duree(trajet))*ips, !!p.pause || (!boucle && k === 0), !!q.pause || (!boucle && k === n-2)];
  });
  return {images, arcs, idees:utiles.map(i => simples[i].idee), parts:tout.map(l => utiles.map(i => l[i]))};
}
