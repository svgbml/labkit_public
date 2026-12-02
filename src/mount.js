/* ================= DE COMPONENTEN OP HUN HOST =================
   Elke tool heeft een eigen host in de pagina (src/shell/sections/), bij de kop en de bronregel
   die gewone HTML blijven. calc[tool] blijft bestaan omdat de rest van de app dat aanroept na het
   delen van een link, ongedaan maken en bij het openen; een component rekent zelf opnieuw. */
import {mountTool, mountLazy, lazyRun} from './lib/bridge.js';
import Sigfig from './tools/Sigfig.vue';
import Zprime from './tools/Zprime.vue';
import Pipkeus from './tools/Pipkeus.vue';
import Digest from './tools/Digest.vue';
import Phadj from './tools/Phadj.vue';
import Medium from './tools/Medium.vue';
import Oplossing from './tools/Oplossing.vue';
import Bufcap from './tools/Bufcap.vue';
import Ksp from './tools/Ksp.vue';
import Km from './tools/Km.vue';
import Roc from './tools/Roc.vue';
import Bland from './tools/Bland.vue';
import Westgard from './tools/Westgard.vue';
import Mval from './tools/Mval.vue';
import Munc from './tools/Munc.vue';
import Pipcal from './tools/Pipcal.vue';
import Verdunning from './tools/Verdunning.vue';
import Osmo from './tools/Osmo.vue';
import Reeks from './tools/Reeks.vue';
import Facs from './tools/Facs.vue';
import Transfect from './tools/Transfect.vue';
import Mic from './tools/Mic.vue';
import Groei from './tools/Groei.vue';
import Cdna from './tools/Cdna.vue';
import Gradient from './tools/Gradient.vue';
import Pcr from './tools/Pcr.vue';
import Rnaq from './tools/Rnaq.vue';
import Melt from './tools/Melt.vue';
import Sds from './tools/Sds.vue';
import Ligatie from './tools/Ligatie.vue';
import Wb from './tools/Wb.vue';
import Oligo from './tools/Oligo.vue';
import Titr from './tools/Titr.vue';
import Hh from './tools/Hh.vue';
import Edta from './tools/Edta.vue';
import Molm from './tools/Molm.vue';
import Kjel from './tools/Kjel.vue';
import Units from './tools/Units.vue';
import Enzym from './tools/Enzym.vue';
import Curve from './tools/Curve.vue';
import Elisa from './tools/Elisa.vue';
import Istd from './tools/Istd.vue';
import Purif from './tools/Purif.vue';
import Chrom from './tools/Chrom.vue';
import Spec from './tools/Spec.vue';
import Ic50 from './tools/Ic50.vue';
import Start from './tools/Start.vue';
import Projects from './tools/Projects.vue';
import Settings from './tools/Settings.vue';
import Telkamer from './tools/Telkamer.vue';
import Passage from './tools/Passage.vue';
import Desinf from './tools/Desinf.vue';
import Steril from './tools/Steril.vue';
import Gcomp from './tools/Gcomp.vue';
import Viab from './tools/Viab.vue';
import Seed from './tools/Seed.vue';
import Mpn from './tools/Mpn.vue';
import Inoc from './tools/Inoc.vue';
import Micro from './tools/Micro.vue';
import Teller from './tools/Teller.vue';
import Transf from './tools/Transf.vue';
import Pcrcyclus from './tools/Pcrcyclus.vue';
import Dna from './tools/Dna.vue';
import Gel from './tools/Gel.vue';
import Qplate from './tools/Qplate.vue';
import Qpcr from './tools/Qpcr.vue';
import Widmark from './tools/Widmark.vue';
import Mix from './tools/Mix.vue';
import Ento from './tools/Ento.vue';
import Stature from './tools/Stature.vue';
import Glass from './tools/Glass.vue';
import Strchk from './tools/Strchk.vue';
import Bpa from './tools/Bpa.vue';
import Pmi from './tools/Pmi.vue';
import Kin from './tools/Kin.vue';
import Hwe from './tools/Hwe.vue';
import Rmp from './tools/Rmp.vue';
import Ystr from './tools/Ystr.vue';
import Plasmid from './tools/Plasmid.vue';
import Figuur from './tools/Figuur.vue';
import './tools/platewiz.js';
import Aln from './tools/Aln.vue';
import Seq from './tools/Seq.vue';
import Sanger from './tools/Sanger.vue';
import Pipetteer from './tools/Pipetteer.vue';
import PcrProgramma from './tools/PcrProgramma.vue';
import Verdunningsschema from './tools/Verdunningsschema.vue';
import Kleuringsschema from './tools/Kleuringsschema.vue';
import Planner from './tools/Planner.vue';
import Bench from './tools/Bench.vue';
import Rapport from './tools/Rapport.vue';
import Centrifuge from './tools/Centrifuge.vue';
import Timers from './tools/Timers.vue';
import Plaatindeling from './tools/Plaatindeling.vue';
import Stat from './tools/Stat.vue';
import Gelplan from './tools/Gelplan.vue';
import {gfRefresh} from './tools/gelfoto/tick.js';
import GfGuide from './tools/gelfoto/GfGuide.vue';
import GfHistory from './tools/gelfoto/GfHistory.vue';
import GfAnnot from './tools/gelfoto/GfAnnot.vue';
import GfLink from './tools/gelfoto/GfLink.vue';
import GfDist from './tools/gelfoto/GfDist.vue';
import GfImage from './tools/gelfoto/GfImage.vue';
import GfLibrary from './tools/gelfoto/GfLibrary.vue';
import GfLanes from './tools/gelfoto/GfLanes.vue';
import GfLadder from './tools/gelfoto/GfLadder.vue';
import GfDens from './tools/gelfoto/GfDens.vue';
import GfBands from './tools/gelfoto/GfBands.vue';
import GfVirtual from './tools/gelfoto/GfVirtual.vue';
import GfMarks from './tools/gelfoto/GfMarks.vue';
import GfResult from './tools/gelfoto/GfResult.vue';
import GfFormat from './tools/gelfoto/GfFormat.vue';

