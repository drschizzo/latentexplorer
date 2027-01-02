// node --test 'tests/*.test.mjs'
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { VUE, depuis, disposition, ecart, hybrides, placeLibre, poids, profondeurs, tourne, vers } from '../page/js/espace.js';
import { ajoute, caleSur, chemin, duree, film, propose, regleDuree, reglePause, regleTemps, retire } from '../page/js/chemin.js';
import { legende, migre, neuve, partsIci, passager, scene, sceneVivante, e } from '../page/js/etat.js';
import { melange, nomCourt, recette } from '../page/js/melange.js';
import { gomme, peintCouleur, peintIdee, tache } from '../page/js/pinceau.js';
import { portee } from '../page/js/evolution.js';
import { analyse, pouls } from '../page/js/rythme.js';
import { scenes } from '../page/explications/essais.js';
import { annule, memorise, retablit } from '../page/js/historique.js';

const proche = (a, b, tol = 1e-6) => assert.ok(ecart(a, b) < tol, `${JSON.stringify(a)} loin de ${JSON.stringify(b)}`);
const idees = n => disposition(n).map(p => ({...p}));
const P = (x, t, pause = 0) => ({x, y:0, z:0, t, pause});

test('les parts somment à 1, et une idée domine chez elle', () => {
  const l = idees(6), w = poids(l, l[2]);
  assert.ok(Math.abs(w.reduce((a,b) => a+b) - 1) < 1e-9); assert.ok(w[2] > .99);
});
test('un hybride mélange surtout ses deux parents, à égalité', () => {
  const l = idees(6);
  for (const h of hybrides(l).filter(h => h.parents.length === 2)) {
    const w = poids(l, h), [a,b] = h.parents.map(p => w[l.indexOf(p)]);
    assert.ok(Math.abs(a-b) < .05); assert.ok(a+b > .5, `${a+b}`);
  }
});
test('hybrides : aucun pour une idée seule, un entre deux, et toujours en nombre limité', () => {
  assert.equal(hybrides(idees(1)).length, 0); assert.equal(hybrides(idees(2)).length, 1); assert.ok(hybrides(idees(20)).length <= 31);
});
test('tourner mille fois ne déforme pas l’espace', () => {
  let m = VUE; for (let k = 0; k < 1000; k++) m = tourne(m, .1, .07);
  const p = {x:.1, y:.2, z:.3}; proche(depuis(m, vers(m, p)), p, 1e-9);
});
test('une nouvelle idée se pose loin des autres', () => { const l = idees(6), p = placeLibre(l); assert.ok(Math.min(...l.map(i => ecart(i, p))) > .3); });

