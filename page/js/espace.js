// L'espace des idées : géométrie et mélange. Que des calculs, sans affichage ni état.

// Plus c'est haut, plus chaque idée garde un territoire net autour d'elle.
const PENTE = 4;
export const RAYON = .42;

export const borne = (v, a, b) => Math.min(b, Math.max(a, v));
export const ecart = (a, b) => Math.hypot(a.x-b.x, a.y-b.y, a.z-b.z);
export const milieu = (...p) => ({x:moyenne(p, 'x'), y:moyenne(p, 'y'), z:moyenne(p, 'z')});
const moyenne = (l, axe) => l.reduce((s,p) => s + p[axe], 0) / l.length;

// La part de chaque idée dans l'image, selon sa distance. Leur somme vaut 1.
export function poids(idees, point) {
  const w = idees.map(i => (ecart(i, point)**2 + 1e-5)**(-PENTE/2)), total = w.reduce((a,b) => a+b, 0);
  return w.map(p => p/total);
}

// Deux anneaux décalés, un devant et un derrière : chaque idée touche ses voisines d'anneau et celles d'en face.
export function disposition(n) {
  const anneau = (m, z, tour) => Array.from({length:m}, (_,k) => {
    const a = (k+tour)/m*2*Math.PI - Math.PI/2; return {x:RAYON*Math.cos(a), y:RAYON*Math.sin(a), z};
  });
  if (n < 4) return anneau(n, 0, 0);
  const devant = Math.ceil(n/2);
  return [...anneau(devant, -.28, 0), ...anneau(n-devant, .28, .5)];
}

// L'endroit le plus vide, pour une nouvelle idée.
export function placeLibre(idees) {
  let mieux = {x:0, y:0, z:0}, max = -1;
  for (let x = -.5; x < .51; x += .125) for (let y = -.5; y < .51; y += .125) for (let z = -.5; z < .51; z += .125) {
    if (Math.hypot(x,y,z) > .56) continue;
    const d = Math.min(...idees.map(i => ecart(i, {x,y,z}))); if (d > max + 1e-9) { max = d; mieux = {x,y,z}; }
  }
  return mieux;
}

// Les endroits où l'image est un vrai mélange : à mi-chemin des idées voisines, et au centre de toutes.
// Deux idées sont voisines si aucune autre n'est plus près de leur milieu.
export function hybrides(idees, max = 30) {
  const centre = milieu(...idees), paires = [];
  for (let a = 0; a < idees.length; a++) for (let b = a+1; b < idees.length; b++) {
    const m = milieu(idees[a], idees[b]), d = ecart(idees[a], m);
    if (d < .05 || (idees.length > 2 && ecart(m, centre) < .1)) continue;
    if (idees.every((i,k) => k === a || k === b || ecart(i, m) > d*.98)) paires.push({...m, parents:[idees[a], idees[b]], d});
  }
  paires.sort((p,q) => p.d - q.d);
  const l = paires.slice(0, max);
  if (idees.length > 2 && idees.every(i => ecart(i, centre) > .1)) l.push({...centre, parents:idees});
  return l;
}

// Une vue est une rotation (matrice 3x3, par lignes). Vu de face : x à droite, y en bas, z vers le fond.
export const vers = (m, v) => [0,3,6].map(k => m[k]*v.x + m[k+1]*v.y + m[k+2]*v.z);
export const depuis = (m, [a,b,c]) => ({x:m[0]*a+m[3]*b+m[6]*c, y:m[1]*a+m[4]*b+m[7]*c, z:m[2]*a+m[5]*b+m[8]*c});
// Les profondeurs possibles d'un point sans sortir du cube. En le bornant après coup, il glisserait de côté le long du bord.
export function profondeurs(m, p, bord = .55) {
  const z = vers(m, p)[2]; let min = -Infinity, max = Infinity;
  ['x','y','z'].forEach((axe,k) => {
    const pente = m[6+k]; if (Math.abs(pente) < 1e-6) return;
    const [a,b] = [(-bord-p[axe])/pente, (bord-p[axe])/pente].sort((u,v) => u-v); min = Math.max(min, a); max = Math.min(max, b);
  });
  return [z + Math.min(0, min), z + Math.max(0, max)];
}
export function tourne(m, a, b) {
  const [ca,sa,cb,sb] = [Math.cos(a), Math.sin(a), Math.cos(b), Math.sin(b)];
  const colonnes = [0,1,2].map(k => {
    const [x,y,z] = [m[k], m[3+k], m[6+k]], x2 = x*ca - z*sa, z2 = x*sa + z*ca; return [x2, y*cb - z2*sb, y*sb + z2*cb];
  });
  // On redresse à chaque fois, sinon les arrondis finissent par déformer l'espace.
  const unite = v => { const l = Math.hypot(...v); return v.map(t => t/l); }, [X,Y] = [0,1].map(r => colonnes.map(c => c[r]));
  const x = unite(X), p = x[0]*Y[0] + x[1]*Y[1] + x[2]*Y[2], y = unite(Y.map((t,k) => t - p*x[k]));
  return [...x, ...y, x[1]*y[2]-x[2]*y[1], x[2]*y[0]-x[0]*y[2], x[0]*y[1]-x[1]*y[0]];
}
// Vu de plus haut : de face, les idées du fond se cachent derrière celles de devant.
export const VUE = tourne([1,0,0, 0,1,0, 0,0,1], 0, .65);
