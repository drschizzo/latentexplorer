// Peindre sur l'image, en calculs : ce qu'un coup de pinceau change. Le modèle voit l'image en 16 × 16 endroits, le pinceau aussi.
// Une idée garde sa zone, 256 nombres de 0 à 100 ; une idée sans zone n'a rien de peint. Les couleurs sont à part : 256 fois
// rouge, vert, bleu, opacité, de 0 à 255. Les zones se partagent chaque endroit : ce qu'une idée gagne, les autres le perdent.
export const GRILLE = 16, N = GRILLE*GRILLE;

// Ce que couvre le pinceau de (x0, y0) à (x1, y1), en parts de l'image, d'autant moins qu'on est près de son bord.
export function tache(x0, y0, x1, y1, rayon) {
  const dx = x1-x0, dy = y1-y0, l = dx*dx + dy*dy, bord = 1/GRILLE;
  return Array.from({length:N}, (_,n) => {
    const x = (n%GRILLE + .5)/GRILLE, y = (Math.floor(n/GRILLE) + .5)/GRILLE, t = l ? Math.min(1, Math.max(0, ((x-x0)*dx + (y-y0)*dy)/l)) : 0;
    return Math.min(1, Math.max(0, (rayon - Math.hypot(x - x0 - t*dx, y - y0 - t*dy))/bord + .5));
  });
}
export function peintIdee(idees, idee, t) {
  for (const i of idees) {
    if (i !== idee && !i.zone) continue;
    const z = i.zone ?? Array(N).fill(0); garde(i, z.map((v,n) => Math.round(i === idee ? Math.max(v, 100*t[n]) : Math.min(v, 100*(1-t[n])))));
  }
}
export function peintCouleur(couleurs, [r,v,b], t) {
  const c = couleurs ? [...couleurs] : Array(4*N).fill(0);
  t.forEach((a,n) => {
    if (!a) return; const k = 4*n, avant = c[k+3]/255, somme = a + avant*(1-a);
    [r,v,b].forEach((x,j) => c[k+j] = Math.round((x*a + c[k+j]*avant*(1-a))/somme)); c[k+3] = Math.round(255*somme);
  });
  return c;
}
export function gomme(idees, couleurs, t) {
  for (const i of idees) if (i.zone) garde(i, i.zone.map((v,n) => Math.round(Math.min(v, 100*(1-t[n])))));
  const c = couleurs?.map((v,k) => k%4 === 3 ? Math.round(Math.min(v, 255*(1-t[(k-3)/4]))) : v);
  return c?.some((v,k) => k%4 === 3 && v) ? c : null;
}
function garde(i, zone) { if (zone.some(v => v)) i.zone = zone; else delete i.zone; }