test('le trajet passe par chaque point à l’heure dite', () => {
  const t = {points:[P(0,0), P(.3,2,1), P(-.2,5)], boucle:false, retour:3};
  for (const l of [undefined, idees(6)]) { const f = chemin(t, l); proche(f(0), P(0)); proche(f(2), P(.3)); proche(f(2.7), P(.3)); proche(f(3), P(.3)); proche(f(5), P(-.2)); proche(f(99), P(-.2)); }
});
test('une boucle revient au départ', () => {
  const t = {points:[P(0,0), P(.3,2), {x:0,y:.3,z:0,t:4}], boucle:true, retour:3}; assert.equal(duree(t), 7); proche(chemin(t)(6.9999), P(0), 1e-3);
});
test('le trajet est continu, même régulier et avec des pauses', () => {
  const l = idees(8), t = {points:propose(l, hybrides(l), () => .3), boucle:true, retour:3}; t.points[2].pause = .5;
  const f = chemin(t, l); let a = f(0);
  for (let s = .01; s < duree(t); s += .01) { const b = f(s); assert.ok(ecart(a, b) < .05, `saut à ${s}`); a = b; }
});
test('le rythme régulier étale le changement', () => {
  const l = [{x:-.4,y:0,z:0}, {x:.4,y:0,z:0}], t = {points:[P(-.4,0), P(.4,4)], boucle:false, retour:3};
  const pire = f => { let max = 0; for (let s = 0; s < 4; s += .05) max = Math.max(max, Math.abs(poids(l, f(s))[0] - poids(l, f(s+.05))[0])); return max; };
  assert.ok(pire(chemin(t, l)) < pire(chemin(t))*.75);
});
test('régler un temps respecte les voisins, ou pousse la suite', () => {
  let p = [P(0,0), P(1,3), P(2,6)]; regleTemps(p, 1, 50, false); assert.equal(p[1].t, 5.8); regleTemps(p, 1, -5, false); assert.equal(p[1].t, .2);
  p = [P(0,0), P(1,3), P(2,6)]; regleTemps(p, 1, 5, true); assert.deepEqual(p.map(q => q.t), [0,5,8]); regleTemps(p, 0, 4, true); assert.equal(p[0].t, 0);
});
test('une pause repousse la suite, et la durée totale s’étire', () => {
  const t = {points:[P(0,0), P(1,3), P(2,6)], boucle:false, retour:3}; reglePause(t.points, 1, 2); assert.equal(duree(t), 8); regleDuree(t, 16); assert.deepEqual(t.points.map(q => q.t), [0,6,16]);
});
test('ajouter : à la fin, entre deux points, puis retirer le départ', () => {
  const p = []; ajoute(p, P(0), 0); ajoute(p, P(1), 0); assert.equal(p[1].t, 3); assert.equal(ajoute(p, P(.5), 1), 1); assert.equal(p[1].t, 1);
  assert.equal(ajoute(p, P(.7), 1), 2); assert.equal(p[2].t, 2); retire(p, 0); assert.deepEqual(p.map(q => q.t), [0,1,2]);
  for (let k = 0; k < 40; k++) ajoute(p, P(k/40), .5); p.forEach((q,i) => assert.ok(!i || q.t > p[i-1].t, `ordre au rang ${i}`));
});
test('proposer un trajet : des temps croissants, même avec peu d’idées', () => {
  for (const n of [1,2,3,8]) { const l = idees(n), p = propose(l, hybrides(l)); assert.ok(p.length >= 1); p.forEach((q,i) => assert.equal(q.t, 3*i)); }
});

test('les cartes d’avant la 3D et d’avant les trajets se relisent', () => {
  const s = migre({x:.5, y:.5, variete:.4, derive:.2, idees:[{texte:'a', x:.16, y:.2, graine:9}, {texte:'b', x:.8, y:.2}], avant:[{texte:'c', x:.5, y:.5}]});
  assert.equal(s.idees[0].graine, 9); assert.equal(s.idees[0].z, 0); assert.equal(s.x, 0); assert.equal(s.avant.idees[0].texte, 'c'); assert.deepEqual(s.trajet.points, []);
  const relu = JSON.parse(JSON.stringify(s)); assert.deepEqual(migre(structuredClone(relu)), relu);
});
test('une scène ne contient que les idées qui comptent', () => { assert.equal(scene(e.idees[0]).idees.length, 1); assert.ok(scene({x:0,y:0,z:0}).idees.length > 3); });

