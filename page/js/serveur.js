// La connexion au serveur. Messages : docs/PROTOCOLE.md.
export const IMAGE = 0, VIGNETTE = 1, HD = 2;
const suites = {pret:[], perdu:[], message:[], [IMAGE]:[], [VIGNETTE]:[], [HD]:[]};
let ws;
export const infos = {pret:false, moteur:'', hd:[], film:false, photos:false, descriptions:false, pinceau:false};
export const quand = (quoi, f) => suites[quoi].push(f);
const previens = (quoi, ...a) => suites[quoi].forEach(f => f(...a));
export function envoie(m) { if (infos.pret) ws.send(JSON.stringify(m)); return infos.pret; }

export function connecte() {
  ws = new WebSocket(`ws://${location.host}/ws`); ws.binaryType = 'arraybuffer';
  ws.onmessage = ({data}) => {
    if (typeof data === 'string') {
      const m = JSON.parse(data);
      if (m.pret) { Object.assign(infos, {pret:true, moteur:m.pret, hd:m.hd, film:m.film, photos:m.photos, descriptions:m.descriptions, pinceau:m.pinceau}); return previens('pret'); }
      return previens('message', m);
    }
    const d = new DataView(data), [genre, id, n] = [0,4,8].map(k => d.getUint32(k, true)), ms = d.getFloat32(12, true);
    const cote = Math.sqrt((data.byteLength-16)/4);
    previens(genre, {id, n, ms, pixels:new ImageData(new Uint8ClampedArray(data, 16), cote, cote)});
  };
  ws.onclose = () => { infos.pret = false; previens('perdu'); setTimeout(connecte, 1500); };
}
