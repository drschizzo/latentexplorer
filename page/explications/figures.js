// Les figures de la page d'explications. Les parts viennent du code de l'application ; les images ont été calculées
// d'avance par les vrais modèles (outils/explications.py).
import { borne, disposition, hybrides, poids, tourne, vers, VUE } from '../js/espace.js';

const un = (q, dans = document) => dans.querySelector(q);
const n = (v, d = 0) => v.toLocaleString('fr-FR', {minimumFractionDigits:d, maximumFractionDigits:d}).replace('-', '−');
const pourcent = p => n(100*p, p < .1 && p > .0005 ? 1 : 0) + ' %';
const couleur = nom => getComputedStyle(document.documentElement).getPropertyValue(nom).trim();
const image = nom => `images/${nom}`;

// Une case d'une planche d'images.
function montre(el, fichier, colonnes, lignes, c, l, texte) {
  Object.assign(el.style, {backgroundImage:`url(${image(fichier)})`, backgroundSize:`${100*colonnes}% ${100*lignes}%`,
    backgroundPosition:`${colonnes > 1 ? 100*c/(colonnes-1) : 0}% ${lignes > 1 ? 100*l/(lignes-1) : 0}%`});
  if (texte) { el.setAttribute('role', 'img'); el.setAttribute('aria-label', texte); }
}
// Un seul bouton enfoncé à la fois.
function choix(hote, options, suite, debut = 0) {
  const boutons = options.map((o,k) => { const b = document.createElement('button'); b.className = 'btn'; b.textContent = o; b.onclick = () => va(k); hote.append(b); return b; });
  const va = k => { boutons.forEach((b,j) => b.setAttribute('aria-pressed', j === k)); suite(k); };
  va(debut); return va;
}
// Une surface où l'on pointe un endroit, à la souris, au doigt ou aux flèches. Coordonnées de 0 à 1.
function pointe(el, debut, pas, suite) {
  let p = debut; el.tabIndex = 0;
  const va = (x, y) => { p = [borne(x, 0, 1), borne(y, 0, 1)]; suite(...p); };
  const lit = ev => { const r = el.getBoundingClientRect(); va((ev.clientX-r.left)/r.width, (ev.clientY-r.top)/r.height); };
  el.addEventListener('pointerdown', ev => { el.setPointerCapture(ev.pointerId); lit(ev); });
  el.addEventListener('pointermove', ev => { if (el.hasPointerCapture(ev.pointerId)) lit(ev); });
  el.addEventListener('keydown', ev => {
    const d = {ArrowLeft:[-1,0], ArrowRight:[1,0], ArrowUp:[0,-1], ArrowDown:[0,1]}[ev.key];
    if (d) { ev.preventDefault(); va(p[0]+d[0]*pas, p[1]+d[1]*pas); }
  });
  va(...debut); return va;
}
function barres(hote, noms) {
  const lignes = noms.map(nom => { const d = document.createElement('div'); d.innerHTML = `<span>${nom}</span><i></i><output></output>`; hote.append(d); return d; });
  return parts => lignes.forEach((d,k) => { un('i', d).style.setProperty('--p', parts[k]); un('output', d).textContent = pourcent(parts[k]); });
}

// 0. Le chemin complet, avec le mélange de la figure HD.
{
  const [bruit, latent, petite, grande] = document.querySelectorAll('#fig-chaine .carre');
  montre(bruit, 'grille-hybride.png', 4, 1, 0, 0, 'Une grille de bruit'); montre(latent, 'grille-hybride.png', 4, 1, 3, 0, 'Un latent');
  montre(petite, 'hybride-256.png', 1, 1, 0, 0, 'Un tigre au visage doré, coiffé comme un pharaon'); montre(grande, 'hybride-512.jpg', 1, 1, 0, 0, 'La même image en HD');
}