test('les images d’une vidéo : durée, boucle, idées utiles seulement', () => {
  const l = [{texte:'a', x:-.4, y:0, z:0}, {texte:'b', x:.4, y:0, z:0}, {texte:'loin', x:0, y:40, z:0}], t = {points:[P(-.4, 0), P(.4, 2)], boucle:false, retour:2, regulier:true};
  const droit = film(t, l, 30), rond = film({...t, boucle:true}, l, 30);
  assert.deepEqual([droit.images, droit.parts.length, rond.images, rond.parts.length], [61, 61, 120, 121]);
  assert.deepEqual(droit.arcs, [[0, 60, true, true]]); assert.deepEqual(rond.arcs, [[0, 60, false, false], [60, 120, false, false]]);
  assert.deepEqual(film({...t, regulier:false}, l, 30).arcs, []);
  assert.deepEqual(droit.idees.map(i => i.texte), ['a', 'b']);
  assert.ok(droit.parts[0][0] > .99 && droit.parts.at(-1)[1] > .99);
});
test('une photo suit son idée jusqu’au serveur, et un texte n’en porte pas', () => {
  const l = [{...e.idees[0], photo:'ab', texte:'x'}, {...e.idees[1]}], t = {points:[{...l[0], t:0, pause:0}, {...l[1], t:1, pause:0}], boucle:false, retour:3, regulier:false};
  assert.deepEqual(film(t, l, 24).idees.map(i => i.photo), ['ab', undefined]);
  e.idees[0].photo = 'ab'; try { assert.equal(scene(e.idees[0]).idees[0].photo, 'ab'); } finally { delete e.idees[0].photo; }
  assert.ok(!('photo' in scene(e.idees[0]).idees[0])); // sinon toutes les vignettes changeraient de clé
});
test('changer la profondeur ne sort pas du cube et ne glisse pas de côté', () => {
  let m = VUE; for (let k = 0; k < 20; k++) {
    m = tourne(m, .37, .21); const p = {x:.3, y:-.2, z:.45}, [x,y,z] = vers(m, p), bornes = profondeurs(m, p);
    assert.ok(bornes[0] <= z && z <= bornes[1]);
    for (const c of bornes) { const q = depuis(m, [x,y,c]); assert.ok(Math.max(...Object.values(q).map(Math.abs)) < .55 + 1e-9); assert.ok(Math.max(...Object.values(q).map(Math.abs)) > .55 - 1e-9); }
  }
});
test('annuler rend les idées et la place du curseur, rétablir les reprend', () => {
  globalThis.document ??= {hidden:true}; const place = {x:e.x, y:e.y, z:e.z}, graine = e.idees[1].graine;
  memorise('aller ailleurs'); Object.assign(e, {x:.1, y:.2, z:.3}); memorise('changer de version'); e.idees[1].graine = 42;
  annule(); assert.equal(e.idees[1].graine, graine); proche(e, {x:.1, y:.2, z:.3});
  annule(); proche(e, place); retablit(); proche(e, {x:.1, y:.2, z:.3}); retablit(); assert.equal(e.idees[1].graine, 42);
  annule(); annule();
});
test('une frappe continue s’annule d’un coup', () => {
  const avant = e.idees[0].texte; for (const t of ['a', 'ab', 'abc']) { memorise('modifier une idée', 'ligne'); e.idees[0].texte = t; }
  annule(); assert.equal(e.idees[0].texte, avant);
});

