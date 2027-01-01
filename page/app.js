const $ = s => document.querySelector(s), image = $('#image'), ci = image.getContext('2d'), carte = $('#carte'), fond = carte.querySelector('.fond'), cf = fond.getContext('2d'), fils = carte.querySelector('.fils'), ct = fils.getContext('2d');
const PENTE = 4, planche = $('#planche'), CLE = 'explorateur-latent', borne = (v,a,b) => Math.min(b, Math.max(a, v));
const DEPART = { hd:true, variete:.4, derive:.2, idees:[
  {texte:'a red fox in fresh snow, soft morning light'},
  {texte:'a white owl on a branch, soft morning light'},
  {texte:'a lighthouse on a cliff at sunset, oil painting'},
  {texte:'a glass teapot full of flowers, studio photo'},
  {texte:'a small robot made of brass, 3d render'},
  {texte:'a village street in the rain, watercolor'}] };
let e = DEPART;
try { const s = JSON.parse(localStorage[CLE]); if (s.idees.length) e = {x:s.x, y:s.y, z:s.z, vue:s.vue, hd:s.hd ?? true, variete:s.variete ?? .6, derive:s.derive ?? .39, avant:s.avant, idees:s.idees}; } catch {}
// graine : la version choisie. La planche montre d'abord `garde`, puis les graines qui suivent `debut`.
const neuve = i => Object.assign(i, {graine:i.graine ?? 1, garde:i.garde ?? 1, debut:i.debut ?? 2, u:i.u ?? .8, v:i.v ?? .8});
// Deux anneaux décalés, un devant et un derrière : chaque idée touche ses voisines d'anneau et celles d'en face.
function disposition(n) {
  const devant = n < 4 ? n : Math.ceil(n/2), anneau = (m, z, tour) => Array.from({length:m}, (_,k) => { const a = (k+tour)/m*2*Math.PI - Math.PI/2; return {x:.42*Math.cos(a), y:.42*Math.sin(a), z}; });
  return [...anneau(devant, n < 4 ? 0 : -.28, 0), ...anneau(n-devant, .28, .5)];
}
const DROITE = [1,0,0, 0,1,0, 0,0,1];
// Les cartes d'avant la 3D étaient plates, avec x et y de 0 à 1.
const plat = i => i.z === undefined && i.x !== undefined ? Object.assign(i, {x:(i.x-.5)*1.05, y:i.y-.5, z:0}) : i;
const range = l => { const d = disposition(l.length); return l.map((i,k) => neuve(Object.assign(i, d[k]))); };
if (e.idees[0].x === undefined) range(e.idees);
if (e.x === undefined) Object.assign(e, {x:e.idees[0].x, y:e.idees[0].y, z:e.idees[0].z});
plat(e); e.vue ??= DROITE; e.idees.forEach(i => neuve(plat(i))); e.avant?.forEach(plat);