// 1. La grille latente, case par case.
{
  const f = un('#fig-grille'), [g, i] = f.querySelectorAll('.carre'), marques = f.querySelectorAll('.case'), toile = un('canvas', f), ctx = toile.getContext('2d');
  montre(g, 'grille-tigre.png', 4, 1, 3, 0); montre(i, 'passes-tigre.jpg', 4, 2, 3, 0);
  let nombres = null, ici = [7, 5];
  const dessine = () => {
    const [c, l] = ici; marques.forEach(m => { m.style.left = 6.25*c+'%'; m.style.top = 6.25*l+'%'; });
    if (!nombres) return;
    const v = nombres.slice(128*(16*l+c), 128*(16*l+c+1)), W = toile.width = 1280, H = toile.height = 200;
    ctx.fillStyle = couleur('--accent'); v.forEach((x,k) => ctx.fillRect(10*k+1, x > 0 ? H/2*(1-x/3) : H/2, 8, Math.max(2, Math.abs(x)/3*H/2)));
    ctx.fillStyle = couleur('--ink-faint'); ctx.fillRect(0, H/2, W, 1);
    un('.etat', f).textContent = `Case de la ligne ${l+1}, colonne ${c+1} : 128 nombres, ici entre ${n(Math.min(...v), 1)} et ${n(Math.max(...v), 1)}. Ils décrivent surtout le carré de 16 × 16 pixels entouré à droite.`;
  };
  const suit = (x, y) => { ici = [x, y].map(t => Math.min(15, Math.floor(t*16))); dessine(); };
  pointe(g, [.47, .34], 1/16, suit); pointe(i, [.47, .34], 1/16, suit);
  const source = new Image(); source.src = image('latent-tigre.png');
  source.onload = () => {
    const t = document.createElement('canvas'); t.width = 128; t.height = 256; const x = t.getContext('2d'); x.drawImage(source, 0, 0);
    nombres = Array.from(x.getImageData(0, 0, 128, 256).data).filter((_,k) => k%4 === 0).map(v => (v-127.5)/127.5*3); dessine();
  };
  matchMedia('(prefers-color-scheme:dark)').addEventListener('change', dessine);
}

// 2. Les trois steps.
{
  const f = un('#fig-passes'), [g, z, x] = f.querySelectorAll('.carre'), noms = ['tigre', 'phare', 'renard'], [suite, retour] = f.querySelectorAll('.pas .btn');
  const dit = ['Départ : la grille ne contient que du bruit. À droite, ce que le modèle devine de l’image finale dès le premier step.',
    'Après 1 step : 9 % du chemin. La grille ressemble encore à du bruit, mais ce que le modèle devine est déjà plus précis.',
    'Après 2 steps : 28 % du chemin. Le modèle devine maintenant l’image finale : il ne reste qu’à aller jusqu’à elle.',
    'Après 3 steps : le dernier a parcouru d’un coup les 72 % restants. La grille a rejoint l’image devinée.'];
  let k = 0, sujet = 0;
  const va = () => {
    montre(g, `grille-${noms[sujet]}.png`, 4, 1, k, 0, 'La grille latente'); montre(z, `passes-${noms[sujet]}.jpg`, 4, 2, k, 0, 'La grille décodée'); montre(x, `passes-${noms[sujet]}.jpg`, 4, 2, k, 1, 'L’image devinée');
    un('.etat', f).textContent = dit[k]; suite.disabled = k === 3; retour.disabled = k === 0;
  };
  suite.onclick = () => { k++; va(); }; retour.onclick = () => { k = 0; va(); };
  choix(un('.sujets', f), ['Le tigre', 'Le phare', 'Le renard'], s => { sujet = s; va(); });
}

// 3. Entre deux idées : la distance, la part, l'image.
{
  const f = un('#fig-deux'), svg = un('svg', f), r = un('input', f), vue = un('.carre', f);
  const A = {x:0, y:0, z:0}, B = {x:.6, y:0, z:0}, part = t => poids([A,B], {x:.6*t, y:0, z:0})[1], X = t => 40+t*340, Y = p => 340-p*310;
  const courbe = g => Array.from({length:101}, (_,k) => `${k ? 'L' : 'M'}${X(k/100).toFixed(1)} ${Y(g(k/100)).toFixed(1)}`).join('');
  svg.innerHTML = `<path d="M40 30V340H380" fill="none" stroke="var(--line)"/><path d="${courbe(t => t)}" fill="none" stroke="var(--ink-faint)" stroke-dasharray="4 4"/>
    <path d="${courbe(part)}" fill="none" stroke="var(--accent)" stroke-width="2.5"/><circle r="6" fill="var(--accent)" stroke="var(--surface)" stroke-width="2"/>
    <text x="34" y="34" text-anchor="end">100</text><text x="34" y="344" text-anchor="end">0</text><text x="48" y="16">part du masque, en %</text><text x="40" y="364">tigre</text><text x="380" y="364" text-anchor="end">masque</text><text x="128" y="212" text-anchor="end">part régulière</text>`;
  const va = () => {
    const t = r.value/100, p = part(t), c = un('circle', svg); c.setAttribute('cx', X(t)); c.setAttribute('cy', Y(p)); un('output', f).textContent = n(100*t)+' %';
    const k = Math.round(20*p); montre(vue, 'fondu.jpg', 7, 3, k%7, Math.floor(k/7), 'L’image à cet endroit');
    un('.etat', f).textContent = `À ${n(100*t)} % du chemin : tigre ${pourcent(1-p)}, masque ${pourcent(p)}.`;
  };
  r.oninput = va; va();
}

