// L'application elle-même, filmée en temps réel : un serveur à part, un Chrome sans fenêtre au profil neuf, et le curseur
// promené comme à la souris. Rien n'est accéléré.   node presentation/capture.mjs <dossier> [photo]
import { spawn } from 'node:child_process';
import fs from 'node:fs';

const [, , D, photo] = process.argv, PORT = 8018, L = 1080, H = 1215, DPR = 1, DUREE = 6.2;
const pause = ms => new Promise(r => setTimeout(r, ms));
const racine = new URL('..', import.meta.url).pathname, profil = `${D}/chrome`;
const serveur = spawn('.venv/bin/python', ['serveur.py', '--port', PORT], { cwd: racine, stdio: 'inherit' });
const chrome = spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', `--user-data-dir=${profil}`, '--remote-debugging-port=0', '--no-first-run', '--mute-audio', '--hide-scrollbars', `--window-size=${L},${H}`, 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
const adresse = await new Promise(r => { let s = ''; chrome.stderr.on('data', d => { s += d; const m = s.match(/listening on ws:\/\/(\S+?)\//); if (m) r(m[1]); }); });
const page = (await (await fetch(`http://${adresse}/json`)).json()).find(t => t.type === 'page'), prise = new WebSocket(page.webSocketDebuggerUrl);
await new Promise(r => prise.onopen = r);
let n = 0; const attend = new Map(), images = [];
prise.onmessage = ev => {
  const m = JSON.parse(ev.data);
  if (m.id) { attend.get(m.id)?.(m.result ?? m); attend.delete(m.id); }
  if (m.method === 'Page.screencastFrame') { images.push([m.params.metadata.timestamp, m.params.data]); dit('Page.screencastFrameAck', { sessionId: m.params.sessionId }); }
};
const dit = (method, params = {}) => new Promise(r => { attend.set(++n, r); prise.send(JSON.stringify({ id: n, method, params })); });
const calcule = async f => (await dit('Runtime.evaluate', { expression: f, awaitPromise: true, returnByValue: true })).result?.value;
try {
  for (let k = 0; k < 120; k++) { try { await fetch(`http://localhost:${PORT}/`); break; } catch { await pause(500); } }
  await dit('Page.enable'); await dit('Emulation.setDeviceMetricsOverride', { width: L, height: H, deviceScaleFactor: DPR, mobile: false });
  const textes = Object.fromEntries(JSON.parse(fs.readFileSync(`${racine}donnees/bibliotheque.json`)).idees.map(i => [i.nom, i.texte]));
  const choix = [['Trône baroque', 'Baroque throne'], ['Chaise en plastique', 'Plastic chair'], ['Fauteuil de mousse', 'Mossy armchair'], ['Fauteuil en rotin', 'Rattan chair'], ['Fauteuil gonflable', 'Inflatable chair'], ['Fauteuil club', 'Club armchair']];
  // À plat et de face : en glissant la souris, le curseur passe exactement sur les idées.
  const lieux = choix.map((_, k) => ({ x: .5 * Math.cos((k - 2.5) * Math.PI / 3), y: .32 * Math.sin((k - 2.5) * Math.PI / 3), z: 0 })), idees = choix.map(([f, nom], k) => ({ nom, texte: textes[f], graine: 1, garde: 1, debut: 2, u: .8, v: .8, ...lieux[k] }));
  const etat = { version: 2, ...lieux[0], vue: [1, 0, 0, 0, 1, 0, 0, 0, 1], loupe: { zoom: 1.45, x: 0, y: -.03 }, hd: false, variete: .4, derive: .2, onglet: 'versions', trajet: { points: [], boucle: false, retour: 3, regulier: true }, idees };
  await dit('Page.navigate', { url: `http://localhost:${PORT}/` }); await pause(800);
  await calcule(`localStorage['explorateur-latent'] = ${JSON.stringify(JSON.stringify(etat))}`);
  await dit('Page.reload'); await pause(1500);
  // Cadre du film : l'image en haut, l'espace dessous. Ce sont les éléments de l'application, rangés autrement.
  await calcule(`(() => { const s = document.createElement('style'); s.textContent = ${JSON.stringify(fs.readFileSync(new URL('capture.css', import.meta.url), 'utf8'))}; document.head.append(s);
    const c = document.createElement('div'); c.id = 'souris'; c.innerHTML = '<svg width="26" height="32" viewBox="0 0 26 32"><path d="M3 2v23l6-5.5 4 9 4.500-2-4-8.700h8.500z" fill="#fff" stroke="#111" stroke-width="2"/></svg>'; document.body.append(c);
    addEventListener('pointermove', ev => c.style.transform = 'translate(' + (ev.clientX - 3) + 'px,' + (ev.clientY - 2) + 'px)', true); })()`);
  for (let k = 0; k < 90; k++) { await pause(500); if (await calcule(`/ms|Neural|GPU/.test(document.querySelector('#etat').textContent) && !document.querySelector('.accroche .attend')`)) break; }
  await pause(3000); console.log(await calcule(`document.querySelector('#etat').textContent`));
  const ecran = await calcule(`[...document.querySelectorAll('.accroche.idee')].map(n => { const r = n.getBoundingClientRect(); return [r.left, r.top]; })`);
  const souris = (type, [x, y], bas) => dit('Input.dispatchMouseEvent', { type, x, y, button: bas ? 'left' : 'none', buttons: bas ? 1 : 0, clickCount: type === 'mouseMoved' ? 0 : 1 });
  if (photo) { const r = await dit('Page.captureScreenshot', { format: 'png' }); fs.writeFileSync(`${D}/appli.png`, Buffer.from(r.data, 'base64')); }
  else {
    // D'une idée à l'autre, à la main : on prend le curseur et on le promène.
    const tour = [0, 1, 4, 3, 2, 5].map(k => ecran[k]), pas = tour.length - 1;
    const lisse = x => x * x * (3 - 2 * x); let t0;
    const promene = async () => {
      t0 = Date.now();
      for (let t; (t = (Date.now() - t0) / 1000) < DUREE;) {
        const q = Math.min(pas - 1e-6, t / DUREE * pas), k = Math.floor(q), x = .35 * lisse(q - k) + .65 * (q - k), [a, b] = [tour[k], tour[k + 1]];
        const courbe = 39 * Math.sin(Math.PI * (q - k)) * (k % 2 ? 1 : -1);
        await souris('mouseMoved', [a[0] + (b[0] - a[0]) * x + courbe, a[1] + (b[1] - a[1]) * x], true); await pause(8);
      }
    };
    // Un tour d'échauffement : le GPU prépare un programme pour chaque longueur de texte. Puis la prise.
    await souris('mouseMoved', tour[0]); await souris('mousePressed', tour[0], true); await promene(); await souris('mouseReleased', tour[pas]);
    await calcule(`(() => { window.durees = []; new MutationObserver(() => { const m = document.querySelector('#etat').textContent.match(/(\\d+) ms/); if (m) durees.push(+m[1]); }).observe(document.querySelector('#etat'), { childList: true, characterData: true, subtree: true }); })()`);
    await souris('mouseMoved', tour[pas]); await souris('mousePressed', tour[pas], true); await souris('mouseMoved', tour[0], true); await pause(600);
    await dit('Page.startScreencast', { format: 'jpeg', quality: 95, everyNthFrame: 1 }); await pause(300);
    await promene();
    await souris('mouseReleased', tour[pas]); await pause(200); await dit('Page.stopScreencast');
    fs.mkdirSync(`${D}/appli`, { recursive: true });
    const debut = t0 / 1000; let k = 0;
    for (let i = 0; i < 60 * 6; i++) { while (k + 1 < images.length && images[k + 1][0] <= debut + i / 60) k++; fs.writeFileSync(`${D}/appli/${String(i).padStart(4, '0')}.jpg`, Buffer.from(images[k][1], 'base64')); }
    const d = (await calcule('durees')).sort((a, b) => a - b), mediane = d[d.length >> 1];
    console.log(d.length, 'dessins, médiane', mediane, 'ms, pire', d.at(-1), mediane > 70 ? ': TROP LENT, le GPU est occupé, à refaire' : ''); if (mediane > 70) process.exitCode = 1;
    console.log(images.length, 'images en', (images.at(-1)[0] - images[0][0]).toFixed(1), 's ;', await calcule(`document.querySelector('#etat').textContent`));
  }
} finally { chrome.kill(); serveur.kill(); }