// L'espace vu de face : x à droite, y en bas, z vers le fond. La carte est la coupe qui passe par le cercle jaune, face à nous.
const FOCALE = 2.2, COTE = () => .82*Math.min(carte.clientWidth, carte.clientHeight);
const vers = (v, m = e.vue) => [0,3,6].map(k => m[k]*v.x + m[k+1]*v.y + m[k+2]*v.z);
const retour = ([a,b,c], m = e.vue) => ({x:m[0]*a+m[3]*b+m[6]*c, y:m[1]*a+m[4]*b+m[7]*c, z:m[2]*a+m[5]*b+m[8]*c});
const recul = z => FOCALE / Math.max(.5, FOCALE + z - vers(e)[2]);
const ecran = ([a,b,c]) => { const k = COTE()*recul(c); return [carte.clientWidth/2 + a*k, carte.clientHeight/2 + b*k]; };
const monde = (px, py, z) => { const k = COTE()*recul(z); return retour([(px-carte.clientWidth/2)/k, (py-carte.clientHeight/2)/k, z]); };
function tourne(a, b) {
  const [ca,sa,cb,sb] = [Math.cos(a), Math.sin(a), Math.cos(b), Math.sin(b)], m = e.vue, colonnes = [0,1,2].map(k => {
    const [x,y,z] = [m[k], m[3+k], m[6+k]], x2 = x*ca - z*sa, z2 = x*sa + z*ca; return [x2, y*cb - z2*sb, y*sb + z2*cb];
  });
  const [X,Y] = [0,1].map(r => colonnes.map(c => c[r])), n = v => { const l = Math.hypot(...v); return v.map(t => t/l); }, x = n(X), p = x[0]*Y[0]+x[1]*Y[1]+x[2]*Y[2], y = n(Y.map((t,k) => t - p*x[k]));
  e.vue = [...x, ...y, x[1]*y[2]-x[2]*y[1], x[2]*y[0]-x[0]*y[2], x[0]*y[1]-x[1]*y[0]];
  place(); coupePerimee();
}
// Plusieurs onglets partagent l'enregistrement : seul celui où l'on agit écrit, les autres se rechargent quand on y revient.
let agi = false, perime = false;
const garde = () => { if (agi) localStorage[CLE] = JSON.stringify(e); };
for (const t of ['pointerdown', 'keydown', 'wheel', 'input', 'click']) addEventListener(t, () => agi = true, {capture:true, passive:true});
addEventListener('storage', ev => { if (ev.key === CLE) { agi = false; perime = true; } });
addEventListener('focus', () => { if (perime) location.reload(); });
// Tourner change la coupe, pas le point choisi : l'image, et son rendu HD, restent.
function coupePerimee() { carte.classList.add('tourne'); carte.classList.toggle('promene', !!promenade); programme('carte'); garde(); }
let ws, pret = false, moteur = '', numero = 0, enVol = false, sale = true, rythme = 0, promenade = false, dernier = 0, etape = null;
let choisie = null, grille = {c:0, l:0}, colonnes = 0;
const numeros = {carte:0, versions:0}, minuteurs = {};

// Une seule demande à la fois : la suivante part au retour de l'image, avec l'état le plus récent.
function demande() {
  if (!pret || enVol || !sale) return;
  sale = false; enVol = true;
  ws.send(JSON.stringify({genre:'image', id:++numero, ...corps()}));
}
// Après un moment de calme, un modèle plus gros redessine l'image. Le moindre mouvement l'interrompt.
let minuteurHD, avecHD = false;
function prevoitHD() {
  clearTimeout(minuteurHD);
  if (avecHD && e.hd && !promenade) minuteurHD = setTimeout(() => { if (pret && !enVol && !sale) { ws.send(JSON.stringify({genre:'hd', id:numero})); dit('rendu HD en cours…'); } }, 900);
}
const dit = suite => $('#etat').textContent = `${Math.round(rythme)} ms par image, ${moteur}${suite ? ' · ' + suite : ''}`;
function affiche(px) { if (image.width !== px.width) image.width = image.height = px.width; ci.putImageData(px, 0, 0); }
const envoi = i => ({texte:i.texte.trim(), x:i.x, y:i.y, z:i.z, graine:i.graine, u:i.u, v:i.v});
function corps() {
  const pleines = e.idees.filter(i => i.texte.trim());
  return {idees:(pleines.length ? pleines : e.idees.slice(0,1)).map(envoi), variete:e.variete, derive:e.derive, point:[e.x, e.y, e.z]};
}
// `quoi` : ce qui n'est plus à jour, 'carte' ou 'versions'.
function change(...quoi) {
  sale = true; demande();
  quoi.forEach(programme);
  garde();
}
function programme(q) { clearTimeout(minuteurs[q]); minuteurs[q] = setTimeout(DEMANDES[q], q === 'carte' ? 180 : 400); }
const DEMANDES = {
  carte() {
    if (!pret || promenade) return;
    const c = borne(Math.round(carte.clientWidth/88), 3, 16), l = borne(Math.round(carte.clientHeight/88), 3, 14);
    if (c !== grille.c || l !== grille.l) { grille = {c,l}; fond.width = c*128; fond.height = l*128; }
    const L = carte.clientWidth/COTE(), H = carte.clientHeight/COTE(), suite = o => [o.x, o.y, o.z];
    ws.send(JSON.stringify({genre:'carte', id:++numeros.carte, ...corps(), colonnes:c, lignes:l,
      coin:suite(retour([-L/2, -H/2, vers(e)[2]])), u:suite(retour([L/c, 0, 0])), v:suite(retour([0, H/l, 0]))}));
  },
  versions() {
    if (!pret || promenade || !choisie) return;
    ws.send(JSON.stringify({genre:'versions', id:++numeros.versions, idee:envoi(choisie), graines:graines(), variete:e.variete, derive:e.derive}));
  }
};

