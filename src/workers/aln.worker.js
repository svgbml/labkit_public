/* De worker van Alignment bekijken (S190): een grote uitlijning inlezen, de identiteitsmatrix rekenen en (S185) een paar sequenties uitlijnen buiten de
   hoofddraad. Vite zet dit als tekst in de bundel (?worker&inline in Aln.vue); src/lib/inworker.js start hem uit een
   Blob-URL en valt anders terug op de hoofddraad. */
import './worker-shim.js';
import {serve} from '../lib/inworker.js';
import {parseAlignment, alnPim} from '../lib/alignment.js';
import {progressiveAlign} from '../lib/progressive.js';

serve({parseAlignment, alnPim, progressiveAlign});
