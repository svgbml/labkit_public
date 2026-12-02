/* Een worker heeft geen document en geen window. Modules uit src/lib/ die bij het laden iets op de pagina
   zetten (seq.js haakt een klik aan het document, expose() schrijft naar window) breken daar anders op.
   Deze module wordt als eerste geïmporteerd, zodat zulke regels in de worker niets doen (S190). */
if (typeof window === 'undefined') self.window = self;
if (typeof document === 'undefined') self.document = {addEventListener() {}, removeEventListener() {}};