function graines() {
  const n = 2*colonnes, g = [choisie.garde];
  for (let s = choisie.debut; g.length < n; s++) if (s !== choisie.garde) g.push(s);
  return g;
}
function montePlanche(vide) {
  colonnes = borne(Math.floor(planche.clientWidth/92), 3, 14);
  planche.style.gridTemplateColumns = `repeat(${colonnes},1fr)`;
  const g = graines();
  while (planche.children.length > g.length) planche.lastChild.remove();
  while (planche.children.length < g.length) {
    const b = document.createElement('button'), c = document.createElement('canvas'); c.width = c.height = 128; b.append(c); planche.append(b);
    b.onclick = () => { arrete(); choisie.graine = +b.dataset.g; marque(); change('carte'); };
  }
  g.forEach((s,k) => {
    const b = planche.children[k];
    if (vide && b.dataset.g !== String(s)) { const c = b.firstChild; c.getContext('2d').clearRect(0,0,128,128); }
    b.dataset.g = s; b.setAttribute('aria-label', `Version ${s}`);
  });
  marque(); change('versions');
}
function marque() { [...planche.children].forEach(b => b.setAttribute('aria-pressed', +b.dataset.g === choisie.graine)); $('#sujet').textContent = choisie.nom || choisie.texte || 'Idée vide'; }
// La planche suit l'idée la plus proche du cercle.
function suit() {
  const d = i => Math.hypot(i.x-e.x, i.y-e.y, i.z-e.z), proche = e.idees.reduce((a,b) => d(b) < d(a) ? b : a);
  if (proche === choisie) return;
  choisie = proche; planche.querySelectorAll('canvas').forEach(c => c.getContext('2d').clearRect(0,0,128,128)); montePlanche();
}