// 4. Un plan à quatre idées. Mêmes places que dans outils/explications.py.
{
  const f = un('#fig-plan'), [carte, vue] = f.querySelectorAll('.carre'), c = un('.curseur', f), N = 17;
  const idees = [['Tigre',-.3,-.3], ['Masque',.3,-.3], ['Androïde',-.3,.3], ['Statue',.3,.3]].map(([nom,x,y]) => ({nom, x, y, z:0})), maj = barres(un('.parts', f), idees.map(i => i.nom));
  idees.forEach(i => { const s = document.createElement('span'); s.className = 'repere'; s.textContent = i.nom; s.style.left = 100*(i.x+.5)+'%'; s.style.top = 100*(i.y+.5)+'%'; carte.append(s); });
  carte.append(c);
  // Chaque vignette est centrée sur l'endroit qu'elle montre : celles du bord dépassent de moitié.
  Object.assign(carte.style, {backgroundImage:`url(${image('plan-fond.jpg')})`, backgroundSize:'112.5%', backgroundPosition:'50% 50%'});
  pointe(carte, [.5, .36], 1/(N-1), (x, y) => {
    c.style.left = 100*x+'%'; c.style.top = 100*y+'%'; maj(poids(idees, {x:x-.5, y:y-.5, z:0}));
    montre(vue, 'plan.jpg', N, N, Math.round(x*(N-1)), Math.round(y*(N-1)), 'L’image à cet endroit');
  });
}

