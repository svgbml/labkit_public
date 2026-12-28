/* De worker van de kolonieteller: tellen duurt een paar seconden, dus buiten de hoofddraad.
   De beslisbomen komen als argument mee, zodat ze maar één keer in de bundel staan. */
import {serve} from '../lib/inworker.js';
import {countColonies} from '../lib/colonycount.js';

serve({countColonies});