const I = (texte, plus) => ({texte, graine:1, u:.8, v:.8, ...plus});
test('un mélange gardé redonne exactement le même mélange', () => {
  const l = [I('renard'), I('phare'), I('robot', {graine:4})], w = [.5,.3,.2], g = I('gardé', {parents:recette(l, w)});
  assert.deepEqual(melange([g], [1]).map(({nom, ...i}) => i), melange(l, w)); assert.ok(!('nom' in melange([g], [1])[0]));
});
test('un parent commun à deux idées n’est lu qu’une fois, avec la somme de ses parts', () => {
  const a = I('renard'), g = I('gardé', {parents:recette([a, I('phare')], [.5,.5])}), m = melange([a, g], [.5,.5]);
  assert.deepEqual(m.map(i => [i.texte, i.poids]), [['renard', .75], ['phare', .25]]);
  const encore = I('encore', {parents:recette([a, g], [.5,.5])}); assert.ok(encore.parents.every(p => !p.parents)); // une recette reste à plat
});
test('une autre version d’un mélange change tous ses parents', () => {
  const g = I('gardé', {parents:recette([I('a'), I('b', {graine:3})], [.6,.4])}), un = melange([g], [1]), deux = melange([{...g, graine:2, u:1}], [1]);
  deux.forEach((i,k) => { assert.notEqual(i.graine, un[k].graine); assert.equal(i.u, 1); });
});
test('un grand mélange garde un nombre limité de textes', () => {
  const l = Array.from({length:40}, (_,k) => I(`idée ${k}`)); assert.ok(melange(l, l.map((_,k) => (k+1)/820)).length <= 16); assert.equal(melange(l, l.map(() => 1/40)).length, 16); assert.equal(recette(l, l.map(() => 1/40)).length, 8);
});
test('un mélange gardé se filme comme ses parents', () => {
  const l = [I('a', P(-.4, 0)), I('b', P(.4, 0))], t = {points:[P(-.4, 0), P(.4, 2)], boucle:false, retour:2, regulier:true}, g = {...I('g', P(0, 0)), parents:recette(l, [.5,.5])};
  const f = film(t, [...l, g], 30); assert.deepEqual(f.idees.map(i => i.texte), ['a', 'b']); f.parts.forEach(p => assert.ok(Math.abs(p[0]+p[1]-1) < .01));
});
test('un nom court pour une description', () => { assert.equal(nomCourt(I('a red fox in fresh snow, soft light')), 'red fox'); assert.equal(nomCourt(I('x', {nom:'Renard'})), 'Renard'); });
test('un rôle règle ce que l’idée donne, et survit au mélange gardé', () => {
  const l = [I('fauteuil', {role:'forme'}), I('cristal', {role:'matiere'}), I('renard')], m = melange(l, [.4,.4,.2]);
  assert.deepEqual(m.map(i => i.effet), [[1,.02], [.02,1], undefined]); assert.ok(!('effet' in m[2])); // sinon les vignettes changeraient de clé
  const g = I('g', {parents:recette(l, [.4,.4,.2])}); assert.deepEqual(melange([g], [1]), m);
  assert.deepEqual(melange([{...g, role:'matiere'}], [1]).map(i => i.effet), [[.02,.02], [.001,1], [.02,1]]);
});
test('peindre : une idée prend la place des autres, la gomme rend tout', () => {
  const a = I('a'), b = I('b'), c = I('c'), t = tache(.5, .5, .5, .5, .2), centre = 8*16+8; assert.equal(t[centre], 1); assert.equal(t[0], 0);
  peintIdee([a,b,c], a, t); assert.equal(a.zone[centre], 100); assert.ok(!b.zone);
  peintIdee([a,b,c], b, t); assert.ok(!a.zone?.[centre]); assert.equal(b.zone[centre], 100);
  peintIdee([a,b,c], a, tache(0, .5, .5, .5, .1)); a.zone.forEach((v,n) => assert.ok(v + (b.zone?.[n] ?? 0) <= 101));
  const rouge = peintCouleur(null, [200,0,0], t); assert.deepEqual(rouge.slice(4*centre, 4*centre+4), [200,0,0,255]); assert.equal(rouge[3], 0);
  assert.equal(gomme([a,b,c], rouge, t.map(() => 1)), null); assert.ok(!a.zone && !b.zone);
});
test('une idée peinte va au serveur même loin du curseur, sans changer les vignettes', () => {
  const l = [I('a'), I('loin', {zone:Array(256).fill(50)})]; assert.equal(melange(l, [1,0]).length, 1);
  const m = melange(l, [1,0], true); assert.equal(m.length, 2); assert.equal(m[1].poids, 0); assert.equal(m[1].zone[0], .5);
  const g = I('g', {parents:recette([I('x'), I('y')], [.75,.25]), zone:Array(256).fill(100)}); assert.deepEqual(melange([g], [1], true).map(i => i.zone[0]), [.75,.25]);
});
test('l’image d’une variante garde la peinture, et le dit', () => {
  const avant = {idees:e.idees, onglet:e.onglet, evolution:e.evolution, x:e.x, y:e.y, z:e.z}, zone = Array(256).fill(100);
  try {
    const a = neuve({texte:'a red fox', x:0, y:0, z:0}), b = neuve({texte:'an owl', x:.5, y:0, z:0, zone});
    Object.assign(e, {idees:[a, b], x:0, y:0, z:0, onglet:'evolution', evolution:{rang:1, enfants:[], parent:neuve({texte:'v', parents:[{...I('a whale'), nom:'whale', poids:1}]})}});
    passager.essai = false; assert.deepEqual(sceneVivante().idees.map(i => i.texte), ['a red fox', 'an owl']); assert.ok(partsIci().get(a) > .99);
    assert.deepEqual(legende(), {variante:false, melange:'100 % red fox', peint:'owl'});
    passager.essai = true; const s = sceneVivante(); assert.deepEqual(s.idees.map(i => [i.texte, i.poids, !!i.zone]), [['a whale', 1, false], ['an owl', 0, true]]);
    assert.equal(partsIci(), null); assert.deepEqual(legende(), {variante:true, melange:'100 % whale', peint:'owl'});
  } finally { passager.essai = false; Object.assign(e, avant); }
});
test('annuler un déplacement rend la variante qu’on regardait', () => {
  const avant = {idees:e.idees, onglet:e.onglet, evolution:e.evolution, x:e.x, y:e.y, z:e.z};
  try {
    Object.assign(e, {onglet:'evolution', evolution:{rang:2, enfants:[], parent:neuve({texte:'v', parents:[{...I('a whale'), nom:'whale', poids:1}]})}}); passager.essai = true;
    const ici = {x:e.x, y:e.y, z:e.z}; memorise('déplacer le curseur'); Object.assign(e, {x:.4, y:.4, z:0}); passager.essai = false;
    annule(); assert.equal(passager.essai, true); proche(e, ici);
  } finally { passager.essai = false; Object.assign(e, avant); }
});
test('les variantes sont des recettes valides, toutes différentes de leur parent', () => {
  let g = 7; const h = () => (g = g*16807%2147483647)/2147483647, vivier = Array.from({length:12}, (_,k) => I(`idée ${k}`));
  for (const parents of [[{...I('seule'), nom:'seule', poids:1}], recette(vivier.slice(0, 3), [.5,.3,.2])]) for (const a of [0,.4,1]) {
    let lignee = parents; for (let tour = 0; tour < 30; tour++) {
      const l = portee(lignee, vivier, a, 15, h); assert.equal(l.length, 15);
      for (const v of l) {
        assert.ok(v.parents.length >= 1 && v.parents.length <= 8); assert.ok(Math.abs(v.parents.reduce((s,p) => s + p.poids, 0) - 1) < .1);
        assert.ok(melange([v], [1]).length); assert.notDeepEqual(melange([v], [1]), melange([{...I('x'), parents:lignee}], [1])); if (a < .25) assert.ok(v.parents.length <= parents.length);
      }
      lignee = l[tour%15].parents;
    }
  }
  assert.equal(portee(parents0(), [], 1, 4, h).length, 4); function parents0() { return [{...I('a'), nom:'a', poids:1}]; }
});

