// Point d'entrée : chaque module s'occupe d'un morceau de la page. Carte des modules : docs/ARCHITECTURE.md.
import './carte.js';
import './source.js';
import './versions.js';
import './portee.js';
import './montage.js';
import './film.js';
import './idees.js';
import './photo.js';
import './peinture.js';
import './bibliotheque.js';
import './cartes.js';
import './visionneuse.js';
import { annonce } from './etat.js';
import { connecte } from './serveur.js';

annonce('idees', 'trajet');
connecte();