const ARETES = [0,1,2,3,4,5,6,7].flatMap(a => [1,2,4].filter(b => !(a & b)).map(b => [a, a|b])), COINS = [0,1,2,3,4,5,6,7].map(n => ({x:n&1?.5:-.5, y:n&2?.5:-.5, z:n&4?.5:-.5}));
function place() {
  const q = vers(e), v = carte.querySelector('.viseur'), [vx,vy] = ecran(q); v.style.left = vx+'px'; v.style.top = vy+'px'; $('#profondeur').value = q[2];
  const [w,h] = [carte.clientWidth, carte.clientHeight], dpr = devicePixelRatio; if (fils.width !== Math.round(w*dpr) || fils.height !== Math.round(h*dpr)) { fils.width = Math.round(w*dpr); fils.height = Math.round(h*dpr); }
  ct.setTransform(dpr,0,0,dpr,0,0); ct.clearRect(0,0,w,h);
  const trait = (a, b, couleur, largeur) => { ct.beginPath(); ct.moveTo(...a); ct.lineTo(...b); ct.strokeStyle = '#000a'; ct.lineWidth = largeur+2; ct.stroke(); ct.strokeStyle = couleur; ct.lineWidth = largeur; ct.stroke(); };
  const coins = COINS.map(c => ecran(vers(c)));
  if (carte.classList.contains('tourne')) ARETES.forEach(([a,b]) => { ct.beginPath(); ct.moveTo(...coins[a]); ct.lineTo(...coins[b]); ct.strokeStyle = '#eceeea55'; ct.lineWidth = 1; ct.stroke(); });
  // Un fil par idée qui participe à l'image, d'autant plus épais qu'elle compte.
  const poids = e.idees.map(i => (Math.hypot(i.x-e.x, i.y-e.y, i.z-e.z)**2 + 1e-5)**(-PENTE/2)), total = poids.reduce((a,b) => a+b);
  carte.querySelectorAll('.idee').forEach((n,k) => {
    const i = e.idees[k], p = vers(i), [x,y] = ecran(p), r = recul(p[2]), part = poids[k]/total, loin = Math.abs(p[2]-q[2]);
    if (part > .03) trait([vx,vy], [x,y], '#ffd84a', 1 + 5*part);
    n.style.transform = `translate(${x}px,${y}px) translate(-50%,-50%) scale(${borne(r**1.6, .85, 1.35)})`;
    n.style.opacity = borne(1.1 - loin*.9, .45, 1); n.style.zIndex = Math.round(100 + 90*(r-1)); n.textContent = i.nom || i.texte || 'Idée vide';
  });
}
function va({x, y, z}) {
  const avant = vers(e)[2]; Object.assign(e, {x, y, z});
  if (Math.abs(vers(e)[2] - avant) > 1e-4) coupePerimee();
  place(); change(); if (!promenade) suit();
}
// Aller à une idée en traversant ce qui la sépare du point actuel.
let glissade = 0;
function glisse(i) {
  const a = {x:e.x, y:e.y, z:e.z}, b = {x:i.x, y:i.y, z:i.z}, debut = performance.now(), moi = ++glissade;
  const pas = () => {
    if (moi !== glissade) return;
    const t = document.hidden ? 1 : Math.min(1, (performance.now()-debut)/800), s = t*t*(3-2*t);
    va({x:a.x+(b.x-a.x)*s, y:a.y+(b.y-a.y)*s, z:a.z+(b.z-a.z)*s}); if (t < 1) setTimeout(pas, 16);
  };
  pas();
}
function monte() {
  carte.querySelectorAll('.idee').forEach(n => n.remove()); $('#liste').replaceChildren();
  e.idees.forEach((i,k) => {
    const n = document.createElement('button'); n.className = 'idee'; n.title = 'Glisser pour déplacer, cliquer pour y aller';
    let bouge, depart;
    n.onpointerdown = ev => { ev.stopPropagation(); n.setPointerCapture(ev.pointerId); bouge = false; depart = [ev.clientX, ev.clientY]; arrete(); };
    n.onpointermove = ev => {
      ev.stopPropagation();
      if (!n.hasPointerCapture(ev.pointerId) || (!bouge && Math.hypot(ev.clientX-depart[0], ev.clientY-depart[1]) < 4)) return;
      bouge = true; Object.assign(i, monde(...ou(ev), vers(i)[2])); place(); change('carte'); suit();
    };
    n.onclick = () => { if (!bouge) { arrete(); glisse(i); } bouge = false; };
    carte.insertBefore(n, carte.querySelector('.viseur'));
    const li = document.createElement('li'), s = document.createElement('input'), x = document.createElement('button');
    s.value = i.texte; s.placeholder = 'a sleeping cat, photo'; s.setAttribute('aria-label', `Idée ${k+1}`);
    s.onfocus = () => { if (choisie !== i || Math.hypot(i.x-e.x, i.y-e.y, i.z-e.z) > .01) { arrete(); glisse(i); } };
    s.oninput = () => { i.texte = s.value; delete i.nom; place(); marque(); change('carte', 'versions'); };
    x.className = 'b'; x.textContent = '×'; x.setAttribute('aria-label', `Retirer l’idée ${k+1}`); x.disabled = e.idees.length < 2;
    x.onclick = () => { e.idees.splice(k,1); monte(); change('carte'); suit(); };
    li.append(s,x); $('#liste').append(li);
  });
  place();
}
const ou = ev => { const r = carte.getBoundingClientRect(); return [borne(ev.clientX-r.left, 0, r.width), borne(ev.clientY-r.top, 0, r.height)]; };
const FLECHES = {ArrowLeft:[-1,0], ArrowRight:[1,0], ArrowUp:[0,-1], ArrowDown:[0,1]};
const avance = (a, b, c) => { const q = vers(e); va(retour([q[0]+a, q[1]+b, borne(q[2]+c, -.8, .8)])); };
// Glisser le cercle le déplace dans la coupe ; glisser ailleurs fait tourner l'espace ; cliquer y amène le cercle.
let geste = null;
carte.onpointerdown = ev => {
  if (ev.target.id === 'profondeur') return;
  arrete(); carte.setPointerCapture(ev.pointerId);
  const p = ou(ev), c = ecran(vers(e)); geste = {cercle:Math.hypot(p[0]-c[0], p[1]-c[1]) < 26, depart:p, dernier:p, bouge:false};
};
carte.onpointermove = ev => {
  if (!geste || !carte.hasPointerCapture(ev.pointerId)) return;
  const p = ou(ev); if (!geste.bouge && Math.hypot(p[0]-geste.depart[0], p[1]-geste.depart[1]) < 4) return;
  geste.bouge = true;
  if (geste.cercle) va(monde(...p, vers(e)[2])); else tourne((p[0]-geste.dernier[0])*.007, (p[1]-geste.dernier[1])*.007);
  geste.dernier = p;
};
carte.onpointerup = ev => { if (geste && !geste.bouge && !geste.cercle) va(monde(...ou(ev), vers(e)[2])); geste = null; };
carte.onpointercancel = () => geste = null;
carte.addEventListener('wheel', ev => { ev.preventDefault(); arrete(); avance(0, 0, borne(ev.deltaY*(ev.deltaMode ? 16 : 1), -60, 60)*.0012); }, {passive:false});
carte.onkeydown = ev => {
  if (ev.target !== carte) return;
  const f = FLECHES[ev.key], z = {PageUp:1, PageDown:-1}[ev.key]; if (!f && !z) return;
  ev.preventDefault(); arrete();
  if (z) avance(0, 0, z*.03); else if (ev.shiftKey) tourne(f[0]*.08, f[1]*.08); else avance(f[0]*.01, f[1]*.01, 0);
};
$('#profondeur').oninput = ev => { arrete(); avance(0, 0, +ev.target.value - vers(e)[2]); };
image.onpointerdown = ev => { arrete(); image.setPointerCapture(ev.pointerId); };
image.onpointermove = ev => { if (image.hasPointerCapture(ev.pointerId)) derive(ev.movementX, ev.movementY); };
image.onkeydown = ev => { const f = FLECHES[ev.key]; if (!f) return; ev.preventDefault(); arrete(); derive(f[0]*8, f[1]*8); };
function derive(dx, dy) { choisie.u += dx*.008; choisie.v += dy*.008; change('carte', 'versions'); }