// 5. L'espace en trois dimensions.
{
  const f = un('#fig-espace'), toile = un('canvas', f), ctx = toile.getContext('2d'), noms = ['Tigre', 'Masque', 'Statue', 'Androïde', 'Phare', 'Renard'];
  const regles = [...f.querySelectorAll('input')], maj = barres(un('.parts', f), noms);
  const plat = noms.map((_,k) => ({x:.42*Math.sin(k*Math.PI/3), y:-.42*Math.cos(k*Math.PI/3), z:0}));
  let idees = disposition(6), vue = VUE, W = 0;
  // Une planche de 6 × 6 : les six idées, puis le milieu de chacune des 15 paires, en volume et à plat.
  const planche = new Image(), PAIRES = noms.flatMap((_,a) => noms.slice(a+1).map((_,k) => `${a}-${a+1+k}`)); planche.src = image('espace.jpg'); planche.onload = () => dessine();
  const rond = (p, rayon, k, bord, l) => {
    const c = planche.naturalWidth/6; ctx.save(); ctx.beginPath(); ctx.arc(p[0], p[1], rayon, 0, 7); ctx.fillStyle = couleur('--surface-2'); ctx.fill(); ctx.clip();
    if (c) ctx.drawImage(planche, k%6*c, Math.floor(k/6)*c, c, c, p[0]-rayon, p[1]-rayon, 2*rayon, 2*rayon);
    ctx.restore(); ctx.beginPath(); ctx.arc(p[0], p[1], rayon, 0, 7); ctx.strokeStyle = couleur(bord); ctx.lineWidth = l; ctx.stroke();
  };
  const ecran = p => { const [x,y,z] = vers(vue, p), k = .56*W*1.9/(1.9+z); return [W/2+x*k, W*.43+y*k, z]; };
  const dessine = () => {
    const d = devicePixelRatio; W = toile.clientWidth; if (!W) return; toile.width = W*d; toile.height = W*.86*d; ctx.setTransform(d,0,0,d,0,0);
    const trait = (a, b, c, l) => { ctx.beginPath(); ctx.moveTo(a[0],a[1]); ctx.lineTo(b[0],b[1]); ctx.strokeStyle = c; ctx.lineWidth = l; ctx.stroke(); };
    for (let a = 0; a < 8; a++) for (const b of [1,2,4]) if (!(a & b)) trait(...[a, a|b].map(m => ecran({x:m&1?.5:-.5, y:m&2?.5:-.5, z:m&4?.5:-.5})), couleur('--ink-faint')+(a & 4 ? '33' : b === 4 ? '55' : 'cc'), a & 4 ? 1 : 1.5);
    const voisins = hybrides(idees).filter(h => h.parents.length === 2), ici = {x:+regles[0].value, y:+regles[1].value, z:+regles[2].value}, parts = poids(idees, ici);
    voisins.forEach(h => trait(...h.parents.map(ecran), couleur('--ink-faint'), .8));
    idees.forEach((i,k) => { if (parts[k] > .01) trait(ecran(ici), ecran(i), couleur('--hl'), 1+7*parts[k]); });
    const c = ecran(ici);
    const taille = p => W*(.05-.042*p[2]), milieux = voisins.map(h => [ecran(h), 6 + (idees === plat ? 15 : 0) + PAIRES.indexOf(h.parents.map(p => idees.indexOf(p)).join('-'))]);
    [...idees.map((i,k) => [ecran(i), k]), ...milieux].sort((a,b) => b[0][2]-a[0][2]).forEach(([p,k]) => {
      if (k > 5) { rond(p, taille(p)*.55, k, '--surface', 1.5); return; }
      rond(p, taille(p), k, '--accent', 2.5);
    });
    ctx.font = `500 ${W < 330 ? 11 : 13}px ${couleur('--ui')}`; ctx.textAlign = 'center'; ctx.lineWidth = 4; ctx.strokeStyle = couleur('--surface'); ctx.fillStyle = couleur('--ink');
    idees.forEach((i,k) => { const p = ecran(i), y = p[1]+taille(p)+13; ctx.strokeText(noms[k], p[0], y); ctx.fillText(noms[k], p[0], y); });
    ctx.beginPath(); ctx.arc(c[0], c[1], 7, 0, 7); ctx.fillStyle = couleur('--hl'); ctx.fill(); ctx.lineWidth = 2; ctx.stroke();
    maj(parts); regles.forEach(r => { r.nextElementSibling.textContent = n(+r.value, 2); });
    un('.etat', f).textContent = `${voisins.length} paires voisines sur 15 possibles, reliées par un trait fin : à mi-chemin, aucune autre idée n’est plus proche.`;
  };
  let avant = null; toile.style.touchAction = 'pan-y'; toile.style.cursor = 'grab';
  toile.onpointerdown = ev => { toile.setPointerCapture(ev.pointerId); avant = [ev.clientX, ev.clientY]; };
  toile.onpointermove = ev => { if (!avant || !toile.hasPointerCapture(ev.pointerId)) return; vue = tourne(vue, -(ev.clientX-avant[0])*.008, (ev.clientY-avant[1])*.008); avant = [ev.clientX, ev.clientY]; dessine(); };
  toile.onpointerup = toile.onpointercancel = () => { avant = null; };
  regles.forEach(r => { r.oninput = dessine; });
  choix(un('.boutons', f), ['En volume', 'À plat'], k => { idees = k ? plat : disposition(6); dessine(); });
  new ResizeObserver(dessine).observe(toile); matchMedia('(prefers-color-scheme:dark)').addEventListener('change', dessine);
}

// 6. Deux façons de mélanger les prompts.
{
  const TIGRE = ['début', 'a', 'tiger'], MASQUE = ['début', 'gold', 'en', 'ph', 'araoh', 'mask', ',', 'blue', 'stripes', ',', 'black', 'background'];
  const jeton = (t, genre) => `<span class="${genre}">${t}</span>`;
  un('#fig-tokens .paires').innerHTML = MASQUE.map((m,k) => jeton(TIGRE[k] ?? 'padding', k < 3 ? 'a' : 'vide') + jeton(m, 'b')).join('');
  un('#fig-tokens .suite').innerHTML = [...TIGRE.map(t => [t, 'a', .45]), ...MASQUE.map(t => [t, 'b', .55])].map(([t,g,p]) => jeton(t, g) + `<i class="${g}" style="--p:${p}"></i>`).join('');
}
{
  const f = un('#fig-textes'), [a, b] = f.querySelectorAll('.carre'), r = un('input', f);
  const va = () => { const k = +r.value; un('output', f).textContent = `${10+10*k} %`; montre(a, 'addition.jpg', 7, 2, k, 0, 'Moyenne des deux prompts'); montre(b, 'addition.jpg', 7, 2, k, 1, 'Prompts bout à bout'); };
  r.oninput = va; va();
}

