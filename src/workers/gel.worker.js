/* De worker van de gel-editor (S129): bij een grote foto de pixelstap en de kamtanden buiten de hoofddraad.
   Vite zet dit als tekst in de bundel (?worker&inline in src/engines/gelfoto.js); src/lib/inworker.js start hem uit
   een Blob-URL en valt anders terug op de hoofddraad. */
import {serve} from '../lib/inworker.js';
import {gelPrep} from '../lib/gelpix.js';

serve({gelPrep});