const tampon = document.createElement('canvas'); tampon.width = tampon.height = 128;
function connecte() {
  ws = new WebSocket(`ws://${location.host}/ws`); ws.binaryType = 'arraybuffer';
  ws.onmessage = ({data}) => {
    if (typeof data === 'string') {
      const m = JSON.parse(data);
      if (m.erreur) { $('#etat').textContent = m.erreur; enVol = false; return; }
      if (m.hd_rate) { if (m.hd_rate === numero) dit('rendu HD impossible, détail dans le terminal'); return; }
      pret = true; moteur = m.pret; avecHD = m.hd; $('#hd').hidden = !m.hd; enVol = false; change('carte', 'versions'); return;
    }
    const d = new DataView(data), genre = d.getUint32(0,true), id = d.getUint32(4,true), n = d.getUint32(8,true), ms = d.getFloat32(12,true);
    const t = [256,128,128,512][genre], px = new ImageData(new Uint8ClampedArray(data, 16), t, t);
    if (genre === 1) { 
      if (id !== numeros.carte) return;
      const c = n & 255, l = n >> 8 & 255, pas = n >> 16;
      if (carte.classList.contains('tourne') && !promenade) { carte.classList.remove('tourne', 'promene'); place(); }
      if (pas === 1) return cf.putImageData(px, c*128, l*128);
      tampon.getContext('2d').putImageData(px, 0, 0); cf.drawImage(tampon, c*128, l*128, pas*128, pas*128); return;
    }
    if (genre === 2) { if (id === numeros.versions) planche.children[n]?.firstChild.getContext('2d').putImageData(px, 0, 0); return; }
    if (genre === 3) { if (id === numero && !sale && e.hd) { affiche(px); dit(`HD en ${(ms/1000).toFixed(1).replace('.', ',')} s`); } return; }
    affiche(px); enVol = false;
    rythme = rythme ? rythme*.8 + ms*.2 : ms;
    dit(); demande(); prevoitHD();
  };
  ws.onclose = () => { pret = false; enVol = false; $('#etat').textContent = 'Serveur arrêté. Nouvelle tentative…'; setTimeout(connecte, 1500); };
}