// 7. Les versions et la dérive.
{
  const f = un('#fig-versions'), cases = Array.from({length:6}, () => { const d = document.createElement('div'); d.className = 'carre'; un('.grille6', f).append(d); return d; });
  choix(un('.boutons', f), ['Bruit seul', 'Bruit et embeddings décalés'], l => cases.forEach((c,k) => montre(c, 'versions.jpg', 6, 2, k, l, `Seed ${k+1}`)));
  const g = un('#fig-derive'), [pave, vue] = g.querySelectorAll('.carre'), c = un('.curseur', g);
  montre(pave, 'derive.jpg', 1, 1, 0, 0);
  pointe(pave, [.45, .25], .1, (x, y) => { c.style.left = 100*x+'%'; c.style.top = 100*y+'%'; montre(vue, 'derive.jpg', 10, 10, Math.min(9, Math.floor(10*x)), Math.min(9, Math.floor(10*y)), 'L’image à cet endroit'); });
}

// 8. Le rythme d'un trajet réel : écart entre deux images successives, moyenné par groupes de cinq.
{
  const AVANT = [1.9,1.7,1.7,1.4,1,1.1,1.1,1.2,1,1,1.1,1.2,1.3,1.5,1.6,1.7,1.9,1.8,2.2,2.6,2.7,1.7,2.1,2.2,2.2,2,2,1.8,1.5,1.3,1.2,1.1,1.1,1.1,1.1,1.1,1.1,1.2,1.5,1.3,1.2,.9,.8,.8,1,1.4,2.1,2.5,2.6,2.4,2,1.6,1.3,1.1,.9,.7,.6,.6,.6,.5,.5,0,.3,.5,.6,.7,.8,.9,1.1,1.2,1.5,1.8,2.1,2.5,2.9,3.4,4.4,4.1,2.8];
  const APRES = [1.7,1.9,1.8,1.8,1.8,1.9,1.9,1.9,1.9,1.9,1.9,1.8,1.8,1.8,1.7,1.8,1.7,1.6,1.7,1.7,1.7,1.5,1.5,1.5,1.6,1.6,1.6,1.6,1.6,1.7,1.6,1.6,1.6,1.7,1.6,1.8,1.8,1.8,1.8,1.8,1.6,1.5,1.5,1.5,1.5,1.6,1.6,1.6,1.6,1.8,1.4,1.6,1.6,1.6,1.6,1.5,1.6,1.6,1.6,1.6,1.6,1.5,2.1,2.1,2.1,2.1,2.1,2.1,2.1,2.1,2.1,2.1,2.1,2.1,2.3,2.2,2.3,2.1,2.1];
  const f = un('#fig-rythme'), svg = un('svg', f), X = k => 30+k/(AVANT.length-1)*590, Y = v => 210-v*40, trace = l => l.map((v,k) => `${k ? 'L' : 'M'}${X(k).toFixed(1)} ${Y(v)}`).join('');
  svg.innerHTML = [0,1,2,3,4].map(v => `<path d="M30 ${Y(v)}H620" stroke="var(--line)"/><text x="22" y="${Y(v)+4}" text-anchor="end">${v}</text>`).join('') +
    `<path class="l" stroke="var(--ink-faint)"/><path d="${trace(AVANT)}" fill="none" stroke="var(--hl)" stroke-width="2"/><path d="${trace(APRES)}" fill="none" stroke="var(--accent)" stroke-width="2.5"/>
    <text x="30" y="16">écart entre deux images successives, sur 255</text><text x="30" y="232">0 s</text><text x="620" y="232" text-anchor="end">13 s</text>`;
  svg.onpointermove = ev => {
    const r = svg.getBoundingClientRect(), k = Math.round(borne(((ev.clientX-r.left)/r.width*640-30)/590, 0, 1)*(AVANT.length-1)); un('.l', svg).setAttribute('d', `M${X(k)} 25V210`);
    un('.etat', f).textContent = `À ${n(k/6, 1)} s : ${n(AVANT[k], 1)} avant correction, ${n(APRES[k], 1)} après.`;
  };
}