function coups(parMinute, duree, debut = .2, taux = 22050) { // une grosse caisse, et un peu de bruit
  const s = new Float32Array(duree*taux); for (let k = 0; k < s.length; k++) s[k] = .02*Math.sin(k*k%977);
  for (let t = debut; t < duree; t += 60/parMinute) for (let k = 0; k < .15*taux; k++) { const i = Math.round(t*taux)+k; if (i < s.length) s[i] += .8*Math.exp(-k/taux*25)*Math.sin(2*Math.PI*60*k/taux); }
  return analyse(s, taux);
}
test('les temps d’une musique tombent sur ses coups', () => {
  for (const bpm of [84, 100, 125, 140]) {
    const {temps} = coups(bpm, 20), p = 60/bpm; assert.ok(Math.abs(temps.length - 20/p) <= 2, `${bpm} : ${temps.length} temps`);
    for (const t of temps.slice(1, -1)) { const d = ((t-.2)/p)%1; assert.ok(Math.min(d, 1-d)*p < .04, `${bpm} : ${t}`); }
  }
});
test('la musique pousse la dérive sans jamais revenir en arrière, et pas dans le silence', () => {
  const r = coups(120, 8); let avant = 0; for (let t = 0; t < 8; t += 1/30) { const [u] = pouls(r, .5, t); assert.ok(u >= avant); avant = u; } assert.ok(avant > 1);
  const [u, v] = pouls(r, .5, 60); assert.ok(Math.abs(u - avant) < .2); assert.equal(v, 0);
  const rien = analyse(new Float32Array(44100), 44100); assert.deepEqual(rien.temps, []); assert.deepEqual(pouls(rien, 1, .5), [0,0]);
});
test('caler les points garde leur ordre', () => {
  const t = {points:[P(0,0), P(1,1.1), P(2,1.3), P(3,9)]}; caleSur(t, [0,.5,1,1.5,2]); assert.deepEqual(t.points.map(p => p.t), [0,1,1.5,9]);
  const u = {points:[P(0,0), P(1,5)]}; caleSur(u, []); assert.equal(u.points[1].t, 5);
});
test('les images des explications correspondent au code de la page', () => {
  const faites = readFileSync(new URL('../page/explications/images/scenes.txt', import.meta.url), 'utf8').trim();
  assert.equal(createHash('sha256').update(JSON.stringify(scenes())).digest('hex'), faites, 'relancer : .venv/bin/python outils/explications.py creation');
});