// Promenade : le cercle passe d'une idée à l'autre, au hasard.
function arrete() { glissade++; if (promenade) { promenade = false; $('#promenade').setAttribute('aria-pressed', false); suit(); change('carte', 'versions'); } }
function marche(t) {
  if (!promenade) return;
  const dt = Math.min(.1, (t-dernier)/1000 || 0); dernier = t;
  if (!etape || etape.p >= 1) {
    const autres = e.idees.filter(i => !etape || i !== etape.b), b = autres[Math.floor(Math.random()*autres.length)] || e.idees[0];
    etape = {ax:e.x, ay:e.y, b, p:0, az:e.z, duree:3 + 8*Math.hypot(b.x-e.x, b.y-e.y, b.z-e.z)};
  }
  etape.p = Math.min(1, etape.p + dt/etape.duree);
  const s = etape.p*etape.p*(3-2*etape.p);
  va({x:etape.ax + (etape.b.x-etape.ax)*s, y:etape.ay + (etape.b.y-etape.ay)*s, z:etape.az + (etape.b.z-etape.az)*s}); tourne(dt*.15, dt*.04); requestAnimationFrame(marche);
}
$('#promenade').onclick = () => { if (promenade) return arrete(); promenade = true; etape = null; dernier = performance.now(); $('#promenade').setAttribute('aria-pressed', true); requestAnimationFrame(marche); };
$('#hd').setAttribute('aria-pressed', e.hd);
$('#hd').onclick = () => { e.hd = !e.hd; $('#hd').setAttribute('aria-pressed', e.hd); clearTimeout(minuteurHD); if (!e.hd && pret) ws.send(JSON.stringify({genre:'stop'})); change(); };
$('#autres').onclick = () => { arrete(); choisie.debut = Math.max(...graines()) + 1; choisie.garde = choisie.graine; montePlanche(true); };
for (const r of ['variete', 'derive']) { $('#'+r).value = e[r]; $('#'+r).oninput = ev => { e[r] = +ev.target.value; change('carte', 'versions'); }; }
// Une nouvelle idée se pose à l'endroit le plus vide de l'espace.
function place_libre() {
  let mieux = {x:0, y:0, z:0}, max = -1;
  for (let x = -.5; x < .51; x += .125) for (let y = -.5; y < .51; y += .125) for (let z = -.5; z < .51; z += .125) {
    if (Math.hypot(x,y,z) > .56) continue;
    const d = Math.min(...e.idees.map(i => Math.hypot(i.x-x, i.y-y, i.z-z))); if (d > max + 1e-9) { max = d; mieux = {x,y,z}; }
  }
  return mieux;
}
$('#ajout').onclick = () => { arrete(); const p = place_libre(); e.idees.push(neuve({texte:'', ...p})); monte(); va(p); $('#liste li:last-child input').focus(); };
$('#png').onclick = () => image.toBlob(b => { const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = `latent-${Date.now()}.png`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); });