// 9. La même image, avant et après le modèle HD.
{
  const f = un('#fig-hd'), c = un('.compare', f), [dessous, dessus] = c.querySelectorAll('div'), droite = c.querySelectorAll('span')[1];
  const TAILLES = [512, 1024, 1536], ZONES = [[1,50,50], [4,34,34], [4,50,8], [4,50,62]];
  let taille = 1, zone = 0;
  const va = () => {
    const [k, x, y] = ZONES[zone]; dessous.style.backgroundImage = `url(${image(`hybride-${TAILLES[taille]}.jpg`)})`; dessus.style.backgroundImage = `url(${image('hybride-256.png')})`;
    for (const d of [dessous, dessus]) { d.style.backgroundSize = `${100*k}%`; d.style.backgroundPosition = `${x}% ${y}%`; } droite.textContent = `${TAILLES[taille]} × ${TAILLES[taille]}`;
  };
  pointe(c, [.5, .5], .05, x => c.style.setProperty('--x', 100*x+'%'));
  choix(un('.tailles', f), TAILLES.map(t => `${t} px`), k => { taille = k; va(); }, 1); choix(un('.zones', f), ['Entière', 'L’œil', 'La coiffe', 'Le museau'], k => { zone = k; va(); });
}
// 10. Ses entrées, ses deux steps, ses seeds, et ce qui en reste à 256 px.
{
  const [bruit, source, , sortie] = document.querySelectorAll('#fig-entrees .carre');
  montre(bruit, 'hd-passes.jpg', 3, 2, 0, 0, 'Du bruit'); montre(source, 'hybride-256.png', 1, 1, 0, 0, 'L’image de départ'); montre(sortie, 'hybride-512.jpg', 1, 1, 0, 0, 'L’image HD');
  const f = un('#fig-passes-hd'); f.querySelectorAll('.carre').forEach((c,k) => montre(c, 'hd-passes.jpg', 3, 2, [0,0,1,2][k], k === 1 ? 1 : 0, ['Le bruit de départ', 'Deviné au premier step', 'La grille après un step', 'Après deux steps'][k]));
  const g = un('#fig-graines'), [vue, carte] = g.querySelectorAll('.carre'); montre(carte, 'hd-dispersion.jpg', 1, 1, 0, 0, 'Dispersion entre les quatre essais');
  choix(un('.boutons', g), ['Essai 1', 'Essai 2', 'Essai 3', 'Essai 4'], k => montre(vue, 'hd-graines.jpg', 4, 1, k, 0, `Essai ${k+1}`));
  const h = un('#fig-reduite'); ['hybride-256.png', 'hd-reduite.png', 'hd-ecart.png', 'hd-ecart-recale.png'].forEach((i,k) => montre(h.querySelectorAll('.carre')[k], i, 1, 1, 0, 0, ['Original', 'Version HD réduite', 'Différence', 'Différence après recalage'][k]));
  const s = un('#fig-sans'); s.querySelectorAll('.carre').forEach((c,k) => k ? montre(c, 'hd-sans-reference.jpg', 2, 1, k-1, 0, 'Sans montrer l’image') : montre(c, 'hybride-256.png', 1, 1, 0, 0, 'L’image à agrandir'));
}

// Le sommaire.
const titres = [...document.querySelectorAll('.prose h2')], liste = un('.toc ol');
titres.forEach((h,k) => { const l = document.createElement('li'); l.innerHTML = `<a href="#${h.id}">${h.dataset.court ?? h.textContent}</a>`; liste.append(l); h.insertAdjacentHTML('afterbegin', `<span>${k+1}</span>`); });
const liens = liste.querySelectorAll('a'), suit = () => { const k = titres.findLastIndex(h => h.getBoundingClientRect().top < 140); liens.forEach((a,j) => a.classList.toggle('ici', j === Math.max(0, k))); };
addEventListener('scroll', suit, {passive:true}); suit();