/* start() zet alle componenten op hun host. src/legacy/init.js roept het aan, na alle oude
   modules en vóór buildReeks(): op die plek stond de bundel tot S267, zodat calc[tool] en de
   haken op window in dezelfde volgorde gezet worden als voorheen. */
let started = false;
export function start() {
  if (started) return;
  started = true;

  mountLazy('sigfig', '#sf-app', Sigfig);

  mountLazy('zprime', '#zp-app', Zprime, undefined, vm => vm.draw());

  mountLazy('pipkeus', '#pk-app', Pipkeus);

  mountLazy('digest', '#dg-app', Digest);
  mountLazy('plasmid', '#pl-app', Plasmid);
  mountLazy('figuur', '#fig-app', Figuur);
  mountLazy('aln', '#al-app', Aln);
  mountLazy('sanger', '#sg-app', Sanger);   /* S163: pas opzetten bij het eerste openen */

  mountLazy('seq', '#sq-app', Seq);

  mountLazy('phadj', '#pa-app', Phadj);

  mountLazy('medium', '#md-app', Medium);

  /* Oplossing & buffer houdt de rijen van #o-tbl bij. web/index.html heeft die component nodig:
     loadRecipe() zet er een recept in, en TBLDEF['o-tbl'] zet er een opgeslagen tabel in terug of
     duwt er een rij uit het molmassa-gereedschap in. Daarom staat de instantie op window. */
  /* S127: pas bij het openen; calc.oplossing tekent daarna het stappenschema (bufImg) */
  lazyRun('oplossing', () => { const op = mountTool('#o-app', Oplossing); if (op) window.__oplosVm = op.vm; return op; },
    () => { try { bufImg(); } catch (e) {} });

  /* Buffercapaciteit tekent een curve, dus calc.bufcap() laat de component opnieuw tekenen;
     Oplosbaarheid heeft geen tekening en rekent zelf al opnieuw. */
  mountLazy('bufcap', '#bc-app', Bufcap, undefined, vm => vm.draw());

  mountLazy('ksp', '#ks-app', Ksp);

  mountLazy('verdunning', '#d-app', Verdunning);

  mountLazy('osmo', '#os-app', Osmo);

  /* Verdunningsreeks & KVE: de tellingen staan in de globale reeksCounts (bewaard door tblSnap(),
     gezet door tests/validate.py), en buildReeks() in web/index.html laadt ze via deze instantie. */
  mountLazy('reeks', '#r-app', Reeks);

  /* Flowcytometrie: de antilichamentabel (fc-tbl) en de uitkomst zitten in de component. */
  mountLazy('facs', '#fc-app', Facs);

  /* Transfectie (Lipofectamine 3000): de velden en de uitkomst zitten in de component. */
  mountLazy('transfect', '#trf-app', Transfect);

  /* Antibiotica-gevoeligheid: beide tabellen (mi-tbl, mz-tbl) en de uitkomsten zitten in de component. */
  mountLazy('mic', '#mi-app', Mic);

  /* Groeicurve: de metingen (gc-tbl), de velden en de uitkomst zitten in de component. De tekening
     blijft met chart() gemaakt, dus calc.groei() laat de component opnieuw tekenen. */
  mountLazy('groei', '#g2-app', Groei, undefined, vm => vm.draw());

  mountLazy('cdna', '#cd-app', Cdna, {pip: 'cdna'});

  mountLazy('gradient', '#gr-app', Gradient, undefined, vm => vm.draw());

  /* PCR-mastermix: de tabel heeft berekende kolommen en is dus geen lk-etable. TBLDEF['q-tbl'] in
     web/index.html zet, duwt en leest rijen via window.__pcrVm. calc.pcr() laat de buizenrek
     opnieuw tekenen (taal, thema). */
  mountLazy('pcr', '#q-app', Pcr, {pip: 'pcr'}, vm => vm.draw());

  mountLazy('rnaq', '#rq-app', Rnaq);

  /* qPCR-smeltcurve tekent −dF/dT met chart(); calc.melt() laat de tekening opnieuw maken
     (taal, thema). */
  mountLazy('melt', '#ml-app', Melt, undefined, vm => vm.draw());

  /* SDS-PAGE monsters en Ligatie: pip houdt de pipetteergrens (pipScan) werkend na elke render.
     De monstertabel van SDS is een lk-etable (TBLDEF['ss-tbl'] met set/push/get/blank). */
  mountLazy('sds', '#ss-app', Sds, {pip: 'sds'});

  mountLazy('ligatie', '#l-app', Ligatie, {pip: 'ligatie'});

  /* Western blot-normalisatie en Primers oplossen: beide tabellen hebben een eigen <table> met
     haken op TBLDEF in web/index.html (via window.__wbVm en window.__olVm). calc.wb() laat de
     grafiek opnieuw tekenen (taal, thema, verslag-PNG). Primers oplossen houdt de pipetteergrens
     (pipScan) via {pip: 'oligo'}. */
  mountLazy('wb', '#wb-app', Wb, undefined, vm => vm.draw());

  mountLazy('oligo', '#ol-app', Oligo, {pip: 'oligo'});
  /* Titratiecurve tekent een curve, dus calc.titr() laat de component opnieuw tekenen. */
  mountLazy('titr', '#ti-app', Titr, undefined, vm => vm.draw());

  mountLazy('hh', '#hh-app', Hh);

  mountLazy('edta', '#ed-app', Edta);

  /* Molmassa: parseFormula() en ATOM blijven in web/index.html; de component roept ze aan. */
  mountLazy('molm', '#mm-app', Molm);

  mountLazy('kjel', '#kj-app', Kjel);

  mountLazy('units', '#un-app', Units);

  /* Enzymkinetiek tekent een grafiek, dus calc.enzym() laat de component opnieuw tekenen. mmFit()
     blijft in web/index.html. De tabel #k-tbl is een <lk-etable> en zet zelf TBLDEF['k-tbl']. */
  mountLazy('enzym', '#en-app', Enzym, undefined, vm => vm.draw());

  /* Standaardcurve tekent een grafiek, dus calc.curve() laat de component opnieuw tekenen. fitCurve()
     blijft in web/index.html. De tabellen #s-std en #s-unk zijn <lk-etable> met berekende kolommen. */
  mountLazy('curve', '#cu-app', Curve, undefined, vm => vm.draw());

  /* ELISA tekent een curve op een canvas, dus calc.elisa() laat de component opnieuw tekenen. */
  mountLazy('elisa', '#el-app', Elisa, undefined, vm => vm.draw());

  /* Interne standaard tekent een kalibratielijn, dus calc.istd() laat de component opnieuw tekenen. */
  mountLazy('istd', '#isd-app', Istd, undefined, vm => vm.draw());

  /* Eiwitzuivering tekent een grafiek op een canvas, dus calc.purif() laat de component opnieuw tekenen. */
  mountLazy('purif', '#pf-app', Purif, undefined, vm => vm.draw());

  /* Chromatografie tekent een chromatogram op een canvas, dus calc.chrom() laat de component opnieuw tekenen. */
  mountLazy('chrom', '#chr-app', Chrom, undefined, vm => vm.draw());

  /* Spectrofotometrie rekent in de component zelf; calc.spec() hoeft niets te doen. */
  mountLazy('spec', '#sp-app', Spec);

  /* Dosis-respons tekent een fit op een canvas, dus calc.ic50() laat de component opnieuw tekenen. */
  mountLazy('ic50', '#ic-app', Ic50, undefined, vm => vm.draw());
  /* Telkamer: de vakken van k-sq hangen van de kamer af; de component zet window.__telkamerVm
     zodat kSq() in web/index.html hem direct kan laten tekenen. */
  mountLazy('telkamer', '#k-app', Telkamer);

  mountLazy('passage', '#ps-app', Passage);

  mountLazy('desinf', '#ds-app', Desinf);

  /* Sterilisatie tekent een overlevingscurve, dus calc.steril() laat de component opnieuw tekenen. */
  mountLazy('steril', '#ste-app', Steril, undefined, vm => vm.draw());

  /* Groeicurves vergelijken tekent een grafiek, dus calc.gcomp() laat de component opnieuw tekenen. */
  mountLazy('gcomp', '#gm-app', Gcomp, undefined, vm => vm.draw());

  mountLazy('viab', '#vb-app', Viab);

  mountLazy('seed', '#sd-app', Seed);

  mountLazy('mpn', '#mp-app', Mpn);

  mountLazy('inoc', '#io-app', Inoc);

  mountLazy('micro', '#mc-app', Micro);

  /* Teller: de stand zit in de component. calc.teller() deed vroeger een nieuwe render, en die
     haalde de markering van het laatst getelde vak weg; dat doet hij nog steeds. */
  mountLazy('teller', '#c-app', Teller, undefined, vm => { vm.flash = -1; });
  mountLazy('transf', '#tf-app', Transf);

  /* PCR-cyclus tekent het programma op een canvas, dus calc.pcrcyclus() laat de component opnieuw
     tekenen. De annealingtemperatuur staat op window.__pcrcVm.taAuto voor de knop in het
     PCR-programma (#pg-from). */
  mountLazy('pcrcyclus', '#y-app', Pcrcyclus, undefined, vm => vm.draw());

  /* DNA-kwantificatie, met de forensische qPCR-kwantificatie (fq-*) als vierde paneel. */
  mountLazy('dna', '#dna-app', Dna);

  /* Agarosegel & bandgrootte tekent de standaardcurve, dus calc.gel() laat de component opnieuw
     tekenen. LADDERS, LEX en GELR blijven globals in web/index.html (Gelplanner en Gelfoto). */
  mountLazy('gel', '#g-app', Gel, undefined, vm => vm.draw());

  /* qPCR-plaatindeling: de plaatontwerper (#qp2-pld) is een DOM-widget buiten de Vue-boom en meldt
     wijzigingen via window.__qpVm.onPlate(); calc.qplate() laat de tekening opnieuw maken. */
  /* S130: reflow() bouwt de hele plaatontwerper opnieuw; dat hoort bij openen, delen en ongedaan maken (calc.qplate()
     zonder event). Bij typen in de tool (het invoerevent) regenereert de component zelf al: 5 → 2 lay-outs per toets */
  mountLazy('qplate', '#qp-app', Qplate, undefined, (vm, e) => { if (!e || !e.type) vm.reflow(); });

  /* qPCR-analyse (ΔΔCt) tekent de staafgrafiek op een canvas, dus calc.qpcr() laat de component
     opnieuw tekenen. De Ct-tabel (qp-tbl) is een lk-etable die zelf op TBLDEF/ADDBTN staat. */
  mountLazy('qpcr', '#qpc-app', Qpcr, undefined, vm => vm.draw());
  /* Bloedalcohol tekent een curve; de component tekent zelf opnieuw na elke render. */
  mountLazy('widmark', '#wd-app', Widmark, undefined, vm => vm.draw());

  mountLazy('mix', '#mx-app', Mix);

  /* Entomologie tekent de opgebouwde graaddagen; de component tekent zelf opnieuw na elke render. */
  mountLazy('ento', '#ent-app', Ento, undefined, vm => vm.draw());

  /* Lichaamslengte tekent de intervallen per bot; de component tekent zelf opnieuw na elke render. */
  mountLazy('stature', '#sl-app', Stature, undefined, vm => vm.draw());

  /* Glasvergelijking tekent de metingen tegen het interval; de component tekent zelf opnieuw na elke render. */
  mountLazy('glass', '#gl-app', Glass, undefined, vm => vm.draw());
  mountLazy('strchk', '#sc-app', Strchk);

  /* Bloedvlekpatronen tekent op een canvas; calc.bpa() laat de component opnieuw tekenen */
  mountLazy('bpa', '#bp-app', Bpa, undefined, vm => vm.draw());

  mountLazy('pmi', '#pm-app', Pmi, undefined, vm => vm.draw());

  mountLazy('kin', '#kn-app', Kin);

  mountLazy('hwe', '#hw-app', Hwe);

  /* Forensische matchkans zet zelf TBLDEF['rm-tbl']: die tabel heeft een uitkomstkolom en is
     daarom geen lk-etable */
  mountLazy('rmp', '#rm-app', Rmp);

  mountLazy('ystr', '#ys-app', Ystr);
  /* Overlevingscurve tekent een curve, dus calc.km() laat de component opnieuw tekenen. */
  mountLazy('km', '#km-app', Km, undefined, vm => vm.draw());

  /* ROC-curve en Bland-Altman tekenen ook een grafiek, dus calc.roc() en calc.bland() laten de
     component opnieuw tekenen. */
  mountLazy('roc', '#ro-app', Roc, undefined, vm => vm.draw());

  mountLazy('bland', '#ba-app', Bland, undefined, vm => vm.draw());

  /* Westgard / Levey-Jennings tekent een kaart, dus calc.westgard() laat de component opnieuw tekenen. */
  mountLazy('westgard', '#wg-app', Westgard, undefined, vm => vm.draw());

  /* Methodevalidatie tekent de kalibratielijn, dus calc.mval() laat de component opnieuw tekenen. */
  mountLazy('mval', '#mv-app', Mval, undefined, vm => vm.draw());

  /* Meetonzekerheid tekent balken, dus calc.munc() laat de component opnieuw tekenen;
     Pipetkalibratie heeft geen tekening en rekent zelf al opnieuw. */
  mountLazy('munc', '#mu-app', Munc, undefined, vm => vm.draw());

  mountLazy('pipcal', '#pc-app', Pipcal);
  /* Pipetteerschema tekent op #pp-cv (en het buizenrek op #ppr-cv) met de bestaande tekenfuncties;
     calc.ppip() laat de component rekenen en tekenen, want de invoer-events van de pagina, het
     terugzetten van een sessie en het exporteren van de tekening roepen dat aan. */
  mountLazy('ppip', '#pp-app', Pipetteer, undefined, vm => vm.draw());

  /* PCR-programma tekent op #pg-cv met de bestaande tekenfuncties; calc.pprog() laat de component
     opnieuw tekenen. "Neem over uit PCR-cyclus" (#pg-from) leest window.__pcrcVm.taAuto van PCR-cyclus. */
  mountLazy('pprog', '#pg-app', PcrProgramma, undefined, vm => vm.draw());

  /* Verdunningsschema tekent op #pv-cv met de bestaande tekenfuncties; calc.pverd() laat de
     component opnieuw tekenen (de invoer-events van de pagina en het exporteren roepen dat aan). */
  mountLazy('pverd', '#pv-app', Verdunningsschema, undefined, vm => vm.draw());

  /* Kleuringsschema tekent op #stn-cv met de bestaande tekenfuncties; calc.stain() laat de
     component opnieuw tekenen (de invoer-events van de pagina en het exporteren roepen dat aan). */
  mountLazy('stain', '#stn-app', Kleuringsschema, undefined, vm => vm.draw());

  /* Experimentplanner tekent op #xp-cv met de bestaande tekenfuncties; calc.plan() laat de
     component opnieuw tekenen. "Wachtstappen als timers" (#xp-tim) en het agendabestand (#xp-ics)
     zitten in de component. */
  mountLazy('plan', '#xp-app', Planner, undefined, vm => vm.draw());

  /* Rapport / labjournaal: de bediening en de melding staan in de component; rpSection, rpDoc en
     rpPrint blijven globaal in tools/nt/62_report.js omdat ook "Afdrukken" bij elke tool ze
     aanroept. De component rekent zelf opnieuw. */
  mountTool('#rp-app', Rapport);
  calc.report = () => {};

  /* Centrifuge: de twee velden zijn elkaars uitkomst (rpm of × g, het laatst bewerkte veld telt);
     de component houdt dat zelf bij, dus calc.centrifuge() hoeft niets meer. */
  mountLazy('centrifuge', '#z-app', Centrifuge);

  /* Timers: de timers zelf (lijst, tikken, piepen, bewaren, addTimer, tmAct) blijven in
     web/index.html, want ze lopen door in andere tools en de Experimentplanner voegt er toe. De
     component tekent formulier en rooster en wordt via window.__tmVm.tick bijgewerkt. */
  mountTool('#tm-app', Timers);
  calc.timers = () => {};

  /* Plaatindeling: de bediening zit in de component; de gedeelde plaatontwerper (#w-pld) en de
     tekening (#w-cv) komen uit src/engines/plate.js en worden in mounted() gebouwd.
     calc.plaat() (= plateImg()) staat in src/engines/plate.js. */
  { const plateCalc = calc.plaat; lazyRun('plaat', () => mountTool('#w-app', Plaatindeling), (m, e) => plateCalc(e)); }
  /* Statistiek tekent bij de ANOVA staafjes, dus calc.stat() laat de component opnieuw tekenen;
     de rest van de uitkomst volgt uit de velden en rekent zichzelf opnieuw. */
  mountLazy('stat', '#st-app', Stat, undefined, vm => vm.draw());

  /* De Gelplanner tekent twee gels; calc.gplan() laat de component opnieuw tekenen en daarmee
     ook de verwachte gel, de receptkaart en de looptijd uit tools/nt/48_gplan.js. */
  mountLazy('gplan', '#gp-app', Gelplan, undefined, vm => vm.draw());
  /* De gelfoto-editor gaat in stukken om: de velden en de uitkomsten eerst (S225), de
     laanbewerking en de ladderlabels daarna (S226). Het beeldwerk (gfProc, gfRender, de
     detectie en het slepen) blijft in web/index.html, want dat rekent met canvassen en staat
     daar achter de validatiegevallen van de editor.

     Elke component zit op zijn eigen host binnen de panelen die de tool al had; de koppen van
     de panelen en de bronregel blijven gewone HTML. window.__gfRefresh laat de motor ze alle
     bijwerken: gf is geen reactief object, dus Vue ziet een verandering erin niet zelf. */
  window.__gfRefresh = gfRefresh;
  /* S127: de editor en zijn demo-gel (gfDemo, het grootste geheugenpiek bij het opstarten) pas
     bij het eerste openen, of als iets een gel in de editor laadt (gfLoadCanvas) */
  const gfCalc = calc.gelfoto;
  lazyRun('gelfoto', () => {
    mountTool('#gf-app-guide', GfGuide);
    mountTool('#gf-app-hist', GfHistory);
    mountTool('#gf-app-img', GfImage);
    mountTool('#gf-app-lib', GfLibrary);
    mountTool('#gf-app-dist', GfDist);
    mountTool('#gf-app-lanes', GfLanes);
    mountTool('#gf-app-annot', GfAnnot);
    mountTool('#gf-app-lad', GfLadder);
    mountTool('#gf-app-virt', GfVirtual);
    mountTool('#gf-app-dens', GfDens);
    mountTool('#gf-app-bands', GfBands);
    mountTool('#gf-app-marks', GfMarks);
    mountTool('#gf-app-res', GfResult);
    mountTool('#gf-app-fmt', GfFormat);
    mountTool('#gf-app-link', GfLink);
    gfDemo();
  }, (m, e) => gfCalc(e));
  /* calc.gelfoto blijft gfUpdate() in index.html: dat leest de velden en tekent opnieuw. */

  /* De app-schil (S263). De startpagina leest de navigatie, de fase, de favorieten en de werkstroom
     bij elke calc.start(): die roepen stageSet(), de sterren in de navigatie en het stoppen van een
     werkstroom al aan. Instellingen roept zelf applyUI() aan; calc.inst hoeft niets te doen. */
  /* S118: de projectknop in de bovenbalk met het paneel voor projecten en werkstromen */
  mountTool('#proj-host', Projects);
  const sp = mountTool('#bento', Start);
  calc.start = () => { if (sp && sp.vm) sp.vm.refresh(); };
  mountTool('#inst-app', Settings);
  calc.inst = () => {};

  /* Bench-modus (S48): geen tool maar een laag over de app; een tool opent hem met
     openBench({title, steps}), zie src/tools/Bench.vue. */
  const bn = mountTool('#bench-app', Bench);
  window.openBench = spec => { if (bn && bn.vm) bn.vm.open(spec); };
  window.benchPair = () => { if (bn && bn.vm) bn.vm.pairStart(); };
}