// La bibliothèque : idees.txt, dessiné par bibliotheque.py.
let biblio = null;
function vignette(n) {
  const i = document.createElement('i'), c = biblio.colonnes, l = Math.ceil(biblio.idees.length/c);
  i.style.backgroundSize = `${c*100}% ${l*100}%`; i.style.backgroundPosition = `${n%c/(c-1)*100}% ${Math.floor(n/c)/(l-1)*100}%`; return i;
}
function remplace(numeros) {
  arrete(); e.avant = e.idees; $('#retour').hidden = false;
  e.idees = range(numeros.map(n => ({texte:biblio.idees[n].texte, nom:biblio.idees[n].nom})));
  recommence({x:0, y:0, z:0}); // au centre, la coupe montre toutes les idées
}
function recommence(i = e.idees[0]) { choisie = null; e.vue = DROITE; monte(); va(i); change('carte', 'versions'); }
function coche() { document.querySelectorAll('.livre[data-n]').forEach(b => b.setAttribute('aria-pressed', e.idees.some(i => i.texte === biblio.idees[b.dataset.n].texte))); }
function bascule(n) {
  arrete();
  const {texte, nom} = biblio.idees[n], deja = e.idees.findIndex(i => i.texte === texte);
  if (deja >= 0) { if (e.idees.length < 2) return; e.idees.splice(deja, 1); monte(); change('carte'); suit(); }
  else { const p = place_libre(); e.idees.push(neuve({texte, nom, ...p})); monte(); va(p); change('carte'); }
  coche();
}
function livre(nom, contenu, clic) {
  const b = document.createElement('button'), s = document.createElement('span'); b.className = 'livre'; s.textContent = nom; b.append(contenu, s); b.onclick = clic; return b;
}
function rayon(titre, livres, classe = '') {
  const h = document.createElement('h3'), d = document.createElement('div'); h.textContent = titre; d.className = 'etagere ' + classe; d.append(...livres); $('#rayons').append(h, d);
}
fetch('donnees/bibliotheque.json').then(r => r.ok ? r.json() : null).then(b => {
  if (!b) return;
  biblio = b;
  rayon('Voyages', b.voyages.map(v => { const d = document.createElement('div'); d.append(...v.idees.map(vignette)); return livre(v.nom, d, () => { remplace(v.idees); $('#biblio').close(); }); }), 'v');
  for (const c of new Set(b.idees.map(i => i.categorie)))
    rayon(c, b.idees.flatMap((i,n) => { if (i.categorie !== c) return []; const l = livre(i.nom, vignette(n), () => bascule(n)); l.dataset.n = n; l.title = i.texte; return [l]; }));
  $('#ouvre').hidden = $('#surprise').hidden = false;
});
$('#repartir').onclick = () => { arrete(); const i = choisie; range(e.idees); recommence(i); };
$('#ouvre').onclick = () => { arrete(); coche(); $('#biblio').showModal(); };
$('#ferme').onclick = () => $('#biblio').close();
$('#biblio').onclick = ev => { if (ev.target === $('#biblio')) $('#biblio').close(); };
// Huit idées au hasard, chacune d'une catégorie différente.
$('#surprise').onclick = () => {
  const melange = l => l.map(v => [Math.random(), v]).sort((a,b) => a[0]-b[0]).map(p => p[1]);
  const cats = melange([...new Set(biblio.idees.map(i => i.categorie))]).slice(0, 8);
  remplace(cats.map(c => melange(biblio.idees.flatMap((i,n) => i.categorie === c ? [n] : []))[0]));
};
$('#retour').onclick = () => { arrete(); [e.idees, e.avant] = [e.avant, e.idees]; recommence(); };
$('#retour').hidden = !e.avant;

monte(); suit();
new ResizeObserver(() => { if (borne(Math.floor(planche.clientWidth/92), 3, 14) !== colonnes) montePlanche(); place(); coupePerimee(); }).observe(carte);
connecte();
