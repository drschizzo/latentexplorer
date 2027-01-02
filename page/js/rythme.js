// Écouter une musique, en calculs : ses temps, et la force de ses basses à chaque instant.
const CADENCE = 100; // mesures par seconde
const AVANCE = 3, COUP = .9; // en radians de dérive, à pleine force : par seconde de basses fortes, et au plus fort d'un coup

// `son` : les échantillons d'une seule voie. Rend {duree, temps, basses, elan} ; `elan` est la somme des basses depuis le début.
export function analyse(son, taux) {
  const pas = taux/CADENCE, n = Math.floor(son.length/pas), graves = new Float32Array(n), tout = new Float32Array(n), a = 1 - Math.exp(-2*Math.PI*150/taux);
  let x = 0, y = 0;
  for (let k = 0; k < n; k++) {
    let g = 0, t = 0; const debut = Math.floor(k*pas), fin = Math.floor((k+1)*pas);
    for (let i = debut; i < fin; i++) { const s = son[i]; x += a*(s-x); y += a*(x-y); g += y*y; t += s*s; }
    graves[k] = Math.sqrt(g/(fin-debut)); tout[k] = Math.sqrt(t/(fin-debut));
  }
  const fort = [...graves].sort((p,q) => p-q)[Math.floor(n*.95)] || 1, basses = new Float32Array(n), elan = new Float32Array(n+1);
  // Monte d'un coup et redescend en un cinquième de seconde environ : l'image suit les coups sans trembler.
  for (let k = 0, v = 0; k < n; k++) { v = Math.max(Math.min(1, graves[k]/fort), v*.93); basses[k] = v; elan[k+1] = elan[k] + v/CADENCE; }
  return {duree:son.length/taux, basses, elan, temps:temps(graves, tout)};
}
// Les temps : d'abord la période la plus régulière des attaques, puis la suite d'instants qui la suit en tombant sur des attaques.
function temps(graves, tout) {
  const n = graves.length, attaques = new Float32Array(n), fond = 1e-4 + tout.reduce((m,v) => Math.max(m, v), 0)*.01; let somme = 0;
  for (let k = 1; k < n; k++) somme += attaques[k] = Math.max(0, Math.log((graves[k]+fond)/(graves[k-1]+fond))) + .5*Math.max(0, Math.log((tout[k]+fond)/(tout[k-1]+fond)));
  if (!(somme > 1)) return []; // silence, ou son continu
  const ecart = Math.sqrt(attaques.reduce((s,v) => s + v*v, 0)/n); for (let k = 0; k < n; k++) attaques[k] /= ecart;
  let periode = 0, mieux = 0;
  for (let p = CADENCE*60/180; p <= CADENCE*60/60; p++) {
    const d = Math.round(p); let s = 0; for (let k = 2*d; k < n; k++) s += attaques[k]*(attaques[k-d] + .5*Math.max(attaques[k-d-1], attaques[k-d+1]) + .5*attaques[k-2*d]);
    s *= Math.exp(-.5*(Math.log2(p*120/(60*CADENCE))/.9)**2)/(n-2*d); if (s > mieux) { mieux = s; periode = d; } // autour de 120 par minute, à force égale
  }
  if (!periode) return [];
  const score = new Float32Array(n), avant = new Int32Array(n).fill(-1);
  for (let k = 0; k < n; k++) {
    let m = 0; for (let j = Math.max(0, k - 2*periode); j <= k - periode/2; j++) { const s = score[j] - 30*Math.log((k-j)/periode)**2; if (s > m) { m = s; avant[k] = j; } }
    score[k] = m + attaques[k];
  }
  let k = n-1; for (let j = Math.max(0, n-periode); j < n; j++) if (score[j] > score[k]) k = j;
  const l = []; for (; k >= 0; k = avant[k]) l.push(k/CADENCE); return l.reverse();
}
// Ce que la musique ajoute à la dérive, à l'instant t : elle avance tant qu'il y a des basses, et sursaute à chaque coup.
export function pouls(ecoute, force, t) {
  const k = Math.min(ecoute.basses.length-1, Math.max(0, Math.floor(t*CADENCE))), rond = v => Math.round(v*1000)/1000;
  return k < 0 ? [0,0] : [rond(force*AVANCE*ecoute.elan[k]), rond(force*COUP*ecoute.basses[k]*(t*CADENCE <= ecoute.basses.length))];
}
