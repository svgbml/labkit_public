"""
Labkit BML - validatie tegen gepubliceerde ruwe data.

Elke test vult een tool via de echte interface in met data uit een bron,
leest de uitkomst die Labkit toont en vergelijkt die met de gepubliceerde
(of onafhankelijk berekende) waarde. Schrijft tests/VALIDATIE.md.

Gebruik:  pip install playwright && python -m playwright install chromium
          python tests/validate.py
"""
import pathlib, sys, datetime
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
URL = (ROOT / 'web' / 'index.html').as_uri()

HELPERS = r"""
window.__set=(id,v)=>{ const el=document.getElementById(id); if(el.type==='checkbox'){ el.checked=!!v; } else el.value=String(v); el.dispatchEvent(new Event('input',{bubbles:true})); el.dispatchEvent(new Event('change',{bubbles:true})); };
window.__go=t=>{ location.hash=t; try{ lkEnsureTool(t); }catch(e){} };   /* hashchange komt pas later; een lui wachtende tool (S125/S126) moet er nu al zijn */
/* Leest het eerste getal uit getoonde tekst zoals Labkit het weergeeft: 24.409 (duizendtal), 8,006 g, 2,5 × 10^8 */
window.__n=t=>{ t=String(t).replace(/\u00a0/g,' ').replace(/\s+/g,' '); const m=t.match(/(-?\d{1,3}(?:\.\d{3})+(?:,\d+)?|-?\d+(?:,\d+)?)(?:\s*×\s*10\^(-?\d+))?/); if(!m) return NaN; let n=Number(m[1].replace(/\.(?=\d{3}(\D|$))/g,'').replace(',','.')); if(m[2]) n*=10**Number(m[2]); return n; };
window.__el=el=>{ if(!el) return ''; const c=el.cloneNode(true); c.querySelectorAll('small,span[style*=muted]').forEach(s=>s.remove()); c.querySelectorAll('sup').forEach(s=>s.replaceWith('^'+s.textContent.replace('−','-'))); return c.textContent; };
window.__big=sel=>__n(__el(document.querySelector(sel+' .big')));
/* De afweegcel bevat behalve de massa ook het balansadvies, waarin "mg" kan staan. De massa
   zelf staat in de <b>; kleine hoeveelheden laat de tool in mg zien, dus die worden omgerekend. */
/* het grote getal van pH bijstellen staat in mL of in µL; altijd als mL teruggeven */
window.__mlbig=()=>{ const t=__el(document.querySelector('#pa-out .big')); const n=__n(t);
  return /µL/.test(t)?n/1000:n; };
window.__mass=sel=>[...document.querySelectorAll(sel)].map(td=>{ const b=td.querySelector('b'); const t=__el(b||td); const n=__n(t); return /\bmg\b/.test(t)?n/1000:n; });
window.__cells=sel=>[...document.querySelectorAll(sel)].map(e=>__n(__el(e)));
window.__tbl=(id,rows,tool)=>{ const def=TBLDEF[id];
  /* een tabel die Vue rendert geeft een set() mee, net als bij tblRestore() in de app:
     innerHTML zou Vue bij de volgende render terugdraaien */
  if(def.set) def.set(rows); else document.querySelector("#"+id+" tbody").innerHTML=rows.map(def.row).join("");
  calc[tool](); };
window.__kv=(sel,label)=>{ const dt=[...document.querySelectorAll(sel+' dt')].find(d=>d.textContent.trim().startsWith(label)); return dt?__n(__el(dt.nextElementSibling)):NaN; };
"""

CASES = []
def case(tool, name, source):
    def deco(fn):
        CASES.append((tool, name, source, fn)); return fn
    return deco

# ---------------- Oplossingen ----------------
@case('Verdunning', '50X TAE naar 500 mL 1X', 'C₁V₁ = C₂V₂; 50X-stock volgens Bio-Rad Bulletin 6205')
def _(pg):
    pg.evaluate("__go('verdunning');__set('d-c1u','X');__set('d-c2u','X');__set('d-c1','50');__set('d-c2','1');__set('d-v1','');__set('d-v2u','mL');__set('d-v1u','mL');__set('d-v2','500')")
    return [('stock (mL)', pg.evaluate("__big('#d-out')"), 10.0, 0.001)]

@case('Oplossing & buffer', 'PBS 1X, 1 L', 'Cold Spring Harbor Protocols, PBS (8 g NaCl, 0,2 g KCl, 1,44 g Na₂HPO₄, 0,24 g KH₂PO₄)')
def _(pg):
    pg.evaluate("__go('oplossing');__set('o-v','1');__set('o-vu','L');__set('o-preset','pbs')")
    vals = pg.evaluate("__mass('#o-tbl tbody tr [data-k=out]')")
    return [('NaCl (g)', vals[0], 8.0, 0.01), ('KCl (g)', vals[1], 0.2, 0.02), ('Na₂HPO₄ (g)', vals[2], 1.44, 0.02), ('KH₂PO₄ (g)', vals[3], 0.24, 0.03)]

@case('Rapport / protocol', 'Materiaallijst van PBS 1X, 1 L', 'Cold Spring Harbor Protocols, PBS (8 g NaCl, 0,2 g KCl, 1,44 g Na₂HPO₄, 0,24 g KH₂PO₄): de materiaallijst neemt de massa uit Oplossing & buffer over')
def _(pg):
    pg.evaluate("__go('oplossing');__set('o-v','1');__set('o-vu','L');__set('o-preset','pbs')")
    v = pg.evaluate("matList('oplossing').map(r=>/\\bmg\\b/.test(r[1])?__n(r[1])/1000:__n(r[1]))")
    ok = pg.evaluate("qrSvg('https://example.org/x', 100).startsWith('<svg')")
    d = pg.evaluate("(()=>{ const h=rpDoc(['oplossing'], true, true, 't', '', {mat:true, qr:true}); return h.includes('Materiaallijst') && h.includes('<svg'); })()")
    return [('NaCl (g)', v[0], 8.0, 0.01), ('KCl (g)', v[1], 0.2, 0.02), ('Na₂HPO₄ (g)', v[2], 1.44, 0.02), ('KH₂PO₄ (g)', v[3], 0.24, 0.03),
            ('qrSvg geeft svg', 1.0 if ok else 0.0, 1.0, 0), ('protocol bevat lijst en QR', 1.0 if d else 0.0, 1.0, 0)]

@case('Oplossing & buffer', 'TBE 10X, 1 L', 'Bio-Rad Bulletin 6205 (108 g Tris, 55 g boorzuur per liter)')
def _(pg):
    pg.evaluate("__go('oplossing');__set('o-v','1');__set('o-vu','L');__set('o-preset','tbe10')")
    vals = pg.evaluate("__cells('#o-tbl tbody tr [data-k=out]')")
    return [('Tris (g)', vals[0], 108, 0.01), ('boorzuur (g)', vals[1], 55, 0.01)]

@case('Oplossing & buffer', 'TAE 50X, 1 L', 'Sambrook & Russell, Molecular Cloning (3e druk), Appendix 1: 242 g Tris-base en 18,6 g EDTA-Na₂·2H₂O (= 50 mM) per liter 50x TAE')
def _(pg):
    pg.evaluate("__go('oplossing');__set('o-v','1');__set('o-vu','L');__set('o-preset','tae50')")
    vals = pg.evaluate("__cells('#o-tbl tbody tr [data-k=out]')")
    return [('Tris (g)', vals[0], 242.28, 0.01), ('EDTA-Na₂·2H₂O (g)', vals[1], 18.61, 0.01)]

@case('Oplossing & buffer', 'Tris-glycine-SDS 10X, 1 L', 'Laemmli, Nature 227:680-685 (1970), 10x voorraad: 30,3 g Tris, 144 g glycine en 10 g SDS per liter')
def _(pg):
    pg.evaluate("__go('oplossing');__set('o-v','1');__set('o-vu','L');__set('o-preset','laemmli10')")
    vals = pg.evaluate("__cells('#o-tbl tbody tr [data-k=out]')")
    return [('Tris (g)', vals[0], 30.3, 0.01), ('glycine (g)', vals[1], 144.1, 0.01), ('SDS (g)', vals[2], 10, 0.01)]

@case('Oplossing & buffer', 'SOC-medium, 1 L', 'Hanahan, J Mol Biol 166:557-580 (1983): 20 g trypton, 5 g gistextract, 0,58 g NaCl (10 mM), 3,6 g glucose (20 mM) per liter')
def _(pg):
    pg.evaluate("__go('oplossing');__set('o-v','1');__set('o-vu','L');__set('o-preset','soc')")
    vals = pg.evaluate("__mass('#o-tbl tbody tr [data-k=out]')")
    return [('trypton (g)', vals[0], 20, 0.001), ('gistextract (g)', vals[1], 5, 0.001),
            ('NaCl (g)', vals[2], 0.5844, 0.01), ('glucose (g)', vals[6], 3.603, 0.01)]

# ---------------- Assays ----------------
@case('Standaardcurve', 'Bradford, kwadratisch', 'Thermo Fisher NanoDrop One Bradford-protocol (BSA 0–1500 µg/mL); referentie: NumPy polyfit')
def _(pg):
    pg.evaluate("__go('curve');__set('s-preset','bradford')")
    v = pg.evaluate("__cells('#s-unk tbody tr [data-x]')[0]")
    return [('Lysaat A in meetbuis (µg/mL)', v, 468.21, 0.01)]

@case('Standaardcurve', 'ELISA, 4PL', 'Kim e.a., Biol Proced Online 2018 (A = −0,00767; B = 0,942; C = 710; D = 4,17)')
def _(pg):
    pg.evaluate("""__go('curve');__set('s-preset','leeg');__set('s-model','4pl');__set('s-blank',false);
      const xs=[0,10,50,150,500,1000], f=x=>4.17+(-0.00767-4.17)/(1+Math.pow(x/710,0.942));
      __tbl('s-std',xs.map(x=>[x,Number(f(x).toFixed(5))]),'curve');
      __tbl('s-unk',[['test',Number(f(300).toFixed(5)),'','',1]],'curve');""")
    v = pg.evaluate("__cells('#s-unk tbody tr [data-x]')[0]")
    return [('terugberekend (IU/L)', v, 300, 0.01)]

@case('Standaardcurve', 'Verdunningsadvies boven bereik', 'Verdunningsreeks 1-2-5 (ISO 3, Renard R3); Thermo Pierce BCA-protocol: monsters boven de hoogste standaard verdunnen en opnieuw meten. Rekenvoorbeeld: A = 0,1·c, standaarden 0–40, monster A = 1,2 → c = 120, doel = 20 (midden) → factor 6 → afgerond 10')
def _(pg):
    pg.evaluate("""__go('curve');__set('s-preset','leeg');__set('s-model','lin');__set('s-blank',false);
      __tbl('s-std',[[0,0],[10,0.1],[20,0.2],[40,0.4]],'curve');
      __tbl('s-unk',[['test',1.2,'','',1]],'curve');""")
    v = pg.evaluate("__n(__el(document.querySelector('#s-adv')))")
    return [('extra verdunning (×)', v, 10, 0.001)]

@case('Standaardcurve', 'Modelvergelijking (AICc) en een punt uitsluiten', 'AICc = n·ln(SSR/n) + 2k + 2k(k+1)/(n−k−1) (Burnham en Anderson, Model Selection and Multimodel Inference, 2002, vgl. 2.14), SSR van een kleinste-kwadratenfit, onafhankelijk nagerekend met numpy.polyfit. Data: y = 0,05 + 0,002·x − 1,2·10⁻⁶·x² met vaste ruis, in duplo; kwadratisch hoort de laagste AICc te krijgen. Daarna krijgt 300 µg/mL één verkeerd replicaat (+0,15); dat wordt als uitschieter gemeld, en na aanklikken in de residuplot is R² gelijk aan die van numpy zonder dat punt')
def _(pg):
    import numpy as np
    xs = [0, 100, 200, 300, 400, 500, 600]; eps = [[0.004, -0.003], [-0.002, 0.005], [0.003, -0.004], [-0.005, 0.002], [0.004, 0.001], [-0.003, 0.003], [0.002, -0.004]]
    f = lambda x: 0.05 + 0.002 * x - 1.2e-6 * x * x
    rows = [[x, round(f(x) + e[0], 4), round(f(x) + e[1], 4)] for x, e in zip(xs, eps)]
    X = np.array([r[0] for r in rows for _ in (1, 2)], float); Y = np.array([v for r in rows for v in r[1:]], float)
    def aicc(deg, X, Y):
        k = deg + 1; n = len(X); ssr = float(np.sum((Y - np.polyval(np.polyfit(X, Y, deg), X)) ** 2)); return n * np.log(ssr / n) + 2 * k + 2 * k * (k + 1) / (n - k - 1)
    js = "__go('curve');__set('s-preset','leeg');__set('s-model','lin');__set('s-blank',false);__tbl('s-std'," + str(rows) + ",'curve');"
    pg.evaluate(js); pg.wait_for_timeout(200)
    t = pg.evaluate("[...document.querySelectorAll('#s-aic tbody tr')].map(r=>[r.cells[0].textContent,__n(r.cells[2].textContent)])")
    lin = [v for n, v in t if n.startswith('Lineair y')][0]; quad = [v for n, v in t if n.startswith('Kwadratisch')][0]
    best = pg.evaluate("[...document.querySelectorAll('#s-aic tbody tr')].find(r=>r.querySelector('.chip'))?.cells[0].textContent||''")
    pg.evaluate("document.getElementById('s-aicuse').click()"); pg.wait_for_timeout(200)
    model = pg.evaluate("document.getElementById('s-model').value")
    bad = [r[:] for r in rows]; bad[3][1] = round(bad[3][1] + 0.15, 4)
    pg.evaluate("__tbl('s-std'," + str(bad) + ",'curve')"); pg.wait_for_timeout(200)
    flagged = pg.evaluate("!!document.getElementById('s-resout')")
    pt = pg.evaluate("""(()=>{ const vm=window.__curveVm, cv=document.getElementById('s-rcv'), r=cv.getBoundingClientRect(), sc=(cv.width/(window.devicePixelRatio||1))/cv.clientWidth;
      const p=vm._rp.find(q=>q.key==='3:0'); return [r.left+p.x/sc, r.top+p.y/sc]; })()""")
    pg.evaluate("([x,y])=>document.getElementById('s-rcv').dispatchEvent(new MouseEvent('click',{clientX:x,clientY:y,bubbles:true}))", pt); pg.wait_for_timeout(200)
    r2 = pg.evaluate("__n(document.querySelector('#s-res .kv').textContent.split('R²')[1])")
    X2 = np.delete(X, 6); Y2 = np.delete(np.array([v for r in bad for v in r[1:]], float), 6)
    yh = np.polyval(np.polyfit(X2, Y2, 2), X2); r2ref = 1 - np.sum((Y2 - yh) ** 2) / np.sum((Y2 - Y2.mean()) ** 2)
    pg.evaluate("document.getElementById('s-exclr')&&document.getElementById('s-exclr').click()")
    return [('AICc lineair', lin, round(aicc(1, X, Y), 1), 0.005), ('AICc kwadratisch', quad, round(aicc(2, X, Y), 1), 0.005),
            ('beste = kwadratisch', 1 if best.startswith('Kwadratisch') else 0, 1, 0), ('knop zet het model', 1 if model == 'quad' else 0, 1, 0),
            ('uitschieter gemeld', 1 if flagged else 0, 1, 0), ('R² na uitsluiten', r2, round(float(r2ref), 4), 0.0002)]

@case('Enzymkinetiek', 'Puromycin (behandeld)', 'Treloar 1974 via R-dataset Puromycin (Bates & Watts 1988); referentie: SciPy curve_fit')
def _(pg):
    pg.evaluate("""__go('enzym');__set('k-su','mM');__set('k-vu','µmol/min');
      const S=[0.02,0.02,0.06,0.06,0.11,0.11,0.22,0.22,0.56,0.56,1.1,1.1], v=[76,47,97,107,123,139,159,152,191,201,207,200];
      __tbl('k-tbl',S.map((s,i)=>[s,v[i],'']),'enzym');""")
    vm = pg.evaluate("__cells('#k-res tr.hl td:nth-child(2)')[0]")
    km = pg.evaluate("__cells('#k-res tr.hl td:nth-child(3)')[0]")
    return [('Vmax', vm, 212.684, 0.005), ('Km (mM)', km, 0.064121, 0.01)]

@case('Enzymkinetiek', 'LDH-activiteit uit ΔA/min', 'Sigma-Aldrich, Enzymatic Assay of L-Lactic Dehydrogenase (3 mL totaal, 0,1 mL enzym, ε 6,22)')
def _(pg):
    pg.evaluate("__go('enzym');__set('e-dat','0,085');__set('e-dab','0,005');__set('e-eps','6,22');__set('e-l','1');__set('e-vt','3');__set('e-ve','0,1');__set('e-df','1')")
    return [('U/mL', pg.evaluate("__big('#e-out')"), 0.08*3/(6.22*0.1), 0.01)]

# ---------------- Microbiologie ----------------
@case('Verdunningsreeks & KVE', 'FDA BAM-voorbeeld', 'FDA BAM hoofdstuk 3: 1:100 → 232, 244; 1:1000 → 33, 28; N = 24.409')
def _(pg):
    pg.evaluate("""__go('reeks');__set('r-f','10');__set('r-n','3');__set('r-pv','1');__set('r-range','25-250');
      reeksCounts={1:['',''],2:['232','244'],3:['33','28']}; buildReeks(); calc.reeks();""")
    return [('KVE/mL', pg.evaluate("__big('#r-out')"), 24409, 0.005)]

@case('Verdunningsreeks & KVE', 'Kolonies tellen uit een foto', 'Synthetische testfoto\'s met bekend aantal (tests/fixtures/make_colonies.py, vaste seed): petrischaal met wand, reflectie, verloop, ruis en onscherpte; 40 donkere kolonies op lichte agar en 150 lichte op donkere agar (12 raakparen); tolerantie 10%')
def _(pg):
    out = []
    for f, n, tube in (('colonies_light.png', 40, 2), ('colonies_dark.png', 150, 3)):
        # eerst dicht en wachten tot de knop weg is: anders klikt de tweede ronde op de uitkomst van de eerste foto
        pg.evaluate("__go('reeks');document.querySelector('#t-reeks details').open=false"); pg.wait_for_selector('#r-pfill', state='detached')
        pg.evaluate("__set('r-f','10');__set('r-n','3');reeksCounts={};buildReeks();document.querySelector('#t-reeks details').open=true"); pg.wait_for_selector('#r-photo', state='attached')
        prev = pg.evaluate("(document.querySelector('#t-reeks details .kv')||{}).innerText||''")
        pg.set_input_files('#r-photo', str(ROOT / 'tests' / 'fixtures' / f))
        # wachten tot deze foto geteld is (het totaal verandert en de knop staat er), niet op de knop van de vorige
        pg.wait_for_function("p=>{ const k=document.querySelector('#t-reeks details .kv'); return k&&k.innerText!==p&&document.getElementById('r-pfill'); }", arg=prev)
        pg.evaluate("__set('r-thr','6');__set('r-pbuis','%d');__set('r-pplaat','1');document.getElementById('r-pfill').click()" % tube); pg.wait_for_timeout(100)
        out.append((f + ' kolonies', pg.evaluate("__n(document.querySelector('#r-tbl tr[data-i=\"%d\"] input[data-p=\"1\"]').value)" % tube), n, 0.1))
    pg.evaluate("reeksCounts={};buildReeks();document.querySelector('#t-reeks details').open=false")
    return out

@case('Groeicurve', 'Kiemgetallen E. coli', 'Microbial growth study material (KVV): log KVE 6,0–8,7 over 2–6 h, generatietijd ≈ 26 min; regressie: 26,96 min')
def _(pg):
    pg.evaluate("""__go('groei');__set('g2-tu','h');__set('g2-type','kve');__set('g2-win','man');__set('g2-from','1');__set('g2-to','5');
      const t=[2,3,4,5,6], l=[6.0,6.7,7.3,8.0,8.7];
      __tbl('gc-tbl',t.map((x,i)=>[x,Number((10**l[i]).toPrecision(6))]),'groei');""")
    return [('verdubbelingstijd (min)', pg.evaluate("__big('#gc-res')"), 26.96, 0.01)]

@case('Groeicurve', 'OD₆₀₀, twee punten in log-fase', 'Science Insights rekenvoorbeeld: OD 0,05 → 0,8 in 2 h, µ = 1,39 h⁻¹, t_d = 30 min')
def _(pg):
    pg.evaluate("""__go('groei');__set('g2-tu','h');__set('g2-type','od');__set('g2-blank','0');__set('g2-win','man');__set('g2-from','1');__set('g2-to','3');
      __tbl('gc-tbl',[[1,0.05],[2,0.2],[3,0.8]],'groei');""")
    return [('verdubbelingstijd (min)', pg.evaluate("__big('#gc-res')"), 30.0, 0.005), ('µ (h⁻¹)', pg.evaluate("__kv('#gc-res','Specifieke')"), 1.386, 0.005)]

@case('Groeicurve', 'Voorspelling doel-OD', 'Exponentiële groei y = y₀·e^(µt), dus t = t₀ + ln(y_doel/y₀)/µ (Madigan e.a., Brock Biology of Microorganisms, 16e ed., hfst. 5): OD 0,05 → 0,2 in 2 h (t_d = 1 h), doel 0,6 → t = 2 + log₂ 3 = 3,585 h')
def _(pg):
    pg.evaluate("""__go('groei');__set('g2-tu','h');__set('g2-type','od');__set('g2-blank','0');__set('g2-win','man');__set('g2-from','1');__set('g2-to','3');__set('g2-target','0.6');
      __tbl('gc-tbl',[[0,0.05],[1,0.1],[2,0.2]],'groei');""")
    return [('doel bereikt (h)', pg.evaluate("__kv('#gc-res','Doelwaarde bereikt')"), 3.585, 0.005)]

@case('Telkamer', 'Tellen uit een foto (trypaanblauw)', 'Testfoto\'s met bekend aantal (tests/fixtures/make_cells.py, vaste seed): levende cellen met heldere kern en donkere rand, dode egaal blauw, met kamerlijnen (ook driedubbel), verloop, ruis en onscherpte. 45 levend/12 dood en 80/30 (dichter, kleiner); tolerantie 10%')
def _(pg):
    out = []
    for f, live, dead in (('cells_trypan.png', 45, 12), ('cells_dense.png', 80, 30)):
        pg.evaluate("__go('telkamer');__set('k-live','');__set('k-dead','');document.querySelector('#t-telkamer details').open=true"); pg.wait_for_selector('#k-photo', state='attached')
        pg.set_input_files('#k-photo', str(ROOT / 'tests' / 'fixtures' / f))
        pg.wait_for_selector('#k-pfill'); pg.evaluate("document.getElementById('k-pfill').click()"); pg.wait_for_timeout(100)
        out += [(f + ' levend', pg.evaluate("__n(document.getElementById('k-live').value)"), live, 0.1),
                (f + ' dood', pg.evaluate("__n(document.getElementById('k-dead').value)"), dead, 0.1)]
    pg.evaluate("__go('telkamer');__set('k-live','52 47 55 49');__set('k-dead','4 6 3 5')")
    return out

@case('Telkamer', 'Neubauer, erytrocyten', 'ProSciTech: 528 cellen in 5 groepsvakken (0,2 mm²), 1:200 → 5,28 × 10⁶/µL')
def _(pg):
    pg.evaluate("__go('telkamer');__set('k-ch','0.1n');kSq();__set('k-sq','0.04');__set('k-live','105,106,105,106,106');__set('k-dead','');__set('k-df','200')")
    return [('cellen/mL', pg.evaluate("__big('#k-out')"), 5.28e9, 0.005)]

@case('Telkamer', 'Neubauer, leukocyten', 'ProSciTech: 156 cellen in 4 grote vakken, 1:20 → 7800/µL')
def _(pg):
    pg.evaluate("__go('telkamer');__set('k-ch','0.1n');kSq();__set('k-sq','1');__set('k-live','39 39 39 39');__set('k-dead','');__set('k-df','20')")
    return [('cellen/mL', pg.evaluate("__big('#k-out')"), 7.8e6, 0.005)]

@case('Telkamer', 'Per vak invullen (raster)', 'Zelfde ProSciTech-telling als hierboven, maar ingevuld in de vakken 1–5 van het raster: 528 cellen in 5 groepsvakken, 1:200 → 5,28 × 10⁶/µL')
def _(pg):
    pg.evaluate("__go('telkamer');__set('k-ch','0.1n');kSq();__set('k-sq','0.04');__set('k-live','');__set('k-dead','');__set('k-df','200')")
    pg.wait_for_selector('#k-l5', state='attached')
    for i, v in enumerate((105, 106, 105, 106, 106), 1):
        pg.evaluate(f"(()=>{{const e=document.getElementById('k-l{i}');e.value='{v}';e.dispatchEvent(new Event('change'))}})()"); pg.wait_for_timeout(30)
    out = [('cellen/mL', pg.evaluate("__big('#k-out')"), 5.28e9, 0.005),
           ('vakken geteld', pg.evaluate("__n(document.getElementById('k-live').value.split(' ').length)"), 5, 0)]
    pg.evaluate("__go('telkamer');__set('k-ch','0.1');kSq();__set('k-sq','1');__set('k-live','52 47 55 49');__set('k-dead','4 6 3 5');__set('k-df','2')")
    return out

# ---------------- DNA ----------------
@case('DNA-kwantificatie', 'A₂₆₀ → concentratie', 'Pearson rekenvoorbeeld: A₂₆₀ 0,85 bij 1:10, dsDNA → 425 ng/µL')
def _(pg):
    pg.evaluate("__go('dna');__set('n-a260','0,85');__set('n-a320','');__set('n-type','50');__set('n-df','10');__set('n-pl','1')")
    return [('ng/µL', pg.evaluate("__big('#n-out')"), 425, 0.001)]

@case('DNA-kwantificatie', 'ng/µL → nM', 'Pearson rekenvoorbeeld: 50 ng/µL, 1000 bp → 75,8 nM')
def _(pg):
    pg.evaluate("__go('dna');__set('p-ng','50');__set('p-bp','1000');__set('p-t','660');__set('p-vol','1')")
    return [('nM', pg.evaluate("__kv('#p-out','Concentratie')"), 75.8, 0.002)]

@case('DNA-kwantificatie', 'NanoDrop-export inlezen (2000 en One)', 'Thermo Scientific NanoDrop 2000/2000c User Manual en NanoDrop One User Guide: de export staat op 10 mm, dsDNA 50 ng/µL per A₂₆₀; testbestanden tests/fixtures/nanodrop/ met de concentraties 85,0 / 22,6 / 156,0 ng/µL die het apparaat zelf meldt; 260/280 = 1,85 en 260/230 = 2,10 voor S1')
def _(pg):
    out = []
    for f in ('nd2000.tsv', 'one.csv'):
        pg.evaluate("__go('dna');__set('n-type','50');__set('n-a320','');__set('n-df','10');__set('n-tc','')"); pg.wait_for_timeout(100)
        pg.evaluate("__set('n-mode','multi')"); pg.wait_for_timeout(100)
        pg.set_input_files('#nb-ndf', str(ROOT / 'tests' / 'fixtures' / 'nanodrop' / f)); pg.wait_for_timeout(300)
        c = pg.evaluate("[...document.querySelectorAll('#nb-out tbody tr')].map(tr=>[...tr.cells].slice(1,4).map(td=>__n(__el(td))))")
        out += [(f + ' S1 ng/µL', c[0][0], 85.0, 0.002), (f + ' S2 ng/µL', c[1][0], 22.6, 0.002), (f + ' S3 ng/µL', c[2][0], 156.0, 0.002),
                (f + ' S1 260/280', c[0][1], 1.85, 0.003), (f + ' S1 260/230', c[0][2], 2.10, 0.003)]
    pg.evaluate("__set('n-mode','one');__set('n-df','10')"); pg.wait_for_timeout(100)
    return out

@case('PCR-mastermix', 'NEB Taq, 25 en 50 µL', 'NEB-protocol M0273: 2,5 / 0,5 / 0,5 / 0,5 / 0,125 µL per 25 µL; Taq 0,25 µL per 50 µL')
def _(pg):
    pg.evaluate("__go('pcr');__set('q-preset','taq');__set('q-v','25')")
    v = pg.evaluate("__cells('#q-tbl tbody tr [data-k=pr]')")
    pg.evaluate("__set('q-v','50')")
    t50 = pg.evaluate("__cells('#q-tbl tbody tr [data-k=pr]').pop()")
    return [('buffer (µL)', v[0], 2.5, 0.001), ('dNTP (µL)', v[1], 0.5, 0.001), ('primer F (µL)', v[2], 0.5, 0.001), ('Taq 25 µL (µL)', v[4], 0.125, 0.001), ('Taq 50 µL (µL)', t50, 0.25, 0.001)]

@case('PCR-cyclus', 'Primer-Tm (nearest-neighbor)', 'Biopython Tm_NN (SantaLucia 1998, 50 mM Na⁺, 1,5 mM Mg²⁺, 0,8 mM dNTP, 0,2 µM primer)')
def _(pg):
    pg.evaluate("__go('pcrcyclus');__set('y-f','AGCTGACCTGAAGGCTCTGAAG');__set('y-r','TCGTCGTACTTGACCAGGCTAT');__set('y-na','50');__set('y-mg','1,5');__set('y-dntp','0,8');__set('y-pc','0,2')")
    tms = pg.evaluate("__cells('#y-out tbody tr td:nth-child(4)')")
    return [('Tm forward (°C)', tms[0], 65.22, 0.002), ('Tm reverse (°C)', tms[1], 64.15, 0.002)]

@case('Primers oplossen', 'Primerkaart: zelfdimeer-ΔG van een GAATTC-3′-eind', 'SantaLucia 1998, ΔG°37-tabel: GAATTC/GAATTC = 2 × 0,98 (GC-eind) − 1,30 − 1,00 − 0,88 − 1,00 − 1,30 + 0,43 (symmetrie) = −3,09 kcal/mol')
def _(pg):
    pg.evaluate("__go('oligo');__set('ol-seq','test\tTTTTTTTTGAATTC')")
    g = pg.evaluate("__cells('#ol-cardout tbody tr td:nth-child(5)')")
    return [('zelfdimeer ΔG (kcal/mol)', g[0], -3.09, 0.03)]

@case('Primers oplossen', 'Primerpaar: kruisdimeer CGTTGA/TCAACG', 'SantaLucia 1998, uitgewerkt voorbeeld: 5′-CGTTGA-3′ met zijn complement, ΔG°37 = −5,35 kcal/mol')
def _(pg):
    pg.evaluate("__go('oligo');__set('ol-seq','a\tCGTTGA\\nb\tTCAACG')")
    pg.wait_for_selector('#ol-pf')  # de keuzelijsten rendert Vue pas bij twee primers
    pg.evaluate("__set('ol-pf','0');__set('ol-pr','1')")
    return [('kruisdimeer ΔG (kcal/mol)', pg.evaluate("__kv('#ol-pair','Kruisdimeer')"), -5.35, 0.02)]

def _tpl():
    """Vast pseudowillekeurig template van 1500 bp met de forward op 100 en de reverse-site op 700."""
    import random
    rnd = random.Random(44); t = ''.join(rnd.choice('ACGT') for _ in range(1500))
    f, r = 'AGCTGACCTGAAGGCTCTGAAG', 'TCGTCGTACTTGACCAGGCTAT'
    rc = r[::-1].translate(str.maketrans('ACGT', 'TGCA'))
    t = t[:100] + f + t[122:700] + rc + t[722:]
    return t, f, r, rc

@case('PCR-cyclus', 'In-silico PCR: productgrootte, lineair en circulair', 'Onafhankelijk berekend: productgrootte = einde reverse-site − begin forward-site (Python str.find op hetzelfde template); circulair met het nulpunt midden in het product')
def _(pg):
    t, f, r, rc = _tpl()
    exp = t.find(rc) + len(rc) - t.find(f)
    rot = t[400:] + t[:400]  # het nulpunt ligt nu tussen de twee primers
    pg.evaluate("([f,r,t])=>{__go('pcrcyclus');__set('y-f',f);__set('y-r',r);__set('y-circ',false);__set('y-tpl',t)}", [f, r, t])
    lin = pg.evaluate("__big('#y-pcr')")
    pg.evaluate("t=>{__set('y-circ',true);__set('y-tpl',t)}", rot)
    circ = pg.evaluate("__big('#y-pcr')")
    return [('product lineair (bp)', lin, exp, 0), ('product circulair over het nulpunt (bp)', circ, exp, 0)]

@case('PCR-cyclus', 'qPCR-efficiëntie uit helling', 'Pearson qPCR-efficiëntie: helling −3,80 → 83,3%; helling −3,3 → 100,9%')
def _(pg):
    pg.evaluate("__go('pcrcyclus');__set('y-q0','1e6');__set('y-qf','10');__set('y-cq','15 18,8 22,6')")
    e1 = pg.evaluate("__cells('#y-amp .big').pop()")
    pg.evaluate("__set('y-cq','18,2 21,5 24,8')")
    e2 = pg.evaluate("__cells('#y-amp .big').pop()")
    return [('efficiëntie bij −3,80 (%)', e1, 83.3, 0.002), ('efficiëntie bij −3,3 (%)', e2, 100.9, 0.002)]

@case('PCR-cyclus', 'Amplificatie', 'KVV-studiemateriaal: 10⁵ × 2¹² = 4,1 × 10⁸')
def _(pg):
    pg.evaluate("__go('pcrcyclus');__set('y-n0','1e5');__set('y-eff','100');__set('y-cyc','12')")
    return [('kopieën', pg.evaluate("__big('#y-amp')"), 4.096e8, 0.002)]

@case('qPCR-analyse', 'ΔΔCt (Livak)', 'CASRAI rekenvoorbeeld: controle 24,0/20,0, behandeld 21,5/20,2 → 6,5×')
def _(pg):
    pg.evaluate("""__go('qpcr');__set('qp-et','100');__set('qp-er','100');__set('qp-m','livak');
      __tbl('qp-tbl',[['Controle',24.0,20.0],['Behandeld',21.5,20.2]],'qpcr'); __set('qp-cal','Controle');""")
    return [('fold change', pg.evaluate("__big('#qp-res')"), 6.498, 0.002)]

@case('qPCR-analyse', 'Pfaffl (efficiëntie-gecorrigeerd)', 'CASRAI rekenvoorbeeld: E doel 1,92, E ref 1,98 → ≈ 5,9×')
def _(pg):
    pg.evaluate("__go('qpcr');__set('qp-et','92');__set('qp-er','98');__set('qp-m','pfaffl')")
    return [('ratio', pg.evaluate("__big('#qp-res')"), 5.856, 0.002)]

@case('qPCR-analyse', 'Efficiëntie uit standaardcurve', 'Pearson qPCR-efficiëntie (als bij PCR-cyclus): helling −3,3 → 100,9%; doelgen Ct 15,0 / 18,3 / 21,6 / 24,9 bij 10⁵…10² kopieën')
def _(pg):
    pg.evaluate("__go('qpcr');__set('qp-sc','100000 15\\n10000 18,3\\n1000 21,6\\n100 24,9')")
    return [('efficiëntie bij −3,3 (%)', pg.evaluate("__big('#qp-sc-res')"), 100.9, 0.002)]

@case('qPCR-analyse', 't-toets van Welch op ΔCt', 'Yuan e.a., BMC Bioinformatics 7:85 (2006): toets op ΔCt-waarden; p onafhankelijk berekend met scipy.stats.ttest_ind(equal_var=False)')
def _(pg):
    from scipy import stats
    C = [(24.1, 20.0), (23.8, 19.9), (24.4, 20.3)]; B = [(21.6, 20.1), (21.2, 20.3), (21.9, 20.0)]
    pg.evaluate("__go('qpcr');__set('qp-et','100');__set('qp-er','100');__set('qp-m','livak');"
      "__tbl('qp-tbl',[" + ','.join(f"['Controle',{t},{r}]" for t, r in C) + ',' + ','.join(f"['Behandeld',{t},{r}]" for t, r in B) + "],'qpcr');__set('qp-cal','Controle');")
    p = pg.evaluate("(()=>{ const r=[...document.querySelectorAll('#qp-res tr')].find(r=>r.cells[0]&&r.cells[0].textContent.trim()==='Behandeld'); return parseFloat(r.cells[r.cells.length-1].textContent.replace(',','.')); })()")
    ref = stats.ttest_ind([t - r for t, r in B], [t - r for t, r in C], equal_var=False).pvalue
    return [('p (Welch, ΔCt)', p, ref, 0.02)]

@case('Ligatie', 'NEB 3:1', 'NEB FAQ: 50 ng 5 kb-vector, 1 kb-insert, 3:1 → 30 ng insert')
def _(pg):
    pg.evaluate("__go('ligatie');__set('l-vng','50');__set('l-vbp','5000');__set('l-ibp','1000');__set('l-r','3')")
    return [('insert (ng)', pg.evaluate("__big('#l-out')"), 30, 0.001)]

@case('Agarosegel', '1% gel', 'miniPCR: 1 g agarose in 100 mL = 1%')
def _(pg):
    pg.evaluate("__go('gel');__set('g-pct','1');__set('g-vol','100')")
    return [('agarose (g)', pg.evaluate("__big('#g-out')"), 1.0, 0.001)]

@case('Gelfoto-editor', 'Densitometrie demo-gel', 'Rekentest: banden getekend met bekende sterkte (0,85 / 0,70 / 0,90 / 0,50)')
def _(pg):
    pg.evaluate("__go('gelfoto');gfDemo();gf.marks=[];gfMarksTable();document.getElementById('gf-measall').click();")
    r = pg.evaluate("""(()=>{ const m=gf.marks.filter(x=>Math.round(x.bp)>600&&Math.round(x.bp)<700); const by=i=>m.find(x=>Math.abs(x.x-gf.lanes[i].x)<5); const ref=by(3).int; return [by(1).int/ref, by(2).int/ref, by(5).int/ref, by(1).bp]; })()""")
    return [('lane 1 / lane 3', r[0], 0.85/0.9, 0.05), ('lane 2 / lane 3', r[1], 0.7/0.9, 0.05), ('lane 5 / lane 3', r[2], 0.5/0.9, 0.05), ('bandgrootte (bp)', r[3], 650, 0.02)]

@case('Gelfoto-editor', 'Demo-gel: lanen en ladder', 'Rekentest: getekende gel met 9 lanen op 77,5 px afstand (lanemidden moet binnen 5 px liggen), 100 bp-ladder, banden van 650, 350 en 58 bp')
def _(pg):
    pg.evaluate("__go('gelfoto');$('#gf-n').value='';gfDemo();")
    lanes = pg.evaluate("gf.lanes.map(l=>l.x)")
    exp = [70 + i * 77.5 for i in range(9)]
    dev = max(abs(a - b) for a, b in zip(lanes, exp)) if len(lanes) == 9 else 999
    pg.evaluate("gf.marks=[];document.getElementById('gf-measall').click();")
    bp = pg.evaluate("gf.marks.map(m=>m.bp)")
    b650 = [v for v in bp if 500 < v < 800]; b350 = [v for v in bp if 250 < v < 450]; b58 = [v for v in bp if v < 80]
    return [('aantal lanen', len(lanes), 9, 0), ('grootste afwijking lanemidden (px)', dev, 0, 0) if dev > 5 else ('lanemidden binnen 5 px', 1, 1, 0),
            ('band 650 bp (gem.)', sum(b650) / len(b650), 650, 0.01), ('band 350 bp (gem.)', sum(b350) / len(b350), 350, 0.02), ('band 58 bp (gem.)', sum(b58) / len(b58), 58, 0.03)]

@case('Gelfoto-editor', 'Realistische testgel (scheef, smeer, lege lanen)', 'tests/make_test_gel.py: 11 lanen, 2,0° scheef, ladder in lane 1, producten 650 bp, dimeren 60 bp')
def _(pg):
    pg.evaluate("__go('gelfoto')")
    pg.set_input_files('#gf-file', str(ROOT / 'tests' / 'fixtures' / 'gel_realistic.png')); pg.wait_for_timeout(700)
    pg.evaluate("$('#gf-n').value=''; document.getElementById('gf-auto').click()"); pg.wait_for_timeout(1500)
    ang = pg.evaluate("gf.fine"); n = pg.evaluate("gf.lanes.length")
    pg.evaluate("document.getElementById('gf-bands').click(); gf.marks=[]; document.getElementById('gf-measall').click();")
    lad = pg.evaluate("gf.ladder"); bp = pg.evaluate("gf.marks.map(m=>m.bp)")
    b650 = [v for v in bp if 500 < v < 800]; b60 = [v for v in bp if v < 100]
    return [('rechtzethoek (°)', ang, 2.0, 0.125), ('aantal lanen', n, 11, 0), ('ladderlane (index)', lad, 0, 0),
            ('product 650 bp (gem.)', sum(b650) / max(1, len(b650)), 650, 0.02), ('aantal productbanden', len(b650), 7, 0), ('dimeer 60 bp (gem.)', sum(b60) / max(1, len(b60)), 60, 0.05)]

@case('Gelfoto-editor', 'Resultaattabel en figuurlegenda', 'Zelftest: na het meten op de realistische testgel staat er per lane met banden een rij met dezelfde groottes als de metingentabel, en de legenda noemt de ladder en een lanelabel')
def _(pg):
    # vervolg op het geval hierboven: de gel staat er met metingen
    pg.evaluate("gf.lanes[2].label='Monster A'; __set('gf-cond','1% agarose, 100 V'); gfRender(); gfMarksTable()"); pg.wait_for_timeout(300)
    r = pg.evaluate("""(()=>{ const rows=[...document.querySelectorAll('#gf-app-res tbody tr')];
      const lanes=new Set(); gf.marks.forEach(m=>{ let li=0,bd=1e9; gf.lanes.forEach((l,j)=>{ const d=Math.abs(l.x-m.x); if(d<bd){bd=d;li=j;} }); lanes.add(li); });
      const sizes=rows.map(r=>r.children[2].textContent.split('; ').length).reduce((a,b)=>a+b,0);
      const lg=document.getElementById('gf-legend').textContent;
      return [rows.length, lanes.size, sizes, gf.marks.length, lg.includes(document.querySelector('#gf-lad option:checked').textContent.trim())?1:0, lg.includes('Monster A')?1:0, lg.includes('1% agarose, 100 V')?1:0]; })()""")
    return [('rijen = lanes met banden', r[0], r[1], 0), ('bandgroottes in de tabel = metingen', r[2], r[3], 0),
            ('legenda noemt de ladder', r[4], 1, 0), ('legenda noemt lanelabel', r[5], 1, 0), ('legenda noemt gelcondities', r[6], 1, 0)]

@case('Gelfoto-editor', 'Projectbestand .labkitgel', 'Zelftest: de realistische testgel opslaan, de pagina herladen en het bestand openen geeft dezelfde lanen, banden, metingen en dezelfde export (pixel voor pixel)')
def _(pg):
    # vervolg op het geval hierboven: de gel staat er, rechtgezet, met banden en metingen
    pg.evaluate("gf.lanes[2].label='Monster A'; __set('gf-title','Projecttest'); __set('gf-con','1.4'); gfRender()")
    state = "JSON.stringify({l:gf.lanes,m:gf.marks,b:gf.bands,a:gf.ladder,c:gf.crop,f:gf.fine,t:gf.title,k:gf.con})"
    before = pg.evaluate(state); img0 = pg.evaluate("gfRender(true).toDataURL()")
    with pg.expect_download() as dl: pg.evaluate("document.getElementById('gf-psave').click()")
    path = dl.value.path()
    pg.goto('about:blank'); pg.goto(URL + '#gelfoto'); pg.wait_for_timeout(800); pg.evaluate(HELPERS)
    pg.set_input_files('#gf-pfile', str(path)); pg.wait_for_timeout(1500)
    after = pg.evaluate(state); img1 = pg.evaluate("gfRender(true).toDataURL()")
    return [('toestand gelijk na openen', int(before == after), 1, 0), ('export gelijk na openen', int(img0 == img1), 1, 0)]

@case('Gelfoto-editor', 'Gelbibliotheek', 'Zelftest: de realistische testgel in de bibliotheek (IndexedDB) bewaren, de pagina herladen: het item staat er nog en openen geeft evenveel lanen')
def _(pg):
    n0 = pg.evaluate("gf.lanes.length")
    cnt = "document.querySelectorAll('#gf-lib img').length"
    pg.evaluate("document.getElementById('gf-libsave').click()"); pg.wait_for_timeout(800)
    one = pg.evaluate(cnt)
    pg.evaluate("document.getElementById('gf-libsave').click()"); pg.wait_for_timeout(800)  # zelfde gel: geen dubbel item
    listed = pg.evaluate(cnt)
    pg.goto('about:blank'); pg.goto(URL + '#gelfoto'); pg.wait_for_timeout(800); pg.evaluate(HELPERS)
    kept = pg.evaluate(cnt)
    pg.evaluate("document.querySelector('#gf-lib .gf-lib-open').click()"); pg.wait_for_timeout(1500)
    return [('item in lijst', int(one >= 1), 1, 0), ('geen dubbel item bij opnieuw bewaren', listed, one, 0), ('items na herladen', kept, one, 0), ('lanen na openen', pg.evaluate("gf.lanes.length"), n0, 0)]

@case('Gelfoto-editor', 'Lanelabels op de foto typen', 'Zelftest: klik op het label van lane 3 boven de gel, typ, Tab naar lane 4 en plak daar een lijst van drie namen')
def _(pg):
    # vervolg op het geval hierboven: de realistische testgel staat er weer
    r = pg.evaluate("""(()=>{ const r=gcv.getBoundingClientRect(), s=gcv.width/r.width, L=gf.layout, l=gf.lanes[2];
      gcv.dispatchEvent(new PointerEvent('pointerdown',{clientX:r.left+(L.L+l.x)/s, clientY:r.top+(L.T-L.lab/2)/s, button:0, bubbles:true, cancelable:true}));
      const a=document.getElementById('gf-labed'); if(!a||document.activeElement!==a) return [0,0,0];
      a.value='Typ'; a.dispatchEvent(new KeyboardEvent('keydown',{key:'Tab',bubbles:true,cancelable:true}));
      const b=document.getElementById('gf-labed'); const onNext=b&&b!==a&&gf.lanes[2].label==='Typ'?1:0;
      const dt=new DataTransfer(); dt.setData('text/plain','A\\nB\\nC\\n'); b.dispatchEvent(new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true}));
      return [1, onNext, gf.lanes.slice(3,6).map(l=>l.label).join('')==='ABC'&&!document.getElementById('gf-labed')?1:0]; })()""")
    return [('invoerveld op het label', r[0], 1, 0), ('Tab: bewaard en volgende lane', r[1], 1, 0), ('geplakte lijst vult 3 lanen', r[2], 1, 0)]

@case('Gelfoto-editor', 'Verzadigingswaarschuwing', 'Zelftest: een blok van 20 × 10 pure witte pixels (255) tussen donkergrijs (30) en lichtgrijs (200) wordt als verzadigd gemarkeerd, met melding, in de editor maar niet in de export')
def _(pg):
    r = pg.evaluate("""(()=>{ const c=document.createElement('canvas'); c.width=300; c.height=200; const x=c.getContext('2d');
      x.fillStyle='rgb(30,30,30)'; x.fillRect(0,0,300,200); x.fillStyle='rgb(200,200,200)'; x.fillRect(50,100,20,10); x.fillStyle='#fff'; x.fillRect(100,50,20,10);
      gfLoadCanvas(c); const n=gfSat().n, noCrop=gf.crop?0:1;
      const o=document.getElementById('gf-sat'); if(o&&!o.checked){ o.checked=true; o.dispatchEvent(new Event('input',{bubbles:true})); o.dispatchEvent(new Event('change',{bubbles:true})); }
      gfRender(); const px=(cv,X,Y)=>Array.from(cv.getContext('2d').getImageData(X,Y,1,1).data).slice(0,3);
      const L=gf.layout, ed=px(gcv,Math.round(L.L+110),Math.round(L.T+55));
      return {n,noCrop,ed,L:[L.L,L.T]}; })()""")
    # de export (gfRender(true) geeft zijn eigen canvas terug) krijgt de markering niet
    ex = pg.evaluate("(()=>{ const L=gf.layout; return Array.from(gfRender(true).getContext('2d').getImageData(Math.round(L.L+110),Math.round(L.T+55),1,1).data).slice(0,3); })()")
    warn = pg.evaluate("(()=>{ const n=document.querySelector('#gf-sat'); const p=n&&n.closest('.panel'); return p&&p.querySelector('.note.warn')?1:0; })()")
    mag = lambda v: 1 if v[0] > 200 and v[1] < 80 and v[2] > 120 else 0
    return [('exact het witte blok (200 px)', r['n'], 200, 0), ('geen uitsnede', r['noCrop'], 1, 0), ('overlay in de editor', mag(r['ed']), 1, 0),
            ('geen overlay in de export', mag(ex), 0, 0), ('waarschuwing getoond', warn, 1, 0)]

@case('Gelfoto-editor', 'Figuurstijl-presets', 'Zelftest: elke stijlknop (Labjournaal, Verslag, Publicatie, Poster) zet de velden op de vaste waarden, markeert zichzelf, en de export (gfRender(true, schaal)) verschilt tussen Labjournaal en Publicatie in afmeting')
def _(pg):
    pg.evaluate("__go('gelfoto');gfDemo();")
    def run(i):
        pg.evaluate(f"document.getElementById('{i}').click()"); pg.wait_for_timeout(300)
        return pg.evaluate("""(()=>{ const v=id=>{const e=document.getElementById(id); return e.type==='checkbox'?e.checked:e.value};
          const c=gfRender(true,+v('gx-scale'));
          return {fs:v('gf-fs'),mcol:v('gx-mcol'),sc:v('gx-scale'),ti:v('gx-title'),mk:v('gx-marks'),w:c.width,h:c.height}; })()""")
    j = run('gf-pre-journal'); rp = run('gf-pre-report'); pb = run('gf-pre-pub'); po = run('gf-pre-poster')
    on = pg.evaluate("document.getElementById('gf-pre-poster').getAttribute('aria-pressed')+document.getElementById('gf-pre-pub').getAttribute('aria-pressed')")
    pg.evaluate("document.getElementById('gx-pad').click()"); pg.wait_for_timeout(200)
    off = pg.evaluate("document.querySelectorAll('[id^=gf-pre-][aria-pressed=true]').length")
    return [('journaal: 18 / oranje / 1× / titel+metingen', int((j['fs'], j['mcol'], j['sc'], j['ti'], j['mk']) == ('18', '#e8a317', '1', True, True)), 1, 0),
            ('verslag: blauw, 2×, geen metingen', int((rp['mcol'], rp['sc'], rp['mk']) == ('#1d5bc4', '2', False)), 1, 0),
            ('publicatie: 14 / zwart / 3× / geen titel', int((pb['fs'], pb['mcol'], pb['sc'], pb['ti']) == ('14', '#111111', '3', False)), 1, 0),
            ('poster: 36 / rood / 3× / titel', int((po['fs'], po['mcol'], po['sc'], po['ti']) == ('36', '#d62828', '3', True)), 1, 0),
            ('actieve knop gemarkeerd', int(on == 'truefalse'), 1, 0), ('handmatige wijziging wist markering', int(off == 0), 1, 0),
            ('export verschilt (breedte)', int(j['w'] != pb['w'] and j['h'] != pb['h']), 1, 0)]

@case('Gelfoto-editor', 'Ladderbibliotheek: eigen ladder', 'Zelftest: de 100 bp-ladder (1000–100) als eigen ladder onder een andere naam bewaren en kiezen; detectie en meting op de realistische testgel geven weer 650 bp. Na herladen staat de ladder er nog; een geplakte gedeelde regel voegt een tweede toe')
def _(pg):
    pg.evaluate("__go('gelfoto')")
    pg.set_input_files('#gf-file', str(ROOT / 'tests' / 'fixtures' / 'gel_realistic.png')); pg.wait_for_timeout(700)
    pg.evaluate("$('#gf-n').value=''; document.getElementById('gf-auto').click()"); pg.wait_for_timeout(1500)
    pg.evaluate("document.getElementById('gf-ll').open=true"); pg.wait_for_timeout(200)
    pg.evaluate("__set('gf-ll-name','Mijn ladder'); __set('gf-ll-sizes', LADDERS['100'].join(' ')); document.getElementById('gf-ll-add').click()"); pg.wait_for_timeout(300)
    key = pg.evaluate("document.getElementById('gf-lad').value")
    pg.evaluate("document.getElementById('gf-bands').click(); gf.marks=[]; document.getElementById('gf-measall').click();")
    bp = pg.evaluate("gf.marks.map(m=>m.bp)"); b650 = [v for v in bp if 500 < v < 800]
    used = pg.evaluate("gf.ladKey")
    # herladen binnen dezelfde oorsprong: via about:blank wisselt Chromium van proces en ging de nog niet weggeschreven localStorage soms verloren
    pg.wait_for_timeout(300); pg.reload(); pg.wait_for_timeout(800); pg.evaluate(HELPERS)
    q = "[...document.querySelectorAll('#gf-lad option')].filter(o=>o.textContent==='Mijn ladder').length"
    try: pg.wait_for_function(q, timeout=5000)
    except Exception: pass
    kept = pg.evaluate(q)
    pg.evaluate("document.getElementById('gf-ll').open=true"); pg.wait_for_timeout(200)
    pg.evaluate("__set('gf-ll-imp','Gedeeld: 500; 300 100 bp'); document.getElementById('gf-ll-add').click()"); pg.wait_for_timeout(300)
    imp = pg.evaluate("JSON.stringify(LADDERS[document.getElementById('gf-lad').value])")
    pg.evaluate("localStorage.removeItem('lkLadders')")
    return [('eigen ladder gekozen', int(key.startswith('u')), 1, 0), ('detectie gebruikt eigen ladder', int(used == key), 1, 0),
            ('product 650 bp (gem.)', sum(b650) / max(1, len(b650)), 650, 0.02), ('ladder na herladen', kept, 1, 0), ('gedeelde regel ingelezen', int(imp == '[500,300,100]'), 1, 0)]

@case('Gelfoto-editor', 'Lanegrens slepen en verschuiven', 'Zelftest: de rechtergrens van lane 3 van de demo-gel 10 schermpixels naar rechts slepen maakt de lanebreedte 2 × (halve breedte + 10 × schaal) en zet het veld mee, de lanen blijven staan; ingezoomd (3×) verschuift slepen tussen twee lanen de foto 120 px')
def _(pg):
    pg.evaluate("__go('gelfoto'); gfDemo()"); pg.wait_for_timeout(300)
    pt = pg.evaluate("""(()=>{ const r=gcv.getBoundingClientRect(), s=gcv.width/r.width, l=gf.lanes[2], L=gf.layout; return {x:r.left+(L.L+l.x+gf.lw/2)/s, y:r.top+(L.T+gfProc().h/2)/s, s, lw:gf.lw, xs:gf.lanes.map(q=>q.x).join()}; })()""")
    pg.mouse.move(pt['x'], pt['y']); pg.mouse.down(); pg.mouse.move(pt['x'] + 10, pt['y'], steps=2); pg.mouse.up(); pg.wait_for_timeout(200)
    lw, fld, xs = pg.evaluate("[gf.lw, +document.getElementById('gf-lw').value, gf.lanes.map(q=>q.x).join()]")
    pg.evaluate("gfSetIn('gf-lw', 30); gfZoom(3)"); pg.wait_for_timeout(200)  # smalle lanen: het midden tussen twee lanen is geen grens
    q = pg.evaluate("""(()=>{ const v=document.getElementById('gf-view'), vr=v.getBoundingClientRect(), r=gcv.getBoundingClientRect(), s=gcv.width/r.width, L=gf.layout, i=gf.lanes.findIndex(q=>r.left+(L.L+q.x)/s>vr.left+150); return {x:r.left+(L.L+(gf.lanes[i-1].x+gf.lanes[i].x)/2)/s, y:vr.top+200, sl:v.scrollLeft}; })()""")
    pg.mouse.move(q['x'], q['y']); pg.mouse.down(); pg.mouse.move(q['x'] - 120, q['y'], steps=3); pg.mouse.up()
    sl = pg.evaluate("document.getElementById('gf-view').scrollLeft"); pg.evaluate("gfZoom(1)")
    return [('lanebreedte na slepen', lw, round(2 * (pt['lw'] / 2 + 10 * pt['s'])), 0.03), ('veld volgt', fld, lw, 0),
            ('lanen blijven staan', int(xs == pt['xs']), 1, 0), ('verschoven (px)', sl - q['sl'], 120, 0.05)]

@case('Gelfoto-editor', 'Dubbelklikken, metingen slepen en knijpen', 'Zelftest: op de demo-gel geeft dubbelklikken op de band van lane 5 (getekend op 350 bp) een meting van 350 bp, op de ladderlane een extra ladderband; een meting 20 schermpixels omlaag slepen geeft een kleinere grootte; twee vingers (tussen de lanen) twee keer zo ver uit elkaar zoomen 2×')
def _(pg):
    pg.evaluate("__go('gelfoto'); __set('gf-lad','100'); gfDemo(); gf.marks=[]; gfMarksTable(); gfSetIn('gf-lw', 30); gfRender()"); pg.wait_for_timeout(300)  # een eerder geval laat een eigen ladder gekozen staan
    S = "(x,y)=>{ const r=gcv.getBoundingClientRect(), s=gcv.width/r.width, L=gf.layout; return [r.left+(L.L+x)/s, r.top+(L.T+y)/s]; }"
    x4, y350 = pg.evaluate("[gf.lanes[4].x, gfYofBp(350)]")
    pg.mouse.dblclick(*pg.evaluate(f"({S})({x4},{y350}+3)")); pg.wait_for_timeout(200)
    bp = pg.evaluate("gf.marks.length===1?gf.marks[0].bp:NaN")
    pg.wait_for_timeout(500); sx, sy = pg.evaluate(f"({S})(gf.marks[0].x,gf.marks[0].y)")
    pg.mouse.move(sx, sy); pg.mouse.down(); pg.mouse.move(sx, sy + 20, steps=3); pg.mouse.up(); pg.wait_for_timeout(200)
    bp2 = pg.evaluate("gf.marks[0].bp")
    n0 = pg.evaluate("gf.bands.length"); pg.wait_for_timeout(500)
    pg.mouse.dblclick(*pg.evaluate(f"({S})(gf.lanes[gf.ladder].x,gfProc().h*0.9)")); pg.wait_for_timeout(200)
    n1 = pg.evaluate("gf.bands.length")
    z = pg.evaluate(f"""(()=>{{ const [x1,cy]=({S})((gf.lanes[2].x+gf.lanes[3].x)/2,gfProc().h*0.95), [x2]=({S})((gf.lanes[5].x+gf.lanes[6].x)/2,0), cx=(x1+x2)/2;
      const ev=(t,id,x)=>gcv.dispatchEvent(new PointerEvent(t,{{pointerId:id,pointerType:'touch',clientX:x,clientY:cy,bubbles:true}}));
      ev('pointerdown',11,x1); ev('pointerdown',12,x2); ev('pointermove',12,2*x2-cx); ev('pointermove',11,2*x1-cx); const z=gf.zoom; ev('pointerup',11,2*x1-cx); ev('pointerup',12,2*x2-cx); gfZoom(1); return z; }})()""")
    return [('dubbelklik meet 350 bp', bp, 350, 0.03), ('lager gesleept = kleiner', int(bp2 < bp * 0.95), 1, 0),
            ('dubbelklik op ladder: band erbij', n1 - n0, 1, 0), ('knijpen 2× uit elkaar', z, 2, 0.01)]

@case('Gelfoto-editor', 'Ongedaan maken met geschiedenis', 'Zelftest: op de demo-gel een lane verwijderen, de metingen wissen, de lanebreedte en de titel wijzigen geeft vier benoemde stappen; vier keer Ctrl+Z zet alles terug (lanen, meting, breedte, titel), Ctrl+Y zet de lane-verwijdering terug, en een klik op een stap in de lijst springt ernaartoe')
def _(pg):
    pg.evaluate("__go('gelfoto'); __set('gf-lad','100'); gfDemo()"); pg.wait_for_timeout(600)
    st = "JSON.stringify([gf.lanes.length, gf.marks.length, +$('#gf-lw').value, $('#gf-title').value])"
    s0 = pg.evaluate(st)
    for js in ("gfLaneDel(8)", "gf.marks=[]; gfMarksTable(); gfRender()", "gfSetIn('gf-lw',20)", "gfSetIn('gf-title','Andere titel')"):
        pg.evaluate(js); pg.wait_for_timeout(600)
    labs = pg.evaluate("gfHist.list.slice(1).map(s=>s.lab).join('|')")
    pg.evaluate("document.activeElement.blur()")
    for _ in range(4): pg.keyboard.press('Control+z'); pg.wait_for_timeout(500)
    s1 = pg.evaluate(st)
    pg.keyboard.press('Control+y'); pg.wait_for_timeout(500)
    l1 = pg.evaluate("gf.lanes.length")
    pg.evaluate("document.getElementById('gf-hist').open=true; document.querySelectorAll('#gf-hist li button')[4].click()"); pg.wait_for_timeout(500)
    s4 = pg.evaluate(st)
    return [('vier benoemde stappen', int(labs == 'Lane verwijderd|Meting verwijderd|Lanebreedte aangepast|Opmaak gewijzigd'), 1, 0),
            ('4× Ctrl+Z = begintoestand', int(s1 == s0), 1, 0), ('Ctrl+Y: lane weer weg', l1, 8, 0),
            ('klik op laatste stap', int(s4 == '[8,0,20,"Andere titel"]'), 1, 0)]

@case('Gelfoto-editor', 'Automatisch verbeteren en eerlijk bewerken', 'Zelftest: op de realistische testgel (tests/make_test_gel.py, 2,0° scheef) zet automatisch verbeteren hem 2° recht en rekt het contrast op, en noemt beide; de export krijgt met "Bewerkingen vermelden" een regel eronder (hoger dan zonder); de voor/na-schuif toont links de onbewerkte foto, de export niet')
def _(pg):
    pg.goto('about:blank'); pg.goto(URL + '#gelfoto'); pg.wait_for_timeout(800); pg.evaluate(HELPERS)
    pg.set_input_files('#gf-file', str(ROOT / 'tests' / 'fixtures' / 'gel_realistic.png')); pg.wait_for_timeout(1500)
    pg.evaluate("document.getElementById('gf-enh').click()"); pg.wait_for_timeout(1500)
    fine, con, enh = pg.evaluate("[gf.fine, gf.con, gf.enh.join('|')]")
    h1 = pg.evaluate("gfRender(true,1).height")
    pg.evaluate("const e=document.getElementById('gx-integ'); e.checked=false; e.dispatchEvent(new Event('change',{bubbles:true})); gfRender()")
    h0 = pg.evaluate("gfRender(true,1).height")
    pg.evaluate("const e=document.getElementById('gx-integ'); e.checked=true; e.dispatchEvent(new Event('change',{bubbles:true}))")
    px = "(c=>{ const L=gf.layout||{L:0,T:0}, P=gfProc(); return Array.from(c.getContext('2d').getImageData(L.L+Math.round(P.w*0.2),L.T+Math.round(P.h*0.5),1,1).data.slice(0,3)).join(); })"
    pg.evaluate("__set('gf-ba','0')"); pg.wait_for_timeout(200); a0 = pg.evaluate(px + "(gcv)")
    pg.evaluate("__set('gf-ba','60')"); pg.wait_for_timeout(200); a1 = pg.evaluate(px + "(gcv)")
    raw = pg.evaluate("(()=>{ const r=gfRawCrop(), P=gfProc(); return Array.from(r.getContext('2d').getImageData(Math.round(P.w*0.2),Math.round(P.h*0.5),1,1).data.slice(0,3)).join(); })()")
    e1 = pg.evaluate("(()=>{ const a=gfRender(true,1); gf.ba=0; const b=gfRender(true,1); gf.ba=60; return +(a.toDataURL()===b.toDataURL()); })()")
    pg.evaluate("__set('gf-ba','0')")
    return [('rechtgezet (°)', fine, 2, 0.15), ('contrast opgerekt', int(con > 1), 1, 0),
            ('genoemd: rechtgezet en contrast', int('Rechtgezet' in enh and 'Contrast' in enh), 1, 0),
            ('export hoger met bewerkingsregel', int(h1 > h0), 1, 0), ('voor/na: links onbewerkt', int(a1 == raw and a0 != raw), 1, 0),
            ('export zonder voor/na', e1, 1, 0)]

@case('Gelfoto-editor', 'Perspectief en slim bijsnijden', 'Rekentest: de demo-gel (760 × 520 px) projectief vervormd naar de vierhoek (150,120) (980,70) (1040,720) (90,690) op een grijze achtergrond (#2a2a2a), zoals een schuin genomen telefoonfoto. De hoeken worden binnen 1 % van de beeldbreedte gevonden; na rechttrekken weer 9 lanen en de producten 650 en 350 bp. Slim bijsnijden op de realistische testgel legt de bovenrand net boven de putjes')
def _(pg):
    pg.evaluate("__go('gelfoto')")
    pg.evaluate("""(()=>{ gfDemo(); const D=gf.src, Q=[{x:150,y:120},{x:980,y:70},{x:1040,y:720},{x:90,y:690}];
      const H=gfHomog(Q,[{x:0,y:0},{x:D.width,y:0},{x:D.width,y:D.height},{x:0,y:D.height}]), w=gfWarp(D,H,1100,800), c=document.createElement('canvas'); c.width=1100; c.height=800;
      const x=c.getContext('2d'); x.fillStyle='#2a2a2a'; x.fillRect(0,0,1100,800); x.drawImage(w,0,0); gfLoadCanvas(c); })()""")
    pg.evaluate("document.getElementById('gf-persp').click()"); pg.wait_for_timeout(300)
    err = pg.evaluate("(()=>{ const Q=[[150,120],[980,70],[1040,720],[90,690]]; return Math.max(...gf.pend.map((p,i)=>Math.hypot(p.x-Q[i][0],p.y-Q[i][1]))); })()")
    pg.evaluate("document.getElementById('gf-perspok').click()"); pg.wait_for_timeout(800)
    pg.evaluate("__set('gf-lad','100'); gfDetectLanes(); gfDetectBands(); gf.marks=[]; gfMeasAll()")
    n, bp = pg.evaluate("[gf.lanes.length, gf.marks.map(m=>m.bp)]")
    b650 = [v for v in bp if 550 < v < 750]; b350 = [v for v in bp if 300 < v < 400]
    pg.evaluate("gfPerspOff()")
    pg.goto('about:blank'); pg.goto(URL + '#gelfoto'); pg.wait_for_timeout(800); pg.evaluate(HELPERS)
    pg.set_input_files('#gf-file', str(ROOT / 'tests' / 'fixtures' / 'gel_realistic.png')); pg.wait_for_timeout(1500)
    pg.evaluate("gf.crop=null; gf.cache={}; document.getElementById('gf-smartcrop').click()"); pg.wait_for_timeout(800)
    wy = pg.evaluate("(()=>{ const W=gfWells(); return W?W.y/gfProc().h:NaN; })()")
    return [('hoeken binnen 1 % van de breedte', int(err / 1100 < 0.01), 1, 0),
            ('lanen na rechttrekken', n, 9, 0), ('650 bp (gem.)', sum(b650) / max(1, len(b650)), 650, 0.02), ('350 bp (gem.)', sum(b350) / max(1, len(b350)), 350, 0.03),
            ('putjes net onder de bovenrand (< 8 %)', int(wy < 0.08), 1, 0)]

@case('Gelfoto-editor', 'Gebogen lanen en laneprofielen', 'Rekentest: 5 lanen op 110 px met 12 gelijke banden (40 × 6 px), het lanemidden volgt x = x₀ + 0,0004·(y − 260)²·(i − 2): de buitenste lanen buigen 38,7 px uit op y = 480. Met "Gebogen lanen volgen" ligt het gevonden pad binnen 1,5 px van de echte bocht en zijn de bandintensiteiten van alle lanen gelijk; recht gemeten zien de gebogen lanen de bovenste band niet')
def _(pg):
    pg.evaluate("__go('gelfoto')")
    pg.evaluate("""(()=>{ if(gf.curve) document.getElementById('gf-curve').click(); const c=document.createElement('canvas'); c.width=620; c.height=520; const x=c.getContext('2d'); x.fillStyle='#101010'; x.fillRect(0,0,620,520);
      const X=(i,y)=>90+i*110+0.0004*(y-260)**2*(i-2); for(let i=0;i<5;i++) for(let y=40;y<=480;y+=40){ x.fillStyle='rgb(230,230,230)'; x.fillRect(X(i,y)-20,y-3,40,6); }
      gfLoadCanvas(c); gf.lanes=[0,1,2,3,4].map(i=>({x:90+i*110,label:String(i+1)})); gfSetIn('gf-lw',40); gf.lw=40; })()"""); pg.wait_for_timeout(300)
    i0 = pg.evaluate("gf.lanes.map(l=>gfIntensity(l.x,40))")
    pg.evaluate("document.getElementById('gf-curve').click()"); pg.wait_for_timeout(400)
    off = pg.evaluate("gf.lanes.map(l=>l.path?gfLaneOff(l.x,gfProc().h)[480]:NaN)")
    i1 = pg.evaluate("gf.lanes.map(l=>gfIntensity(l.x,40))")
    pg.evaluate("document.getElementById('gf-prof').click()"); pg.wait_for_timeout(300)
    pg.evaluate("document.getElementById('gf-prof').click(); document.getElementById('gf-curve').click()"); pg.wait_for_timeout(200)
    true = [0.0004 * 220 ** 2 * (i - 2) for i in range(5)]
    err = max(abs(o - t) for o, t in zip(off, true)) if all(o == o for o in off) else float('nan')
    return [('pad binnen 1,5 px van de bocht', int(err < 1.5), 1, 0), ('gelijke intensiteit (min/max)', min(i1) / max(i1), 1, 0.03),
            ('recht: buitenste lane mist de band', int(i0[0] < 0.2 * max(i0)), 1, 0)]

@case('Gelfoto-editor', 'Bandlabels, aantekeningen, kanaal en pseudokleur', 'Zelftest: op de demo-gel komt een gesleepte pijl in gf.ann en in de export; "Grootte naast de banden" verandert de export; een kleurenfoto met de banden alleen in het groene kanaal kiest bij "automatisch" groen; de pseudokleur Vuur kleurt de export maar laat de gemeten bandgrootte gelijk')
def _(pg):
    pg.evaluate("__go('gelfoto'); __set('gf-lad','100'); __set('gf-chan','lum'); __set('gf-lut',''); gfDemo(); gf.marks=[]; gfMeasAll()"); pg.wait_for_timeout(300)
    S = "(x,y)=>{ const r=gcv.getBoundingClientRect(), s=gcv.width/r.width, L=gf.layout; return [r.left+(L.L+x)/s, r.top+(L.T+y)/s]; }"
    pg.evaluate("setMode('arrow')")
    p1 = pg.evaluate(f"({S})(gf.lanes[4].x+90,gfYofBp(350)+60)"); p2 = pg.evaluate(f"({S})(gf.lanes[4].x+20,gfYofBp(350)+5)")
    pg.mouse.move(*p1); pg.mouse.down(); pg.mouse.move(*p2, steps=4); pg.mouse.up(); pg.evaluate("setMode('arrow')"); pg.wait_for_timeout(200)
    n = pg.evaluate("gf.ann.length")
    red = pg.evaluate("(()=>{ const a=gfRender(true,1).toDataURL(), k=gf.ann; gf.ann=[]; const b=gfRender(true,1).toDataURL(); gf.ann=k; return +(a!==b); })()")
    pg.evaluate("__set('gf-blab', false)"); e0 = pg.evaluate("gfRender(true,1).toDataURL()")
    pg.evaluate("const b=document.getElementById('gf-blab'); b.checked=true; b.dispatchEvent(new Event('change',{bubbles:true})); gfRender()"); e1 = pg.evaluate("gfRender(true,1).toDataURL()")
    bp0 = pg.evaluate("gf.marks.map(m=>Math.round(m.bp)).join()")
    pg.evaluate("__set('gf-lut','fire')"); pg.wait_for_timeout(200)
    col = pg.evaluate("(()=>{ const P=gfProc(), d=P.c.getContext('2d').getImageData(0,0,P.w,P.h).data; let n=0; for(let i=0;i<d.length;i+=16) if(Math.abs(d[i]-d[i+1])>20) n++; return n; })()")
    pg.evaluate("gf.marks.forEach(m=>m.bp=gfEst(m.y,m.x))"); bp1 = pg.evaluate("gf.marks.map(m=>Math.round(m.bp)).join()")
    pg.evaluate("__set('gf-lut',''); const b=document.getElementById('gf-blab'); b.checked=false; b.dispatchEvent(new Event('change',{bubbles:true})); gf.ann=[]")
    ch = pg.evaluate("""(()=>{ const c=document.createElement('canvas'); c.width=300; c.height=200; const x=c.getContext('2d'); x.fillStyle='rgb(120,20,120)'; x.fillRect(0,0,300,200);
      for(let i=0;i<4;i++) for(let y=30;y<190;y+=40){ x.fillStyle='rgb(120,230,120)'; x.fillRect(30+i*70,y,40,6); } gfLoadCanvas(c); __set('gf-chan','auto'); gfProc(); const r=gf.cache.chanAuto; __set('gf-chan','lum'); return r; })()""")
    return [('pijl opgeslagen', n, 1, 0), ('pijl in de export', red, 1, 0), ('bandlabels veranderen de export', int(e0 != e1), 1, 0),
            ('pseudokleur kleurt de foto', int(col > 100), 1, 0), ('bandgrootte gelijk met pseudokleur', int(bp0 == bp1), 1, 0),
            ('automatisch kanaal = groen', int(ch == 'g'), 1, 0)]

@case('Gelfoto-editor', 'Vergelijken met de Gelplanner, naar WB, SVG', 'Zelftest: de Gelplanner verwacht 650 bp in slotje 2, 650 en 300 bp in slotje 3 en 350 bp in slotje 4; op de demo-gel (650 bp in lane 2–4, 350 bp in lane 5–6) zijn 650 gevonden en 300 en 350 ontbrekend. Doorsturen met doel 650 en laadcontrole 58 bp vult de WB-tabel met 5 lanen. De SVG is geldige XML met de lanelabels als tekst')
def _(pg):
    pg.evaluate("__go('gplan')"); pg.wait_for_timeout(300)
    keep = pg.evaluate("JSON.stringify(TBLDEF['gp-tbl'].get())")
    pg.evaluate("const r=TBLDEF['gp-tbl'].get(); r[1][2]='650'; r[2][2]='650 300'; r[3][2]='350'; TBLDEF['gp-tbl'].set(r)"); pg.wait_for_timeout(200)
    pg.evaluate("__go('gelfoto'); __set('gf-lad','100'); gfDemo(); gf.marks=[]; gfMeasAll()"); pg.wait_for_timeout(300)
    r = pg.evaluate("JSON.stringify(gfCompare().map(c=>c.exp.map(e=>e.bp+(e.found?'+':'-')).join(' ')))")
    svg = pg.evaluate("(()=>{ const t=gfSvg(), d=new DOMParser().parseFromString(t,'image/svg+xml'); return [d.getElementsByTagName('parsererror').length, [...d.getElementsByTagName('text')].map(e=>e.textContent)]; })()")
    pg.evaluate("gfCompareOff()")
    pg.evaluate("__go('wb')"); pg.wait_for_timeout(200); wkeep = pg.evaluate("JSON.stringify(TBLDEF['wb-tbl'].get())"); pg.evaluate("__go('gelfoto')")
    n = pg.evaluate("gfToWb(650,58)"); pg.wait_for_timeout(300)
    wb = pg.evaluate("TBLDEF['wb-tbl'].get().length")
    pg.evaluate(f"document.querySelectorAll('.lk-modal').forEach(m=>m.remove()); TBLDEF['wb-tbl'].set(JSON.parse({wkeep!r}).map(r=>[r[0],num(r[1]),num(r[2]),r[3]]))"); pg.wait_for_timeout(200)
    pg.evaluate(f"__go('gplan'); TBLDEF['gp-tbl'].set(JSON.parse({keep!r}))"); pg.wait_for_timeout(200)
    return [('vergelijking per slotje', int(r == '["650+","650+ 300-","350-"]'), 1, 0), ('5 lanen naar WB', n, 5, 0), ('WB-tabel gevuld', wb, 5, 0),
            ('SVG is geldige XML', int(svg[0] == 0), 1, 0), ('lanelabel als SVG-tekst', int('NTC' in svg[1]), 1, 0)]

@case('Gelfoto-editor', 'Meten uit afstanden (zonder foto)', 'Rekentest: 100 bp-ladder met de voorbeeldafstanden van Agarosegel & bandgrootte (600 bp op 29 mm, 500 bp op 34 mm, 400 bp op 40 mm, 300 bp op 47,5 mm); semi-log interpolatie: 31 mm = 600 × (5/6)^0,4 = 557,8 bp, 44,5 mm = 400 × 0,75^0,6 = 336,6 bp; zonder de 500 bp-band: 31 mm = 600 × (2/3)^(2/11) = 557,4 bp. De knop → Gelfoto-editor in Agarosegel opent de editor met dezelfde uitkomst; het paneel in de editor leest een streepje als band die je niet ziet')
def _(pg):
    pg.evaluate("__go('gel'); __set('b-ladder','100'); __set('b-unk','31 44,5')"); pg.wait_for_timeout(300)
    pg.evaluate("document.getElementById('b-togf').click()"); pg.wait_for_timeout(500)
    hash_ = pg.evaluate("location.hash")
    a = pg.evaluate("gf.marks.map(m=>m.bp)")
    lanes = pg.evaluate("[gf.lanes.length, gf.lanes[0].bands.length, gf.ladKey]")
    pg.evaluate("__set('gf-dist-lad','100'); __set('gf-dist-d','14 17 20,5 24,5 29 - 40 47,5 56 67'); __set('gf-dist-u','31'); document.getElementById('gf-dist-go').click()"); pg.wait_for_timeout(300)
    b = pg.evaluate("[gf.marks.map(m=>m.bp), gf.lanes[0].bands.length]")
    return [('naar de editor', int(hash_ == '#gelfoto'), 1, 0), ('lanen en ladderbanden', int(lanes == [2, 10, '100']), 1, 0),
            ('31 mm (bp)', a[0], 557.800, 0.001), ('44,5 mm (bp)', a[1], 336.587, 0.001),
            ('zonder 500 bp-band: 31 mm (bp)', b[0][0], 557.359, 0.001), ('streepje = band overgeslagen', b[1], 9, 0)]

@case('Gelfoto-editor', 'Meerdere gels in één figuur', 'Zelftest: twee bewaarde gels (demo-gel met en zonder titel) gaan als panelen A en B naast elkaar (1 × 2) in de Figuurmaker; met "ladderwaarden alleen bij het eerste paneel" is paneel B smaller dan A (geen ladderkolom); de open gel komt daarna terug')
def _(pg):
    pg.evaluate("(async()=>{ for(const e of await figList()) await figDel(e.id); localStorage.removeItem('lkFig'); })()"); pg.wait_for_timeout(300)
    pg.evaluate("__go('gelfoto'); __set('gf-lad','100'); gfDemo(); __set('gx-bp', true); __set('gx-title', true)"); pg.wait_for_timeout(300)
    pg.evaluate("window.__s1=JSON.parse(JSON.stringify(gfProjSnap())); __set('gf-title','Gel twee'); gfUpdate(); window.__s2=JSON.parse(JSON.stringify(gfProjSnap())); __set('gf-title','Open gel'); gfUpdate()"); pg.wait_for_timeout(200)
    n = pg.evaluate("gfMultiFig([{snap:__s1,name:'a'},{snap:__s2,name:'b'}], true)"); pg.wait_for_timeout(500)
    r = pg.evaluate("""(async()=>{ const v=window.__figVm, a=await figList(), w=v.slots.map(id=>(a.find(e=>e.id===id)||{}).w), L=figLayout(v.opts(300));
      return [v.lay, v.slots.filter(Boolean).length, w, L.cells.map(c=>c.letter).filter(Boolean).join(''), gf.title, document.getElementById('gx-bp').checked]; })()""")
    pg.evaluate("(async()=>{ for(const e of await figList()) await figDel(e.id); localStorage.removeItem('lkFig'); window.__figVm.slots=[]; })()"); pg.wait_for_timeout(300)
    return [('2 panelen', n, 2, 0), ('indeling 1 × 2', int(r[0] == '1x2'), 1, 0), ('beide panelen gevuld', r[1], 2, 0),
            ('letters A en B', int(r[3] == 'AB'), 1, 0), ('paneel B zonder ladderwaarden smaller', int(r[2][1] < r[2][0]), 1, 0),
            ('open gel terug', int(r[4] == 'Open gel'), 1, 0), ('exportopmaak terug', int(r[5] is True), 1, 0)]

@case('Standaardcurve', 'SVG-export van een grafiek', 'Zelftest: de SVG van een standaardcurve (chart), een staafgrafiek (pShow), het PCR-programma (drawProfile) en de gelcurve is geldige XML (geen parsererror) met tekst of paden, en elke grafiek-canvas die niet al een tekenbalk of eigen export heeft, heeft de SVG-knop')
def _(pg):
    keep = pg.evaluate("(lkEnsureTool('stat'),[document.getElementById('st-groups').value, document.getElementById('st-test').value])")
    pg.evaluate("__go('stat');__set('st-groups','A: 10 12 14\\nB: 20 22 24 26');__set('st-test','anova')"); pg.wait_for_timeout(300)
    pg.evaluate("__go('curve');__set('s-preset','bradford')"); pg.wait_for_timeout(300)
    pg.evaluate("__go('pcrcyclus')"); pg.wait_for_timeout(300)
    pg.evaluate("__go('gel')"); pg.wait_for_timeout(300)
    js = """id=>{ try{ const svg=chartSvg(document.getElementById(id)), d=new DOMParser().parseFromString(svg,'image/svg+xml');
      return [d.getElementsByTagName('parsererror').length, d.getElementsByTagName('text').length+d.getElementsByTagName('path').length]; }catch(e){ return [-1,0]; } }"""
    out = []
    for cid in ('s-cv', 'stb-cv', 'y-cv', 'b-cv'):
        r = pg.evaluate(js, cid)
        out += [(f'{cid}: geldige XML', int(r[0] == 0), 1, 0), (f'{cid}: bevat tekst of paden', int(r[1] > 0), 1, 0)]
    pg.evaluate("TOOLS.forEach(t=>lkEnsureTool(t))")   # S126: alle tools opzetten, de telling gaat over alle canvassen
    pg.wait_for_timeout(600)   # de knoppenbalken komen via lkMainWatch (60 ms vertraagd)
    miss = pg.evaluate("""[...document.querySelectorAll('main canvas')].filter(c=>{ const bar=c.nextElementSibling, nx=bar&&bar.nextElementSibling;
      return !SVGSKIP.includes(c.id) && !(nx&&nx.classList.contains('pic-bar')) && !(bar&&bar.querySelector('[data-xl-svg]')); }).map(c=>c.id)""")
    n = pg.evaluate("document.querySelectorAll('main .xlbar [data-xl-svg]').length")
    pg.evaluate("k=>{__go('stat');__set('st-groups',k[0]);__set('st-test',k[1])}", keep)
    out += [('canvassen zonder SVG-knop', len(miss), 0, 0), ('canvassen met SVG-knop', int(n >= 30), 1, 0)]
    return out

@case('Instellingen', 'Grafiekstijl', 'Zelftest: met het donkere thema heeft de standaardlijn (Scherm) een doorzichtige achtergrond; Verslag en Publicatie tekenen een witte achtergrond met zwarte (Publicatie) of bijna zwarte (Verslag) tekst, en Publicatie zonder rasterlijnen')
def _(pg):
    px = "(()=>{ const c=document.querySelector('#t-curve canvas'), x=c.getContext('2d'); return Array.from(x.getImageData(2,2,1,1).data).join(); })()"
    out = {}
    for k in ('scherm', 'verslag', 'publicatie'):
        pg.evaluate(f"__go('inst'); __set('ui-theme','donker'); __set('ui-chs','{k}'); applyUI()"); pg.wait_for_timeout(150)
        pg.evaluate("__go('curve')"); pg.wait_for_timeout(300)
        out[k] = (pg.evaluate(px), pg.evaluate("JSON.stringify([chStyle().ink, chStyle().grid])"))
    pg.evaluate("__go('inst'); __set('ui-theme','auto'); __set('ui-chs','scherm'); applyUI()")
    return [('Scherm: doorzichtig', int(out['scherm'][0].endswith(',0')), 1, 0), ('Verslag: wit', int(out['verslag'][0] == '255,255,255,255'), 1, 0),
            ('Publicatie: wit', int(out['publicatie'][0] == '255,255,255,255'), 1, 0), ('Publicatie: zwart, geen raster', int(out['publicatie'][1] == '["#000000",""]'), 1, 0)]

@case('Instellingen', 'Kleurenblindheid en poster', 'Zelftest: ui-cvd=deuteranopie zet op main een CSS-filter naar de feColorMatrix (Machado, Oliveira & Fernandes 2009, IEEE TVCG 15(6):1291-1298, severity 1.0) en laat de canvaspixels ongemoeid; de posterexport is groter dan de verslagexport en tekent met stijl poster (tick 20, lab 24, lijn 4)')
def _(pg):
    pg.evaluate("__go('curve')"); pg.wait_for_timeout(400)
    img0 = pg.evaluate("document.getElementById('s-cv').toDataURL()")
    pg.evaluate("__go('inst'); __set('ui-cvd','deuteranopie'); applyUI()"); pg.wait_for_timeout(150)
    pg.evaluate("__go('curve')"); pg.wait_for_timeout(400)
    flt = pg.evaluate("getComputedStyle(document.querySelector('main')).filter")
    mat = pg.evaluate("document.querySelector('#cvd-deuteranopie feColorMatrix').getAttribute('values').trim().startsWith('0.367322 0.860646 -0.227968')")
    img1 = pg.evaluate("document.getElementById('s-cv').toDataURL()")
    pg.evaluate("__go('inst'); __set('ui-cvd','uit'); applyUI()"); pg.wait_for_timeout(100)
    off = pg.evaluate("getComputedStyle(document.querySelector('main')).filter")
    pg.evaluate("__go('curve')"); pg.wait_for_timeout(400)
    r = pg.evaluate("""async()=>{ const cv=document.getElementById('s-cv'), dim=async b=>{ const i=await createImageBitmap(b); return i.width; };
      const a=await dim(await reportPng(cv)), b=await dim(await reportPng(cv,false,true)); chStyleKey='poster'; const st=chStyle(); chStyleKey='scherm';
      return [a,b,st.tick,st.lab,st.lw,document.querySelectorAll('#t-curve [data-poster]').length]; }""")
    return [('filter verwijst naar cvd-deuteranopie', int('cvd-deuteranopie' in flt), 1, 0), ('matrix Machado 2009', int(bool(mat)), 1, 0),
            ('canvaspixels ongewijzigd', int(img0 == img1), 1, 0), ('uit: geen filter', int(off in ('none', '')), 1, 0),
            ('poster breder dan verslag', int(r[1] > r[0]), 1, 0), ('posterstijl tick 20, lab 24, lw 4', int(r[2:5] == [20, 24, 4]), 1, 0), ('Poster-knop aanwezig', int(r[5] >= 1), 1, 0)]

@case('Standaardcurve', 'Grafiek aanpassen (bewaard per grafiek)', 'Zelftest: in het venster ✎ van de standaardcurve titel, logaritmische x-as, y-bereik 0–2 en legenda rechtsonder kiezen; de keuze staat per canvas-id in lkChartEd, geldt ook bij opnieuw tekenen (de grafiek tekent anders dan zonder), en "Terug naar standaard" haalt hem weg')
def _(pg):
    pg.evaluate("localStorage.removeItem('lkChartEd'); __go('curve')"); pg.wait_for_timeout(400)
    img0 = pg.evaluate("document.getElementById('s-cv').toDataURL()")
    pg.evaluate("document.querySelector('#t-curve [data-ched]').click()"); pg.wait_for_timeout(200)
    pg.evaluate("""(()=>{ const B=document.querySelector('.lk-modal'); const set=(k,v)=>{ const el=B.querySelector('[data-k='+k+']'); el.value=v; };
      set('ti','Mijn ijklijn'); set('lx','log'); set('ymin','0'); set('ymax','2'); set('lg','br'); B.querySelector('[data-ok]').click(); })()"""); pg.wait_for_timeout(300)
    saved = pg.evaluate("JSON.stringify(JSON.parse(localStorage.getItem('lkChartEd'))['s-cv'])")
    pg.evaluate("__go('verdunning')"); pg.wait_for_timeout(200); pg.evaluate("__go('curve')"); pg.wait_for_timeout(400)  # de tool tekent opnieuw en leest de keuze uit localStorage
    img1 = pg.evaluate("document.getElementById('s-cv').toDataURL()")
    o = pg.evaluate("JSON.stringify((()=>{ const r=chEdApply(document.getElementById('s-cv'),{xmin:0,xmax:10,ymin:0,ymax:1,series:[{pts:[[1,0.1],[8,0.9]]}]}); return [r.title,r.logx,r.xmin,r.ymin,r.ymax,r.legendPos]; })())")
    pg.evaluate("document.querySelector('#t-curve [data-ched]').click()"); pg.wait_for_timeout(200)
    pg.evaluate("document.querySelector('.lk-modal [data-reset]').click()"); pg.wait_for_timeout(300)
    gone = pg.evaluate("!(JSON.parse(localStorage.getItem('lkChartEd')||'{}')['s-cv'])")
    img2 = pg.evaluate("document.getElementById('s-cv').toDataURL()")
    return [('opgeslagen', int(saved == '{"ti":"Mijn ijklijn","ymin":"0","ymax":"2","lx":"log","lg":"br"}'), 1, 0), ('opnieuw getekend: anders', int(img1 != img0), 1, 0),
            ('opties toegepast', int(o == '["Mijn ijklijn",true,0.5,0,2,"br"]'), 1, 0), ('standaard: weg', int(gone), 1, 0), ('standaard: zoals eerst', int(img2 == img0), 1, 0)]

@case('Standaardcurve', 'Aantekeningen en eerdere runs in een grafiek', 'Zelftest: in het venster ✎ een run bewaren en een tekst toevoegen, en per lkChartEd een pijl en een horizontale en verticale lijn; de grafiek tekent anders, de SVG bevat de aantekening en de runnaam, en na het weghalen is alles weer zoals eerst')
def _(pg):
    pg.evaluate("localStorage.removeItem('lkChartEd'); __go('curve')"); pg.wait_for_timeout(400)
    img0 = pg.evaluate("document.getElementById('s-cv').toDataURL()")
    pg.evaluate("document.querySelector('#t-curve [data-ched]').click()"); pg.wait_for_timeout(200)
    pg.evaluate("""(()=>{ const B=document.querySelector('.lk-modal'), r=document._cvRow=document.getElementById('s-cv')._data.rows[0]; B.querySelector('[data-rn]').value='Run A'; B.querySelector('[data-run-add]').click();
      const set=(k,v)=>{ B.querySelector('[data-a='+k+']').value=v; }; set('t','text'); set('x',String(r[1])); set('y',String(r[2])); set('s','Mijn aantekening'); B.querySelector('[data-ann-add]').click(); B.querySelector('[data-ok]').click(); })()""")
    pg.wait_for_timeout(300)
    pg.evaluate("""(()=>{ const a=JSON.parse(localStorage.getItem('lkChartEd')), e=a['s-cv'], r=document._cvRow; e.ann.push({t:'arrow',x:r[1],y:r[2],x2:r[1],y2:r[2]*1.2,s:'pijl'},{t:'hline',y:r[2],s:'grens'},{t:'vline',x:r[1],s:'loodrecht'}); localStorage.setItem('lkChartEd',JSON.stringify(a)); })()""")
    pg.evaluate("__go('verdunning')"); pg.wait_for_timeout(200); pg.evaluate("__go('curve')"); pg.wait_for_timeout(400)
    st = pg.evaluate("(()=>{ const e=JSON.parse(localStorage.getItem('lkChartEd'))['s-cv']; return [e.runs.length,e.runs[0].name,e.runs[0].pts.length>0,e.ann.map(a=>a.t).join()].join('|'); })()")
    img1 = pg.evaluate("document.getElementById('s-cv').toDataURL()")
    svg = pg.evaluate("chartSvg(document.getElementById('s-cv'))")
    pg.evaluate("localStorage.removeItem('lkChartEd'); __go('verdunning'); __go('curve')"); pg.wait_for_timeout(400)
    img2 = pg.evaluate("document.getElementById('s-cv').toDataURL()")
    return [('opgeslagen', int(st == '1|Run A|true|text,arrow,hline,vline'), 1, 0), ('opnieuw getekend: anders', int(img1 != img0), 1, 0),
            ('SVG bevat aantekening', int('Mijn aantekening' in svg and 'loodrecht' in svg), 1, 0), ('SVG bevat runnaam', int('Run A' in svg), 1, 0), ('weggehaald: zoals eerst', int(img2 == img0), 1, 0)]

@case('Statistiek', 'Boxplot, viool en punten', 'R 4.x, datasets::PlantGrowth (ctrl): quantile(weight[group=="ctrl"]) geeft 25 % 4,5500, 50 % 5,1550, 75 % 5,2925 (type 7); bw.nrd0 = 0,9·min(SD 0,5831, IQR/1,34 0,5541)·10^(−1/5) = 0,3147; geen uitschieters: de bovengrens 5,2925 + 1,5 × 0,7425 = 6,4063 ligt boven 6,11')
def _(pg):
    v = [4.17, 5.58, 5.18, 6.11, 4.50, 4.61, 5.17, 4.53, 5.33, 5.14]
    b = pg.evaluate(f"stBox({v})")
    h = pg.evaluate(f"stKde({v}).h")
    kinds = pg.evaluate(f"""(()=>{{ const c=document.createElement('canvas'); document.body.appendChild(c); const G=[{{name:'ctrl',v:{v}}},{{name:'b',v:[4.8,5.2,5.6,5.0,4.9]}}], out=[];
      for(const k of ['box','violin','dots','bar']){{ stBars(c,G,{{pairs:[{{a:'ctrl',b:'b',p:0.01}}]}},0.05,'sd',false,k); out.push(c._kind+':'+(c.width>0)); }} c.remove(); return out.join(); }})()""")
    return [('Q1', b['q1'], 4.55, 0.0005), ('mediaan', b['med'], 5.155, 0.0005), ('Q3', b['q3'], 5.2925, 0.0005),
            ('uitschieters', len(b['out']), 0, 0), ('bovenste snorhaar', b['hi'], 6.11, 0.0005), ('bandbreedte viool', h, 0.31465, 0.001)] + \
           [('vier grafiektypen getekend', int(kinds == 'box:true,violin:true,dots:true,bar:true'), 1, 0)]

@case('Figuurmaker', 'Uitkomsten in panelen', 'Zelftest: de standaardcurve (knop → Figuur onder de grafiek) en de demo-gel (→ Figuur in de Gelfoto-editor) komen in de bak (IndexedDB) als PNG van 300 dpi met SVG; het eerste paneel krijgt de curve door aanklikken, het tweede de gel; na herladen staan beide nog in hun paneel')
def _(pg):
    pg.evaluate("(async()=>{ for(const e of await figList()) await figDel(e.id); localStorage.removeItem('lkFig'); })()"); pg.wait_for_timeout(300)
    pg.evaluate("__go('curve')"); pg.wait_for_timeout(400)
    pg.evaluate("document.querySelector('#t-curve [data-fig]').click()"); pg.wait_for_timeout(1500)
    pg.evaluate("__go('gelfoto'); gfDemo(); document.getElementById('gf-tofig').click()"); pg.wait_for_timeout(1500)
    info = pg.evaluate("(async()=>{ const a=await figList(); const dpi=async b=>{ const u=new Uint8Array(await b.arrayBuffer()); for(let i=8;i<u.length-21;i++) if(u[i]===0x70&&u[i+1]===0x48&&u[i+2]===0x59&&u[i+3]===0x73) return Math.round(((u[i+4]<<24)|(u[i+5]<<16)|(u[i+6]<<8)|u[i+7])*0.0254); return 0; }; return [a.length, a.every(e=>/<svg[\\s>]/.test(e.svg||'')), await dpi(a[0].png)]; })()")
    pg.evaluate("__go('figuur')"); pg.wait_for_timeout(500)
    pg.evaluate("(()=>{ const it=document.querySelectorAll('#fig-tray .fig-item'), sl=document.querySelectorAll('.fig-slot'); it[0].click(); sl[0].click(); it[1].click(); sl[1].click(); })()"); pg.wait_for_timeout(300)
    pg.reload(); pg.wait_for_timeout(1200); pg.evaluate(HELPERS)
    placed = pg.evaluate("document.querySelectorAll('.fig-slot img').length")
    pg.evaluate("(async()=>{ for(const e of await figList()) await figDel(e.id); localStorage.removeItem('lkFig'); })()"); pg.wait_for_timeout(300)
    return [('twee uitkomsten in de bak', info[0], 2, 0), ('elk met SVG', int(info[1]), 1, 0), ('PNG op 300 dpi', info[2], 300, 0.01), ('na herladen in de panelen', placed, 2, 0)]

@case('Figuurmaker', 'Letters en export op 600 dpi', 'Rekentest: 183 mm (Nature, twee kolommen) bij 600 dpi = 183 / 25,4 × 600 = 4323 beeldpunten breed; twee panelen naast elkaar met 2 mm tussenruimte (47 px) en letters A en B; de PNG draagt 600 dpi in pHYs, de PDF is één pagina van 183 mm breed met de figuur als afbeelding, de SVG is geldige XML met de letters als tekst')
def _(pg):
    pg.evaluate("(async()=>{ for(const e of await figList()) await figDel(e.id); localStorage.removeItem('lkFig'); })()"); pg.wait_for_timeout(300)
    pg.evaluate("__go('curve')"); pg.wait_for_timeout(400); pg.evaluate("document.querySelector('#t-curve [data-fig]').click()"); pg.wait_for_timeout(1500)
    pg.evaluate("__go('gelfoto'); gfDemo(); document.getElementById('gf-tofig').click()"); pg.wait_for_timeout(1500)
    pg.evaluate("__go('figuur')"); pg.wait_for_timeout(500)
    pg.evaluate("(()=>{ __set('fig-lay','1x2'); __set('fig-w','183'); __set('fig-dpi','600'); __set('fig-let','A'); __set('fig-gap','2'); })()"); pg.wait_for_timeout(300)
    pg.evaluate("(()=>{ const it=document.querySelectorAll('#fig-tray .fig-item'), sl=document.querySelectorAll('.fig-slot'); it[0].click(); sl[0].click(); it[1].click(); sl[1].click(); })()"); pg.wait_for_timeout(600)
    r = pg.evaluate("""(async()=>{ const v=window.__figVm, {L,c}=await v.build(); const b=await new Promise(r=>c.toBlob(r,'image/png')), png=pngDpi(new Uint8Array(await b.arrayBuffer()),600);
      let dpi=0; for(let i=8;i<png.length-12;i++) if(png[i]===0x70&&png[i+1]===0x48&&png[i+2]===0x59&&png[i+3]===0x73){ dpi=Math.round(((png[i+4]<<24)|(png[i+5]<<16)|(png[i+6]<<8)|png[i+7])*0.0254); break; }
      const pdf=new Uint8Array(await (await figPdf(c,183)).arrayBuffer()), head=new TextDecoder().decode(pdf.slice(0,8)), tail=new TextDecoder().decode(pdf.slice(-6));
      const txt=new TextDecoder('latin1').decode(pdf.slice(0,600)), mb=(txt.match(/MediaBox \[0 0 ([\d.]+)/)||[])[1];
      const svgs=v.cells.map(id=>(id&&v.byId[id]&&v.byId[id].svg)||null), svg=figSvg(L,svgs,[],183), d=new DOMParser().parseFromString(svg,'image/svg+xml');
      const lets=[...d.querySelectorAll(':scope > text')].map(t=>t.textContent).join();
      return [L.W, L.cells[1].x-L.cells[0].x-L.cells[0].w, dpi, head, tail.trim(), +mb, d.getElementsByTagName('parsererror').length, lets]; })()""")
    pg.evaluate("(async()=>{ for(const e of await figList()) await figDel(e.id); localStorage.removeItem('lkFig'); })()"); pg.wait_for_timeout(300)
    return [('breedte (px)', r[0], 4323, 0), ('tussenruimte (px)', r[1], 47, 0.03), ('PNG-dpi', r[2], 600, 0), ('PDF-kop', int(r[3] == '%PDF-1.4' and r[4] == '%%EOF'), 1, 0),
            ('PDF-breedte (mm)', r[5] / 72 * 25.4, 183, 0.001), ('SVG geldig', int(r[6] == 0), 1, 0), ('letters A en B', int(r[7] == 'A,B'), 1, 0)]

@case('Verdunning', 'Methodezin, antwoordcontrole en naar het rapport', 'Zelftest op het voorbeeld 50X TAE naar 500 mL 1X (Bio-Rad Bulletin 6205: 10 mL stock): de methodezin noemt 50 X, 1 X, 10 mL en 500 mL; 10 en 10,05 mL zijn goed (binnen 1 %), 12 mL niet; "→ Rapport" opent het rapport met Verdunning vooraan en de methodezin staat erin')
def _(pg):
    pg.evaluate("__go('verdunning');__set('d-c1u','X');__set('d-c2u','X');__set('d-c1','50');__set('d-c2','1');__set('d-v1','');__set('d-v2u','mL');__set('d-v1u','mL');__set('d-v2','500')"); pg.wait_for_timeout(200)
    m = pg.evaluate("document.querySelector('#t-verdunning .lk-method').textContent")
    def chk(v):
        pg.evaluate(f"const e=document.querySelector('#t-verdunning [data-check]'); e.value={v!r}; e.dispatchEvent(new Event('input',{{bubbles:true}}))"); pg.wait_for_timeout(100)
        return pg.evaluate("(document.querySelector('#t-verdunning [data-verdict]')||{dataset:{}}).dataset.verdict")
    v = [chk('10'), chk('10,05'), chk('12')]
    pg.evaluate("document.querySelector('#t-verdunning [data-torep]').click()"); pg.wait_for_timeout(400)
    rep = pg.evaluate("[location.hash, window.__rpVm.sel[0], window.__rpVm.html().includes('door 10 mL stock aan te vullen tot 500 mL')]")
    pg.evaluate("__go('verdunning')")
    return [('methodezin', int(all(x in m for x in ('50 X', '1 X', '10 mL', '500 mL'))), 1, 0), ('10 mL goed', int(v[0] == 'ok'), 1, 0), ('10,05 mL goed', int(v[1] == 'ok'), 1, 0),
            ('12 mL fout', int(v[2] == 'bad'), 1, 0), ('rapport geopend met Verdunning', int(rep[0] == '#report' and rep[1] == 'verdunning'), 1, 0), ('methodezin in het rapport', int(rep[2]), 1, 0)]

@case('Verdunning', 'Uitkomst in een andere eenheid en met meer cijfers', 'Zelftest op 50X TAE naar 500 mL 1X (Bio-Rad Bulletin 6205: 10 mL stock): de uitkomst 10 mL is 10000 µL en 0,01 L; in µL is 10000 goed en 10 fout; 1 mM uit 3 mM in 1 mL vraagt 0,3333 mL, met meer cijfers 0,333333')
def _(pg):
    pg.evaluate("__go('verdunning');__set('d-c1u','X');__set('d-c2u','X');__set('d-c1','50');__set('d-c2','1');__set('d-v1','');__set('d-v2u','mL');__set('d-v1u','mL');__set('d-v2','500')"); pg.wait_for_timeout(200)
    q = lambda: pg.evaluate("document.querySelector('#t-verdunning [data-answer]').textContent")
    def unit(u): pg.evaluate(f"const e=document.querySelector('#t-verdunning [data-unit]'); e.value={u!r}; e.dispatchEvent(new Event('change',{{bubbles:true}}))"); pg.wait_for_timeout(100)
    def chk(v):
        pg.evaluate(f"const e=document.querySelector('#t-verdunning [data-check]'); e.value={v!r}; e.dispatchEvent(new Event('input',{{bubbles:true}}))"); pg.wait_for_timeout(100)
        return pg.evaluate("(document.querySelector('#t-verdunning [data-verdict]')||{dataset:{}}).dataset.verdict")
    n = lambda: pg.evaluate("__n(document.querySelector('#t-verdunning [data-answer]').textContent)")
    ml = n(); unit('µL'); ul = n(); v = [chk('10000'), chk('10')]; unit('L'); l = n(); unit('mL'); chk('')
    pg.evaluate("__set('d-c1u','mM');__set('d-c2u','mM');__set('d-c1','3');__set('d-c2','1');__set('d-v2','1')"); pg.wait_for_timeout(200)
    a4 = q(); pg.evaluate("document.querySelector('#t-verdunning [data-more]').click()"); pg.wait_for_timeout(100); a10 = q()
    pg.evaluate("document.querySelector('#t-verdunning [data-more]').click()")
    return [('uitkomst (mL)', ml, 10, 0), ('in µL', ul, 10000, 0), ('in L', l, 0.01, 0), ('10000 µL goed', int(v[0] == 'ok'), 1, 0), ('10 µL fout', int(v[1] == 'bad'), 1, 0),
            ('4 cijfers', int(a4 == '0,3333'), 1, 0), ('meer cijfers', int(a10 == '0,333333'), 1, 0)]

@case('Verdunning', 'Batch: monsters naar 10 ng/µL in 20 µL', 'C₁V₁ = C₂V₂ per regel, met de hand: 50 ng/µL → 4 µL stock + 16 µL; 20 ng/µL → 10 + 10 µL; 0,04 mg/mL (= 40 ng/µL) → 5 + 15 µL; 5 ng/µL ligt onder C₂; een regel zonder getal wordt gemeld')
def _(pg):
    pg.evaluate("__go('verdunning');__set('d-mode','batch')"); pg.wait_for_timeout(100)
    pg.evaluate("__set('d-c2u','ng/µL');__set('d-c2','10');__set('d-v2u','µL');__set('d-v2','20');"
                "__set('d-batch','A\\t50\\nB\\t20 ng/µL\\nC 0,04 mg/mL\\nD\\t5\\nE\\tonbekend')"); pg.wait_for_timeout(200)
    c = pg.evaluate("[...document.querySelectorAll('#d-btbl tbody tr')].map(tr=>[...tr.cells].map(td=>__n(__el(td))))")
    cls = pg.evaluate("[...document.querySelectorAll('#d-btbl tbody tr')].map(tr=>tr.className)")
    pg.evaluate("__set('d-mode','een')"); pg.wait_for_timeout(100)
    return [('A stock (µL)', c[0][2], 4, 1e-9), ('A oplosmiddel (µL)', c[0][3], 16, 1e-9), ('B stock (µL)', c[1][2], 10, 1e-9), ('C stock (µL)', c[2][2], 5, 1e-9),
            ('C oplosmiddel (µL)', c[2][3], 15, 1e-9), ('D onder C₂', int(cls[3] == 'warn'), 1, 0), ('E gemeld', int(cls[4] == 'bad'), 1, 0), ('vijf regels', len(c), 5, 0)]

@case('Verdunning', 'Onzekerheid doorrekenen', 'JCGM 100:2008 (GUM) vgl. (12), met de hand: V₁ = C₂V₂/C₁ = 10 mL met u_r 1 % (C₁ 50 ± 0,5 X), 0,5 % (C₂ 1 ± 0,005 X) en 0,5 % (V₂ 500 ± 2,5 mL) → u_r = √1,5 % = 1,225 %, U (k = 2) = 0,245 mL = 245 µL')
def _(pg):
    pg.evaluate("__go('verdunning');__set('d-mode','een')"); pg.wait_for_timeout(100)
    pg.evaluate("__set('d-c1u','X');__set('d-c2u','X');__set('d-c1','50');__set('d-c2','1');__set('d-v1','');__set('d-v2u','mL');__set('d-v1u','mL');__set('d-v2','500');"
                "__set('u-d-c1','0,5');__set('u-d-c2','0,005');__set('u-d-v2','2,5')"); pg.wait_for_timeout(200)
    U = lambda: pg.evaluate("__n(document.querySelector('#t-verdunning [data-unc]').textContent)")
    ml = U(); pg.evaluate("const e=document.querySelector('#t-verdunning [data-unit]'); e.value='µL'; e.dispatchEvent(new Event('change',{bubbles:true}))"); pg.wait_for_timeout(100); ul = U()
    pg.evaluate("const e=document.querySelector('#t-verdunning [data-unit]'); e.value='mL'; e.dispatchEvent(new Event('change',{bubbles:true}));__set('u-d-c1','');__set('u-d-c2','');__set('u-d-v2','')"); pg.wait_for_timeout(100)
    gone = pg.evaluate("!document.querySelector('#t-verdunning [data-unc]')")
    return [('U in mL (k = 2, 2 cijfers)', ml, 0.245, 0.03), ('U in µL (k = 2, 2 cijfers)', ul, 245, 0.03), ('zonder ± geen U', int(gone), 1, 0)]

@case('Centrifuge', 'Onzekerheid doorrekenen', 'JCGM 100:2008 (GUM) vgl. (12) op RCF = 1,118·10⁻⁵·r·rpm² (Thermo Tech Tip #40): r 7 ± 0,07 cm en 5000 ± 50 rpm (elk 1 %) → u_r = √(1² + 2²) % = 2,236 %, U (k = 2) = 87,5 × g; terug van 1957 ± 19,57 × g: u_r(rpm) = √(0,5² + 0,5²) % → U = 70,7 rpm')
def _(pg):
    pg.evaluate("__go('centrifuge');__set('z-r','7');__set('z-rpm','5000');__set('z-ur','0,07');__set('z-un','50')"); pg.wait_for_timeout(200)
    U = lambda: pg.evaluate("__n(document.querySelector('#t-centrifuge [data-unc]').textContent)")
    g = U(); pg.evaluate("__set('z-g','1957');__set('z-un','19,57')"); pg.wait_for_timeout(200); rpm = U()
    pg.evaluate("__set('z-ur','');__set('z-un','');__set('z-rpm','13000')")
    return [('U (× g, k = 2, 2 cijfers)', g, 87.5, 0.03), ('U (rpm, k = 2, 2 cijfers)', rpm, 2 * 5000 * (0.5 ** 0.5) / 100, 0.03)]

def _xl(pg, tool):
    """S96 deel 3: klik "Kopieer met formules" (klembord onderschept) en reken het blad na zoals Excel:
    de B-cellen invullen, ^ is machtsverheffen. Geeft de rijen en de waarde van elke formulerij."""
    import re
    pg.evaluate("navigator.clipboard.writeText=async t=>{window.__clip=t}; window.__clip=''")
    pg.evaluate(f"document.querySelector('#t-{tool} [data-xl-formula]').click()"); pg.wait_for_timeout(150)
    rows = [r.split('\t') for r in pg.evaluate("window.__clip").split('\r\n')]
    def ev(i):
        v = rows[i][1]
        if not v.startswith('='): return float(v.replace(',', '.'))
        e = re.sub(r'(\d),(\d)', r'\1.\2', v[1:]).replace('^', '**')
        e = re.sub(r'B(\d+)', lambda m: '(' + repr(ev(int(m.group(1)) - 1)) + ')', e)
        assert re.fullmatch(r'[\d.eE+\-*/() ]+', e), e
        return eval(e)
    return rows, [ev(i) for i, r in enumerate(rows) if r[1].startswith('=')]

@case('Verdunning', 'Excel met formules', 'Het gekopieerde blad nagerekend zoals Excel: 50X naar 500 mL 1X geeft =B3*B4/B2 = 10 mL (Bio-Rad Bulletin 6205); 1 M naar 50 mM in 100 mL met V₁ in µL geeft 5000 µL (C₁V₁ = C₂V₂)')
def _(pg):
    pg.evaluate("__go('verdunning');__set('d-c1u','X');__set('d-c2u','X');__set('d-c1','50');__set('d-c2','1');__set('d-v1','');__set('d-v2u','mL');__set('d-v1u','mL');__set('d-v2','500')"); pg.wait_for_timeout(200)
    rows, a = _xl(pg, 'verdunning')
    pg.evaluate("__set('d-c1u','M');__set('d-c2u','mM');__set('d-c1','1');__set('d-c2','50');__set('d-v2','100');__set('d-v1u','µL')"); pg.wait_for_timeout(200)
    _, b = _xl(pg, 'verdunning')
    pg.evaluate("__set('d-v1u','mL')")
    return [('formule =B3*B4/B2', int(rows[-1][1] == '=B3*B4/B2'), 1, 0), ('V₁ uit het blad (mL)', a[0], 10, 1e-9), ('V₁ uit het blad (µL)', b[0], 5000, 1e-9)]

@case('Centrifuge', 'Excel met formules', 'Thermo Scientific Tech Tip #40: 5000 rpm, r = 7 cm → 1957 × g; het gekopieerde blad nagerekend zoals Excel, en terug van 1957 × g naar 5000 rpm')
def _(pg):
    pg.evaluate("__go('centrifuge');__set('z-r','7');__set('z-rpm','5000')"); pg.wait_for_timeout(200)
    _, g = _xl(pg, 'centrifuge')
    pg.evaluate("__set('z-g','1957')"); pg.wait_for_timeout(200)
    _, rpm = _xl(pg, 'centrifuge')
    return [('× g uit het blad', g[0], 1957, 0.001), ('rpm uit het blad', rpm[0], 5000, 0.001)]

@case('Oplossing & buffer', 'Excel met formules', 'Cold Spring Harbor Protocols, PBS (8 g NaCl, 0,2 g KCl, 1,44 g Na₂HPO₄, 0,24 g KH₂PO₄): de massa per component in het gekopieerde blad nagerekend zoals Excel')
def _(pg):
    pg.evaluate("__go('oplossing');__set('o-v','1');__set('o-vu','L');__set('o-preset','pbs')"); pg.wait_for_timeout(200)
    _, g = _xl(pg, 'oplossing')
    return [('NaCl (g)', g[0], 8.0, 0.01), ('KCl (g)', g[1], 0.2, 0.02), ('Na₂HPO₄ (g)', g[2], 1.44, 0.02), ('KH₂PO₄ (g)', g[3], 0.24, 0.03)]

@case('Centrifuge', 'rpm → × g', 'Thermo Scientific Tech Tip #40: 5000 rpm, r = 7 cm → 1957 × g')
def _(pg):
    pg.evaluate("__go('centrifuge');__set('z-r','7');__set('z-rpm','5000')")
    return [('× g', pg.evaluate("__big('#z-out')"), 1957, 0.001)]

@case('Centrifuge', '× g → rpm', 'CASRAI: 4000 × g, r = 10,5 cm → 5837 rpm')
def _(pg):
    pg.evaluate("__go('centrifuge');__set('z-r','10,5');__set('z-g','4000')")
    return [('rpm', pg.evaluate("__big('#z-out')"), 5837, 0.001)]

@case('Centrifuge', 'Rotorbalans', 'Som van de plaatsvectoren = 0: opgebouwd uit gelijkmatige p-hoeken met p | n (n = 12, k = 5 → 2 + 3; n = 6, k = 1 en k = 5 kunnen niet)')
def _(pg):
    f = lambda n, k: pg.evaluate(f"(()=>{{const s=balanceSet({n},{k});if(!s)return 0;const x=s.reduce((a,i)=>a+Math.cos(2*Math.PI*i/{n}),0),y=s.reduce((a,i)=>a+Math.sin(2*Math.PI*i/{n}),0);return s.length=={k}&&Math.hypot(x,y)<1e-9?1:-1}})()")
    return [('n=12 k=5 gebalanceerd', f(12, 5), 1, 0), ('n=6 k=1 niet', f(6, 1), 0, 0), ('n=6 k=5 niet', f(6, 5), 0, 0),
            ('n=6 k=4 gebalanceerd', f(6, 4), 1, 0), ('n=24 k=7 gebalanceerd', f(24, 7), 1, 0)]


# ---------------- Transformatie ----------------
def _tf(pg, lv, vng, used, tot, rows):
    pg.evaluate(f"""__go('transf');__set('tf-range','1-100000');__set('tf-lv','{lv}');__set('tf-vng','{vng}');__set('tf-used','{used}');__set('tf-tot','{tot}');
      __tbl('tf-tbl',{rows!r},'transf');""")
    return pg.evaluate("__big('#tf-out')")

@case('Transformatie', 'Rekenvoorbeeld iGEM', 'iGEM Troubleshooting Transformations: 1 µL van 0,05 ng/µL, 100 van 1000 µL uitgeplaat, 250 kolonies → 5 × 10⁷ kve/µg')
def _(pg):
    return [('kve/µg', _tf(pg, 1, 0.05, 1, 1000, [['test', 100, 0, 250]]), 5e7, 0.001)]

@case('Transformatie', 'Rekenvoorbeeld NEB', 'NEB FAQ C2925: 100 pg pUC19, 100 van 1000 µL uitgeplaat, 20 kolonies → 2 × 10⁶ kve/µg')
def _(pg):
    return [('kve/µg', _tf(pg, 1, 0.1, 1, 1000, [['test', 100, 0, 20]]), 2e6, 0.001)]

@case('Transformatie', 'Rekenvoorbeeld OriGene', 'OriGene, transformatieprotocol: 20 pg pUC19, 5 µL van 1 mL uitgeplaat, 40 kolonies → 4 × 10⁸ kve/µg')
def _(pg):
    return [('kve/µg', _tf(pg, 1, 0.02, 1, 1000, [['test', 5, 0, 40]]), 4e8, 0.001)]

# ---------------- Statistiek ----------------
SLEEP_A = '0,7 -1,6 -0,2 -1,2 -0,1 3,4 3,7 0,8 0,0 2,0'
SLEEP_B = '1,9 0,8 1,1 0,1 -0,1 4,4 5,5 1,6 4,6 3,4'
def _st(pg, test, a='', b='', side='2', mu='0', alpha='0.05'):
    pg.evaluate(f"""__go('stat');__set('st-alpha','{alpha}');__set('st-side','{side}');__set('st-mu','{mu}');__set('st-a',{a!r});__set('st-b',{b!r});__set('st-test','{test}');""")
    big = pg.evaluate("__big('#st-out')")
    p = pg.evaluate("(()=>{ const li=[...document.querySelectorAll('#st-out li')].find(l=>l.textContent.includes('p-waarde')); return li?__n(li.textContent.split('=')[1]):NaN; })()")
    return big, p

@case('Statistiek', 'Gepaarde t-toets, slaapdata', 'Student (1908), Cushny & Peebles; R: t.test(paired=TRUE) → t = −4,0621, p = 0,002833')
def _(pg):
    t, p = _st(pg, 'tp', SLEEP_A, SLEEP_B)
    return [('t', t, -4.0621, 0.001), ('p', p, 0.002833, 0.01)]

@case('Statistiek', 'F-toets + t-toets, twee groepen', 'Slaapdata; R: var.test → F = 0,7983 (1/F = 1,2526), p = 0,7427; t.test(var.equal=TRUE) → t = −1,8608, df 18, p = 0,07919')
def _(pg):
    t, p = _st(pg, 't2', SLEEP_A, SLEEP_B)
    F = pg.evaluate("__n([...document.querySelectorAll('#st-out li')][0].textContent.split('=').slice(-3)[0])")
    return [('F', F, 1/0.7983, 0.002), ('t', t, -1.8608, 0.001), ('p', p, 0.07919, 0.01)]

@case('Statistiek', 't-toets, één steekproef', 'Slaapdata middel 1 tegen 0; referentie SciPy ttest_1samp: t = 1,3257, p = 0,2176')
def _(pg):
    from scipy import stats
    r = stats.ttest_1samp([0.7,-1.6,-0.2,-1.2,-0.1,3.4,3.7,0.8,0.0,2.0], 0)
    t, p = _st(pg, 't1', SLEEP_A)
    return [('t', t, r.statistic, 0.001), ('p', p, r.pvalue, 0.01)]

@case('Statistiek', 'Wilcoxon-rangtekentoets', 'Hollander & Wolfe (depressiescores, R-voorbeeld wilcox.test): V = 40; tweezijdig p = 0,03906')
def _(pg):
    x = '1,83 0,50 1,62 2,48 1,68 1,88 1,55 3,06 1,30'; y = '0,878 0,647 0,598 2,05 1,06 1,29 1,06 3,14 1,29'
    T, p = _st(pg, 'wil', x, y)
    return [('T = min(W₊, W₋)', T, 5, 0.0001), ('p', p, 0.03906, 0.01)]

@case('Statistiek', 'Wilcoxon kritieke waarden', 'Tabellenboek Statistiek, Bijlage 11 (tweezijdig, α = 0,05): n = 6 → 0, 8 → 3, 10 → 8, 12 → 13, 15 → 25')
def _(pg):
    v = pg.evaluate("[6,8,10,12,15].map(n=>wilcoxCrit(n,0.025))")
    return [(f'n = {n}', a, e, 0.0001) for n, a, e in zip([6,8,10,12,15], v, [0,3,8,13,25])]

@case('Statistiek', 'χ²-aanpassingstoets, Mendel', 'Mendel (1866), erwten 315/108/101/32 tegen 9:3:3:1: χ² = 0,470, df 3; SciPy chisquare p = 0,9254')
def _(pg):
    pg.evaluate("__go('stat');__set('st-obs','315 108 101 32');__set('st-exp','9 3 3 1');__set('st-test','chi')")
    c = pg.evaluate("__big('#st-out')")
    p = pg.evaluate("__n([...document.querySelectorAll('#st-out li')].find(l=>l.textContent.includes('p-waarde')).textContent.split('=')[1])")
    return [('χ²', c, 0.4700, 0.002), ('p', p, 0.9254, 0.002)]

@case('Statistiek', 'Grubbs, uitbijter', 'NIST/SEMATECH e-Handbook 1.3.5.17.1 (8 uraniummetingen): G = 2,4687; tabel 10 n = 8 → 2,126')
def _(pg):
    pg.evaluate("__go('stat');__set('st-alpha','0.05');__set('st-a','199,31 199,53 200,19 200,82 201,92 201,95 202,18 245,57');__set('st-b','');__set('st-test','desc')")
    G = pg.evaluate("__n([...document.querySelectorAll('#st-desc tr')].find(r=>r.cells[0].textContent.startsWith('Grubbs G (')).cells[1].textContent)")
    Gc = pg.evaluate("__n([...document.querySelectorAll('#st-desc tr')].find(r=>r.cells[0].textContent.startsWith('Grubbs Gkrit')).cells[1].textContent)")
    return [('G', G, 2.4687, 0.0005), ('G krit', Gc, 2.126, 0.0001)]

@case('Statistiek', 'Grubbs, kritieke waarde berekend', 'Formule NIST 1.3.5.17.1 tegen Tabellenboek Bijlage 10 (n = 3–10, α = 0,05; tabel op 3 decimalen, n = 3 exact 1,1543)')
def _(pg):
    v = pg.evaluate("[3,4,5,6,7,8,9,10].map(n=>{ const t=tinv(1-0.05/(2*n),n-2); return (n-1)/Math.sqrt(n)*Math.sqrt(t*t/(n-2+t*t)); })")
    return [(f'n = {n}', a, e, 0.001) for n, a, e in zip(range(3,11), v, [1.155,1.481,1.715,1.887,2.020,2.126,2.215,2.290])]

@case('Statistiek', 'Dixon Q-toets', 'Wikipedia, Dixon’s Q test (10 waarden): Q = 0,455 < 0,466 bij 95% → geen uitbijter')
def _(pg):
    pg.evaluate("__go('stat');__set('st-a','0,189 0,167 0,187 0,183 0,186 0,182 0,181 0,184 0,181 0,177');__set('st-b','');__set('st-test','desc')")
    Q = pg.evaluate("__n([...document.querySelectorAll('#st-desc tr')].find(r=>r.cells[0].textContent.startsWith('Dixon Q (')).cells[1].textContent)")
    out = pg.evaluate("[...document.querySelectorAll('#st-desc tr')].find(r=>r.cells[0].textContent.startsWith('Dixon: uitbijter')).cells[1].textContent.trim()")
    return [('Q', Q, 0.4545, 0.002), ('uitbijter (0 = nee)', 0 if out=='geen' else 1, 0, 0)]

@case('Statistiek', 'Normaliteit (Lilliefors D)', 'Slaapdata middel 1; referentie statsmodels.stats.diagnostic.lilliefors')
def _(pg):
    from statsmodels.stats.diagnostic import lilliefors
    D, _p = lilliefors([0.7,-1.6,-0.2,-1.2,-0.1,3.4,3.7,0.8,0.0,2.0], dist='norm', pvalmethod='table')
    pg.evaluate(f"__go('stat');__set('st-a','{SLEEP_A}');__set('st-b','');__set('st-test','desc')")
    v = pg.evaluate("__n([...document.querySelectorAll('#st-desc tr')].find(r=>r.cells[0].textContent.startsWith('Normaliteit')).cells[1].textContent)")
    return [('D', v, D, 0.003)]

@case('Statistiek', 't-verdeling, kritieke waarden', 'Tabellenboek Statistiek, Bijlage 4 (tweezijdig α = 0,05): df 1 → 12,706; 5 → 2,571; 10 → 2,228; 30 → 2,042')
def _(pg):
    v = pg.evaluate("[1,5,10,30].map(d=>tinv(0.975,d))")
    return [(f'df {d}', a, e, 0.0005) for d, a, e in zip([1,5,10,30], v, [12.706,2.571,2.228,2.042])]



@case('Statistiek', 'One-way ANOVA + Tukey', 'R-dataset PlantGrowth (Dobson 1983); R aov/TukeyHSD: F = 4,846, p = 0,01591; trt2 − trt1 = 0,865 [0,174; 1,556], p = 0,012; trt1 − ctrl p = 0,391; trt2 − ctrl p = 0,198')
def _(pg):
    pg.evaluate("__go('stat');__set('st-alpha','0.05');__set('st-test','anova')")
    F = pg.evaluate("__big('#st-out')")
    p = pg.evaluate("__n([...document.querySelectorAll('#st-out li')].find(l=>l.textContent.includes('p-waarde')).textContent.split('=')[1])")
    rows = pg.evaluate("[...document.querySelectorAll('#st-tukey tbody tr')].map(r=>[__n(r.cells[1].textContent),__n(r.cells[2].textContent.split('–')[0]),__n(r.cells[2].textContent.split('–')[1]),__n(r.cells[3].textContent)])")
    return [('F', F, 4.846, 0.001), ('p', p, 0.01591, 0.01), ('trt1 − ctrl p', rows[0][3], 0.391, 0.01), ('trt2 − ctrl p', rows[1][3], 0.198, 0.01),
            ('trt2 − trt1 verschil', rows[2][0], 0.865, 0.001), ('trt2 − trt1 BI onder', rows[2][1], 0.174, 0.01), ('trt2 − trt1 BI boven', rows[2][2], 1.556, 0.005), ('trt2 − trt1 p', rows[2][3], 0.012, 0.03)]

@case('Statistiek', 'Significantiesterren op staafgrafiek', 'GraphPad Prism "asterisks": * p<0,05, ** p<0,01, *** p<0,001, **** p<0,0001, anders ns; PlantGrowth Tukey (R TukeyHSD): alleen trt2 − trt1 p = 0,012 → "*", de andere twee p = 0,391 en 0,198 → "ns"')
def _(pg):
    pg.evaluate("__go('stat');__set('st-alpha','0.05');__set('st-test','anova');__set('st-ns',false)"); pg.wait_for_timeout(200)
    a = pg.evaluate("document.getElementById('stb-cv')._sig.map(q=>q.label)")
    pg.evaluate("__set('st-ns',true)"); pg.wait_for_timeout(200)
    b = pg.evaluate("document.getElementById('stb-cv')._sig.map(q=>q.label).sort()")
    th = pg.evaluate("[0.04,0.005,0.0005,0.00005,0.2].map(p=>stStars(p,0.05))")
    pg.evaluate("__set('st-ns',false)")
    return [('zonder ns: aantal', len(a), 1, 0), ('zonder ns: label "*"', int(a == ['*']), 1, 0),
            ('met ns: labels', int(b == ['*', 'ns', 'ns']), 1, 0),
            ('drempels', int(th == ['*', '**', '***', '****', 'ns']), 1, 0)]

@case('Statistiek', 'Foutbalk SEM en 95%-BI (staafgrafiek)', 'Handberekening: groep A = 10, 12, 14 → gemiddelde 12, SD 2, SEM 2/√3 = 1,1547, t(0,975; 2) = 4,3027 → BI-halfbreedte 4,9683; groep B = 20, 22, 24, 26 → SD 2,5820, SEM 1,2910, t(0,975; 3) = 3,1824 → BI 4,1085')
def _(pg):
    pg.evaluate("__go('stat');__set('st-alpha','0.05');__set('st-groups','A: 10 12 14\\nB: 20 22 24 26');__set('st-test','anova')")
    out = []
    for e, ha, hb in [('sd', 2, 2.5820), ('sem', 1.1547, 1.2910), ('ci', 4.9683, 4.1085)]:
        pg.evaluate(f"__set('st-err','{e}')"); pg.wait_for_timeout(200)
        h = pg.evaluate("document.getElementById('stb-cv')._err.half")
        out += [(f'{e} A', h[0], ha, 0.001), (f'{e} B', h[1], hb, 0.001)]
    return out

@case('Statistiek', 'Tukey, studentized range', 'SciPy studentized_range.ppf(0,95; k, df) als referentie')
def _(pg):
    from scipy.stats import studentized_range
    out = []
    for k, df in [(3, 27), (4, 12), (5, 30)]:
        out.append((f'q krit k={k}, df={df}', pg.evaluate(f"qtukey(0.95,{k},{df})"), studentized_range.ppf(0.95, k, df), 0.003))
    return out

@case('Standaardcurve', 'LOD en LOQ (lineair)', 'ICH Q2(R2): LOD = 3,3·σ/S, LOQ = 10·σ/S met σ = reststandaardafwijking; referentie NumPy polyfit op dezelfde punten')
def _(pg):
    import numpy as np
    X = [0, 0, 5, 5, 10, 10, 20, 20, 40, 40]; Y = [0.002, 0.006, 0.101, 0.094, 0.197, 0.205, 0.389, 0.402, 0.811, 0.796]
    b, a = np.polyfit(X, Y, 1); res = np.array(Y) - (a + b*np.array(X)); s = np.sqrt((res**2).sum()/(len(X)-2))
    pg.evaluate("""__go('curve');__set('s-preset','leeg');__set('s-model','lin');__set('s-blank',false);__set('s-logx',false);
      __tbl('s-std',[[0,0.002,0.006],[5,0.101,0.094],[10,0.197,0.205],[20,0.389,0.402],[40,0.811,0.796]],'curve');""")
    lod = pg.evaluate("__kv('#s-res','LOD')"); loq = pg.evaluate("__kv('#s-res','LOQ')")
    return [('LOD', lod, 3.3*s/b, 0.005), ('LOQ', loq, 10*s/b, 0.005)]

# ---------------- Protocollen ----------------
@case('Verdunningsschema', '1:10-reeks, 1 mL per buis', 'C₁V₁ = C₂V₂: overdracht V/f = 100 µL, verdunningsmiddel 900 µL; 6 buizen → 10⁻⁶')
def _(pg):
    pg.evaluate("__go('pverd');__set('pv-f','10');__set('pv-v','1000');__set('pv-n','6');__set('pv-c0','1e9')")
    return [('overdracht (µL)', pg.evaluate("__kv('#pv-out','Overdracht')"), 100, 0.0001), ('verdunningsmiddel (µL)', pg.evaluate("__kv('#pv-out','Verdunningsmiddel per')"), 900, 0.0001)]

@case('Pipetteerschema', 'PCR: water aanvullen en mastermix', 'C₁V₁ = C₂V₂: buffer 10X→1X = 2,5 µL, dNTP 10→0,2 mM = 0,5 µL, primers 10→0,4 µM = 1 µL; water 25 − (2,5 + 0,5 + 1 + 1 + 0,125 + 1) = 18,875 µL; mastermix 4 buizen + 10% = 4,4 × 18,875 = 83,05 µL')
def _(pg):
    pg.evaluate("localStorage.removeItem('labkit:v1:proto')")
    pg.reload(); pg.wait_for_timeout(600); pg.evaluate(HELPERS)
    pg.evaluate("__go('ppip');__set('pp-tot','25');__set('pp-mm','1');__set('pp-marge','10')")
    d = pg.evaluate("(()=>{ const D=document.getElementById('pp-cv')._data, h=D.head, r=D.rows.find(r=>/^Water/.test(r[0])), b=D.rows.find(r=>/buffer/.test(r[0])); return [r[h.indexOf('Monster 1')], r[h.indexOf('NTC')], r[h.findIndex(x=>/^Mastermix/.test(x))], b[h.indexOf('Monster 1')]]; })()")
    return [('water per buis (µL)', d[0], 18.875, 0.0001), ('water NTC (µL)', d[1], 19.875, 0.0001), ('water mastermix (µL)', d[2], 83.05, 0.001), ('buffer 10X→1X (µL)', d[3], 2.5, 0.0001)]

@case('Pipetteerschema', 'BSA-standaardreeks uit eindconcentraties', 'Pierce BCA-handleiding (2000 µg/mL stock): V = C × 100 µL / 2000; 1500 µg/mL → 75 µL BSA + 25 µL verdunningsmiddel; 125 µg/mL → 6,25 µL')
def _(pg):
    pg.evaluate("__go('ppip');document.getElementById('pp-preset').value='bca';document.getElementById('pp-load').click()")
    d = pg.evaluate("(()=>{ const D=document.getElementById('pp-cv')._data, h=D.head, b=D.rows.find(r=>/^BSA/.test(r[0])), w=D.rows.find(r=>/^Verdunningsmiddel/.test(r[0])); return [b[h.indexOf('B')], w[h.indexOf('B')], b[h.indexOf('G')]]; })()")
    return [('BSA voor 1500 µg/mL (µL)', d[0], 75, 0.0001), ('verdunningsmiddel (µL)', d[1], 25, 0.0001), ('BSA voor 125 µg/mL (µL)', d[2], 6.25, 0.0001)]

@case('PCR-programma', 'Looptijd', '2:00 + 35 × (0:30 + 0:30 + 1:00) + 5:00 = 77 min')
def _(pg):
    pg.evaluate("localStorage.removeItem('labkit:v1:proto')")
    pg.reload(); pg.wait_for_timeout(600); pg.evaluate(HELPERS)
    pg.evaluate("__go('pprog');__set('pg-cyc','35')")
    t = pg.evaluate("(()=>{ const s=[...document.querySelectorAll('#pg-out dd')][1].textContent; const h=(s.match(/(\\d+) u/)||[0,0])[1], m=(s.match(/(\\d+) min/)||[0,0])[1]; return h*60+ +m; })()")
    return [('minuten', t, 77, 0.0001)]



@case('Statistiek', 'Kruskal-Wallis + Dunn', 'R-dataset PlantGrowth; R kruskal.test: H = 7,988, p = 0,01842; Dunn met Bonferroni: referentie scikit-posthocs posthoc_dunn')
def _(pg):
    import scikit_posthocs as sp
    c=[4.17,5.58,5.18,6.11,4.50,4.61,5.17,4.53,5.33,5.14]; t1=[4.81,4.17,4.41,3.59,5.87,3.83,6.03,4.89,4.32,4.69]; t2=[6.31,5.12,5.54,5.50,5.37,5.29,4.92,6.15,5.80,5.26]
    ref = sp.posthoc_dunn([c,t1,t2], p_adjust='bonferroni').values
    pg.evaluate("__go('stat');__set('st-alpha','0.05');__set('st-groups','ctrl: 4,17 5,58 5,18 6,11 4,50 4,61 5,17 4,53 5,33 5,14\\ntrt1: 4,81 4,17 4,41 3,59 5,87 3,83 6,03 4,89 4,32 4,69\\ntrt2: 6,31 5,12 5,54 5,50 5,37 5,29 4,92 6,15 5,80 5,26');__set('st-test','kw')")
    H = pg.evaluate("__big('#st-out')")
    p = pg.evaluate("__n([...document.querySelectorAll('#st-out li')].find(l=>l.textContent.includes('p-waarde')).textContent.split('=')[1])")
    pa = pg.evaluate("[...document.querySelectorAll('#st-dunn tbody tr')].map(r=>__n(r.cells[4].textContent))")
    return [('H', H, 7.9882, 0.001), ('p', p, 0.01842, 0.01), ('Dunn trt1 − ctrl', pa[0], 1.0 if ref[0,1] > 1 else ref[0,1], 0.01), ('Dunn trt2 − ctrl', pa[1], ref[0,2], 0.01), ('Dunn trt2 − trt1', pa[2], ref[1,2], 0.01)]

@case('Statistiek', 'Aannames: Levene (mediaan) en lange tabel', 'R car::leveneTest(weight ~ group, PlantGrowth): F = 1,1192, df 2 en 27, p = 0,3412 (ook scipy.stats.levene). Dezelfde data als lange tabel (groep, waarde) geplakt moet dezelfde ANOVA geven: F = 4,8461')
def _(pg):
    G = {'ctrl': '4,17 5,58 5,18 6,11 4,50 4,61 5,17 4,53 5,33 5,14', 'trt1': '4,81 4,17 4,41 3,59 5,87 3,83 6,03 4,89 4,32 4,69', 'trt2': '6,31 5,12 5,54 5,50 5,37 5,29 4,92 6,15 5,80 5,26'}
    long_ = 'group\tweight\n' + '\n'.join(f'{k}\t{v}' for k, vs in G.items() for v in vs.split())
    keep = pg.evaluate("document.getElementById('st-groups').value")
    pg.evaluate("t=>{__go('stat');__set('st-alpha','0.05');__set('st-groups',t);__set('st-test','anova')}", long_); pg.wait_for_timeout(200)
    row = pg.evaluate("document.getElementById('st-assume').innerText.split('Levene')[1]||''")
    F = pg.evaluate("__big('#st-out')")
    lev = pg.evaluate("t=>__n(t.split('F =')[1])", row); p = pg.evaluate("t=>__n(t.split('p =')[1])", row)
    pg.evaluate("t=>{__set('st-groups',t)}", keep)
    return [('ANOVA F (lange tabel)', F, 4.8461, 0.001), ('Levene F', lev, 1.1192, 0.001), ('Levene p', p, 0.3412, 0.002)]

@case('Standaardcurve', 'ELISA, 5PL', 'Rekentest: standaarden berekend met A = 0,05; B = 1,3; C = 400; D = 3,2; E = 0,6 (asymmetrisch, Gottschalk & Dunn 2005); monster x = 300 moet terugkomen')
def _(pg):
    pg.evaluate("""__go('curve');__set('s-preset','leeg');__set('s-model','5pl');__set('s-blank',false);
      const xs=[0,7.8,15.6,31.3,62.5,125,250,500,1000,2000], f=x=>3.2+(0.05-3.2)/Math.pow(1+Math.pow(x/400,1.3),0.6);
      __tbl('s-std',xs.map(x=>[x,Number(f(x).toFixed(6))]),'curve');
      __tbl('s-unk',[['test',Number(f(300).toFixed(6)),'','',1]],'curve');""")
    return [('terugberekend', pg.evaluate("__cells('#s-unk tbody tr [data-x]')[0]"), 300, 0.01)]

@case('Standaardcurve', 'Plaatlezer-import', 'Rekentest: plaatblok met standaarden in kolom 1–2 (A–H = 0…1500) en monsters in duplo; resultaat gelijk aan dezelfde waarden handmatig invoeren')
def _(pg):
    conc = [0,25,125,250,500,750,1000,1500]
    rowsL = []
    for i, r in enumerate('ABCDEFGH'):
        a = 0.05 + conc[i]*0.0011
        vals = [a, a+0.004] + [0.31+i*0.07, 0.315+i*0.07] + ['']*8
        rowsL.append(r + '\t' + '\t'.join(('' if v=='' else f"{v:.4f}".replace('.', ',')) for v in vals))
    txt = '\t' + '\t'.join(str(c) for c in range(1,13)) + '\n' + '\n'.join(rowsL)
    pg.evaluate(f"__go('curve');__set('s-model','lin');__set('s-blank',false);__set('s-ptxt',{txt!r});__set('s-pstd','1-2');__set('s-pconc','0 25 125 250 500 750 1000 1500');__set('s-punk','3-12');__set('s-prep','2');__set('s-pdir','h');document.getElementById('s-pgo').click();")
    nstd = pg.evaluate("document.querySelectorAll('#s-std tbody tr').length"); nunk = pg.evaluate("document.querySelectorAll('#s-unk tbody tr').length")
    import numpy as np
    X=[];Y=[]
    for i,c in enumerate(conc):
        a=0.05+c*0.0011; X+= [c,c]; Y+=[round(a,4),round(a+0.004,4)]
    b,a0=np.polyfit(X,Y,1); m=(round(0.31,4)+round(0.315,4))/2
    got = pg.evaluate("__cells('#s-unk tbody tr [data-x]')[0]")
    return [('standaarden', nstd, 8, 0), ('monsters', nunk, 8, 0), ('monster A3–A4', got, (m-a0)/b, 0.005)]

@case('Standaardcurve', 'Plaatlezer-import, Tecan- en SoftMax-export', 'Zelftest: dezelfde plaat als hierboven, nu als export van Tecan i-control (kopregel <> en komma-csv met OVER in H12) en van SoftMax Pro (Plate:-blok zonder rijletters); de standaardcurve geeft hetzelfde monster A3–A4. De vier exportvormen zelf zijn getest in tests/unit/platereader.test.mjs')
def _(pg):
    conc = [0,25,125,250,500,750,1000,1500]
    rows = []
    for i in range(8):
        a = 0.05 + conc[i]*0.0011
        rows.append([f"{a:.4f}", f"{a+0.004:.4f}", f"{0.31+i*0.07:.4f}", f"{0.315+i*0.07:.4f}"] + ['']*7 + ['OVER' if i == 7 else ''])
    tecan = 'Application: Tecan i-control\nWavelength: 450 nm\n<>,' + ','.join(str(c) for c in range(1,13)) + '\n' + '\n'.join('ABCDEFGH'[i] + ',' + ','.join(r) for i, r in enumerate(rows))
    soft = 'Plate:\tPlate1\t1.3\tPlateFormat\tEndpoint\tAbsorbance\n\tTemperature(C)\t' + '\t'.join(str(c) for c in range(1,13)) + '\n' + '\n'.join('\t' + ('22.3' if i == 0 else '') + '\t' + '\t'.join(x.replace('OVER', 'Range?') for x in r) for i, r in enumerate(rows)) + '\n~End'
    out = []
    for txt in (tecan, soft):
        pg.evaluate(f"__go('curve');__set('s-model','lin');__set('s-blank',false);__set('s-ptxt',{txt!r});__set('s-pstd','1-2');__set('s-pconc','0 25 125 250 500 750 1000 1500');__set('s-punk','3-4');__set('s-prep','2');__set('s-pdir','h');document.getElementById('s-pgo').click();")
        out.append((pg.evaluate("document.querySelectorAll('#s-std tbody tr').length"), pg.evaluate("__cells('#s-unk tbody tr [data-x]')[0]")))
    import numpy as np
    X=[];Y=[]
    for c in conc:
        a=0.05+c*0.0011; X+=[c,c]; Y+=[round(a,4),round(a+0.004,4)]
    b,a0=np.polyfit(X,Y,1); m=(0.31+0.315)/2
    return [('Tecan: standaarden', out[0][0], 8, 0), ('Tecan: monster A3–A4', out[0][1], (m-a0)/b, 0.005), ('SoftMax: standaarden', out[1][0], 8, 0), ('SoftMax: monster A3–A4', out[1][1], (m-a0)/b, 0.005)]

@case('Gelfoto-editor', 'Achtergrondcorrectie', 'Rekentest: profiel met schuine achtergrond (10 → 40) en een gaussische band (hoogte 100, σ 4 px, oppervlak 1002,7)')
def _(pg):
    v = pg.evaluate("""(()=>{ const n=400, pr=new Float32Array(n); for(let i=0;i<n;i++) pr[i]=10+30*i/n+100*Math.exp(-((i-200)**2)/(2*16));
      return [densArea(pr,200,'valley').area, densArea(pr,200,'ball',40).area]; })()""")
    import math
    exp = 100*4*math.sqrt(2*math.pi)
    return [('dal tot dal', v[0], exp, 0.03), ('rolling ball', v[1], exp, 0.03)]

@case('Gelfoto-editor', 'Rf-waarde', 'Rf = looplengte vanaf slotje / afstand slotje–front; front op 400 px, band op 200 px, geen slotjesrij → 0,5')
def _(pg):
    v = pg.evaluate("(()=>{ lkEnsureTool('gelfoto'); const old=gfWellRows; gfWellRows=()=>[]; __set('gf-front','400'); const r=gfRf(200); gfWellRows=old; __set('gf-front',''); return r; })()")
    return [('Rf', v, 0.5, 0.0001)]



@case('Statistiek', 'Tweeweg-ANOVA', 'Voorbeelddata (2 × 2, n = 4); referentie statsmodels ols + anova_lm (type 2)')
def _(pg):
    import pandas as pd, statsmodels.formula.api as smf
    from statsmodels.stats.anova import anova_lm
    D={('LB','30'):[0.82,0.79,0.85,0.80],('LB','37'):[1.21,1.18,1.25,1.19],('M9','30'):[0.41,0.44,0.39,0.43],('M9','37'):[0.55,0.52,0.58,0.54]}
    df=pd.DataFrame([(a,b,v) for (a,b),vs in D.items() for v in vs],columns=['A','B','y'])
    t=anova_lm(smf.ols('y ~ C(A)*C(B)',data=df).fit(),typ=2)
    pg.evaluate("__go('stat');__set('st-alpha','0.05');__set('st-test','anova2')")
    F=pg.evaluate("[...document.querySelectorAll('#st-a2 tbody tr')].slice(0,3).map(r=>__n(r.cells[4].textContent))")
    return [('F medium', F[0], t.loc['C(A)','F'], 0.002), ('F temperatuur', F[1], t.loc['C(B)','F'], 0.002), ('F interactie', F[2], t.loc['C(A):C(B)','F'], 0.002)]

@case('Statistiek', 'Lineaire regressie', 'Anscombe (1973), dataset I: helling 0,5001, intercept 3,0001, R² 0,6665; SE helling via SciPy linregress')
def _(pg):
    from scipy.stats import linregress
    X=[10,8,13,9,11,14,6,4,12,7,5]; Y=[8.04,6.95,7.58,8.81,8.33,9.96,7.24,4.26,10.84,4.82,5.68]; r=linregress(X,Y)
    xs=' '.join(str(v) for v in X); ys=' '.join(str(v).replace('.',',') for v in Y)
    pg.evaluate(f"__go('stat');__set('st-a','{xs}');__set('st-b','{ys}');__set('st-test','reg')")
    b=pg.evaluate("__kv('#st-out','Helling b')"); a=pg.evaluate("__kv('#st-out','Intercept a')")
    se=pg.evaluate("__n(document.querySelector('#st-out dl dd').textContent.split('±')[1])")
    return [('helling', b, r.slope, 0.001), ('intercept', a, r.intercept, 0.001), ('SE helling', se, r.stderr, 0.01)]

@case('Statistiek', 'Steekproefgrootte (power)', 'statsmodels TTestIndPower/TTestPower: d = 0,5, α = 0,05 tweezijdig, power 80% → 63,8 → 64 per groep; één steekproef 33,4 → 34')
def _(pg):
    pg.evaluate("__go('stat');__set('st-alpha','0.05');__set('st-side','2');__set('st-pd','0,5');__set('st-psd','1');__set('st-pw','80');__set('st-ptype','2');__set('st-test','power')")
    n2=pg.evaluate("__big('#st-out')")
    pg.evaluate("__set('st-ptype','1')"); n1=pg.evaluate("__big('#st-out')")
    return [('n per groep', n2, 64, 0), ('n (één steekproef)', n1, 34, 0)]

@case('Antibiotica-gevoeligheid', 'MIC en S/I/R', 'Rekentest: reeks 64 → 0,125 mg/L (factor 2); eerste groei in put 6 → MIC = 4 mg/L; S ≤ 8 → S. Zone 15 mm met S ≥ 20, R < 17 → R')
def _(pg):
    pg.evaluate("__go('mic');__set('mi-c0','64');__set('mi-f','2');__set('mi-n','10')")
    m=pg.evaluate("__n(document.querySelector('#mi-out tbody tr td:nth-child(2)').textContent)")
    c=pg.evaluate("document.querySelector('#mi-out tbody tr td:nth-child(3)').textContent.trim()")
    z=pg.evaluate("[...document.querySelectorAll('#mz-out tbody tr')][1].cells[2].textContent.trim()")
    return [('MIC (mg/L)', m, 4, 0), ('interpretatie S (1 = ja)', 1 if c=='S' else 0, 1, 0), ('zone 15 mm → R (1 = ja)', 1 if z=='R' else 0, 1, 0)]

@case('Groeicurves vergelijken', 'Gompertz-fit', 'Rekentest: data berekend met A = 3,5; µm = 0,8 h⁻¹; λ = 2 h (Zwietering 1990) moeten terugkomen')
def _(pg):
    import math
    g=lambda t:3.5*math.exp(-math.exp(0.8*math.e/3.5*(2-t)+1))
    txt='t\tS\n'+'\n'.join(f"{t/2}\t{0.05*math.exp(g(t/2)):.6f}".replace('.',',') for t in range(0,25))
    pg.evaluate(f"__go('gcomp');__set('gm-blank','0');__set('gm-tu','h');__set('gm-data',{txt!r})")
    v=pg.evaluate("[...document.querySelector('#gm-out tbody tr').cells].slice(1,5).map(c=>__n(c.textContent))")
    return [('µm', v[0], 0.8, 0.005), ('lag λ', v[2], 2.0, 0.01), ('A', v[3], 3.5, 0.01)]

@case('Groeicurves vergelijken', 't-toets van Welch op µmax per conditie', 'Onafhankelijk berekend met scipy.stats.ttest_ind(equal_var=False) op de µmax-waarden per replicaat uit de tabel (drie replicaten per conditie, Gompertz-data met µm 0,70–0,92 h⁻¹)')
def _(pg):
    import math
    from scipy import stats
    def curve(mu, lam=2.0):
        return [0.05 * math.exp(3.5 * math.exp(-math.exp(mu * math.e / 3.5 * (lam - t / 2) + 1))) for t in range(0, 25)]
    C = {'Wild 1': curve(0.70), 'Wild 2': curve(0.74), 'Wild 3': curve(0.78), 'Mut 1': curve(0.80, 2.5), 'Mut 2': curve(0.86, 2.5), 'Mut 3': curve(0.92, 2.5)}
    txt = 't\t' + '\t'.join(C) + '\n' + '\n'.join(str(t / 2).replace('.', ',') + '\t' + '\t'.join(f"{C[k][t]:.6f}".replace('.', ',') for k in C) for t in range(25))
    pg.evaluate(f"__go('gcomp');__set('gm-blank','0');__set('gm-tu','h');__set('gm-data',{txt!r})")
    mu = pg.evaluate("[...document.querySelectorAll('#gm-out tbody tr')].map(r=>__n(r.cells[1].textContent))")
    c = pg.evaluate("[...document.querySelector('#gm-welch tbody tr').cells].map(c=>__n(c.textContent))")
    r = stats.ttest_ind(mu[3:], mu[:3], equal_var=False)
    return [('t µmax', c[1], r.statistic, 0.02), ('p µmax', c[3], r.pvalue, 0.02)]

@case('Western blot-normalisatie', 'Relatieve expressie', 'Rekentest voorbeelddata: (31500/30800 + 29800/29900)/2 gedeeld door controle-gemiddelde (15200/30100 + 14800/29500)/2')
def _(pg):
    pg.evaluate("__go('wb')")
    v=pg.evaluate("__n([...document.querySelectorAll('#wb-out tbody tr')][1].cells[2].textContent)")
    exp=((31500/30800+29800/29900)/2)/((15200/30100+14800/29500)/2)
    return [('behandeling 1', v, exp, 0.002)]

@case('qPCR-smeltcurve', 'Tm-bepaling', 'Rekentest: smeltcurven berekend met Tm 84,5 °C en een dimeerpiek bij 76,0 °C (stap 0,5 °C)')
def _(pg):
    pg.evaluate("__go('melt')")
    v=pg.evaluate("[...document.querySelectorAll('#ml-res tbody tr')].map(r=>[__n(r.cells[1].textContent),__n(r.cells[2].textContent)])")
    return [('Tm monster 1', v[0][0], 84.5, 0.002), ('dimeerpiek monster 2', v[1][1], 76.0, 0.004)]

@case('qPCR-analyse', 'Ct-export inlezen', 'CASRAI-rekenvoorbeeld als export (Sample/Target/Cq): controle 24,0/20,0, behandeld 21,5/20,2 → 6,5×')
def _(pg):
    txt='Sample\tTarget\tCq\nControle\tdoel\t24,0\nControle\tGAPDH\t20,0\nBehandeld\tdoel\t21,5\nBehandeld\tGAPDH\t20,2'
    pg.evaluate(f"__go('qpcr');__set('qp-et','100');__set('qp-er','100');__set('qp-imp',{txt!r});__set('qp-refname','GAPDH');document.getElementById('qp-impgo').click();")
    pg.wait_for_timeout(200)
    v=pg.evaluate("[...document.querySelectorAll('#qp-res table tbody tr')].map(r=>r.textContent).join('|')")
    import re
    m=re.findall(r'6,4\d|6,5\d?', v)
    return [('fold change gevonden (1 = ja)', 1 if m else 0, 1, 0)]

@case('qPCR-analyse', 'Exports van CFX, QuantStudio en LightCycler', 'Rekentest (Livak & Schmittgen 2001, 2^−ΔΔCt, E = 100 %): dezelfde run als export van Bio-Rad CFX, QuantStudio en LightCycler 480 (tests/fixtures/qpcr): Controle IL6/GAPDH 27,40/18,20, Behandeld 24,90/18,35 (triplo) → ΔΔCt = −2,65, fold change 2^2,65 = 6,28; de NTC zonder Ct wordt overgeslagen')
def _(pg):
    out = []
    for f in ('cfx.csv', 'quantstudio.txt', 'lightcycler.txt'):
        txt = open(ROOT / 'tests' / 'fixtures' / 'qpcr' / f, encoding='utf8').read()
        pg.evaluate(f"__go('qpcr');__set('qp-et','100');__set('qp-er','100');__set('qp-m','livak');__set('qp-imp',{txt!r});__set('qp-refname','GAPDH');document.getElementById('qp-impgo').click();")
        pg.wait_for_timeout(250)
        rows = pg.evaluate("TBLDEF['qp-tbl'].get().length")
        v = pg.evaluate("[...document.querySelectorAll('#qp-res table tbody tr')].map(r=>r.textContent).join('|')")
        msg = pg.evaluate("document.getElementById('qp-impmsg').textContent")
        out.append((rows, '6,28' in v or '6,27' in v, 'NTC' not in v and '2 putje' in msg))
    return [(f'{n}: rijen', o[0], 6, 0) for n, o in zip(('CFX', 'QuantStudio', 'LightCycler'), out)] + \
           [(f'{n}: fold change 6,28', int(o[1]), 1, 0) for n, o in zip(('CFX', 'QuantStudio', 'LightCycler'), out)] + \
           [(f'{n}: NTC overgeslagen', int(o[2]), 1, 0) for n, o in zip(('CFX', 'QuantStudio', 'LightCycler'), out)]

@case('Gelfoto-editor', 'Massa per band', 'NEB 100 bp DNA Ladder (N3231), 0,5 µg per laan: 1517–100 bp = 45, 35, 95, 27, 24, 21, 18, 97, 38, 29, 25, 48 ng (som 502 ng)')
def _(pg):
    v=pg.evaluate("stNums(LMASS.neb100).reduce((a,b)=>a+b,0)")
    return [('som ladder (ng)', v, 502, 0)]



@case('Spectrofotometrie', 'NADH, Lambert-Beer', 'Sigma-Aldrich: ε₃₄₀ NADH = 6220 M⁻¹·cm⁻¹; A = 0,311 bij 1 cm → 0,0500 mM')
def _(pg):
    pg.evaluate("__go('spec');__set('sp-a','0,311');__set('sp-e','6220');__set('sp-l','1');__set('sp-df','1');__set('sp-c','')")
    return [('mM', pg.evaluate("__big('#sp-out')"), 0.05, 0.001)]

@case('Spectrofotometrie', 'ε₂₈₀ volgens Pace', 'Pace e.a. 1995: ε = 5500·W + 1490·Y + 125·cystines; 2 W, 20 Y, 17 S–S → 11 000 + 29 800 + 2125 = 42 925 M⁻¹·cm⁻¹')
def _(pg):
    pg.evaluate("__go('spec');__set('sp-seq','');__set('sp-nw','2');__set('sp-ny','20');__set('sp-nc','17')")
    return [('ε₂₈₀', pg.evaluate("__kv('#sp-pout','ε₂₈₀')"), 42925, 0)]

@case('Eenheden omrekenen', 'Fysiologisch zout', '0,9% NaCl (58,44 g/mol) = 9 g/L = 154 mmol/L')
def _(pg):
    pg.evaluate("__go('units');__set('un-v','0,9');__set('un-u','pct');__set('un-mw','58,44')")
    t = pg.evaluate("document.querySelector('#un-out dd').textContent")
    import re
    mm = float(re.search(r'([\d,]+) mM', t).group(1).replace(',', '.'))
    return [('mM', mm, 154.0, 0.002)]

@case('Inoculum', 'Start-OD', 'C₁V₁ = C₂V₂: (1,6 − 0,05) × 1 → OD 1,55; 0,05 × 50 mL / 1,55 = 1,613 mL cultuur')
def _(pg):
    pg.evaluate("__go('inoc');__set('io-od','1,6');__set('io-df','1');__set('io-bl','0,05');__set('io-to','0,05');__set('io-v','50')")
    return [('mL cultuur', pg.evaluate("__big('#io-out')"), 0.05*50/1.55, 0.002)]



@case('Molmassa', 'Formules met kristalwater en haakjes', 'Sigma-Aldrich productspecificaties: NaCl 58,44; Na₂HPO₄·7H₂O 268,07; EDTA-Na₂·2H₂O 372,24; Ca(OH)₂ 74,09 g/mol')
def _(pg):
    out = []
    for f, m in [('NaCl', 58.44), ('Na2HPO4·7H2O', 268.07), ('C10H14N2Na2O8.2H2O', 372.24), ('Ca(OH)2', 74.09)]:
        pg.evaluate(f"__go('molm');__set('mm-f',{f!r})")
        out.append((f, pg.evaluate("__big('#mm-out')"), m, 0.0002))
    return out

@case('pH-buffer', 'Henderson-Hasselbalch', 'pH = pKₐ + log([base]/[zuur]): acetaat pKₐ 4,76 bij pH 5,00 → 10^0,24 = 1,738; fosfaat pKₐ 7,20 bij pH 7,40 → 61,3% base')
def _(pg):
    pg.evaluate("__go('hh');__set('hh-pka','4,76');__set('hh-ph','5,00')")
    r = pg.evaluate("__big('#hh-out')")
    pg.evaluate("__set('hh-pka','7,20');__set('hh-ph','7,40')")
    return [('base : zuur', r, 10**0.24, 0.002), ('% basevorm', pg.evaluate("__kv('#hh-out','Aandeel basevorm')"), 100*10**0.2/(1+10**0.2), 0.002)]

@case('pH-buffer', 'pKₐ-temperatuurcorrectie Tris', 'Goldberg e.a., J Phys Chem Ref Data 31:231 (2002): pKₐ(T) = pKₐ(25 °C) + dpKₐ/dT × (T − 25), Tris pKₐ 8,06 en dpKₐ/dT −0,028 per °C: 4 °C → 8,65; 37 °C → 7,72')
def _(pg):
    pg.evaluate("__go('hh');__set('hh-sys','tri');__set('hh-t','4')")
    a = pg.evaluate("__kv('#hh-out','pKₐ bij deze')")
    pg.evaluate("__set('hh-t','37')")
    return [('pKₐ Tris 4 °C', a, 8.65, 0.01), ('pKₐ Tris 37 °C', pg.evaluate("__kv('#hh-out','pKₐ bij deze')"), 7.72, 0.01)]

@case('Forensische matchkans', 'Productregel met θ', 'NRC II (1996) 4.1: het. 2pq = 2·0,1·0,2 = 0,04; hom. p² + p(1−p)θ = 0,01 + 0,1·0,9·0,01 = 0,0109; product 4,36 × 10⁻⁴ → 1 op 2294')
def _(pg):
    pg.evaluate("__go('rmp');__set('rm-th','0.01');__tbl('rm-tbl',[['A',0.1,0.2],['B',0.1,'']],'rmp')")
    v = pg.evaluate("__kv('#rm-out','Matchkans')")
    return [('matchkans', v, 0.04*0.0109, 0.002)]

@case('Updates', 'Versievergelijking', 'Semantische versies: 1.10.0 > 1.9.0, 1.9.0 = 1.9.0, 1.9.1 < 1.10.0')
def _(pg):
    v = pg.evaluate("[cmpVer('1.10.0','1.9.0'),cmpVer('1.9.0','1.9.0'),cmpVer('1.9.1','1.10.0')]")
    return [('1.10.0 t.o.v. 1.9.0', v[0], 1, 0), ('gelijk', v[1], 0, 0), ('1.9.1 t.o.v. 1.10.0', v[2], -1, 0)]

@case('Instellingen', 'Tekstkleur op achtergrond', 'WCAG relatieve luminantie: donkere tekst op lichtgeel (#F0E442), witte tekst op donkerblauw (#1558b0)')
def _(pg):
    v = pg.evaluate("[inkOn('#F0E442')==='#1f2933'?1:0, inkOn('#1558b0')==='#ffffff'?1:0]")
    return [('geel → donkere tekst', v[0], 1, 0), ('blauw → witte tekst', v[1], 1, 0)]



@case('Updates', 'Melding bij nieuwere release', 'Nagebootst GitHub-antwoord (releases/latest) met tag v99.0.0 en met de huidige versie')
def _(pg):
    import json
    def mk(tag): return lambda route: route.fulfill(status=200, content_type='application/json', headers={'access-control-allow-origin': '*'}, body=json.dumps({'tag_name': tag, 'html_url': 'https://example.org/r', 'published_at': '2026-11-14T00:00:00Z', 'assets': [{'name': 'Labkit-BML-99.0.0-setup.exe', 'browser_download_url': 'https://example.org/x.exe'}]}))
    pg.route('https://api.github.com/**', mk('v99.0.0'))
    pg.evaluate("__go('inst');localStorage.removeItem('labkit:v1:upd');document.getElementById('upd-check').click()"); pg.wait_for_timeout(600)
    shown = pg.evaluate("getComputedStyle(document.getElementById('upd-bar')).display!=='none' && /99\\.0\\.0/.test(document.getElementById('upd-bar').textContent) ? 1 : 0")
    pg.unroute('https://api.github.com/**'); pg.route('https://api.github.com/**', mk('v' + pg.evaluate('APPVER')))
    pg.evaluate("document.getElementById('upd-bar').style.display='none';document.getElementById('upd-check').click()"); pg.wait_for_timeout(600)
    same = pg.evaluate("getComputedStyle(document.getElementById('upd-bar')).display==='none' && /nieuwste versie/.test(document.getElementById('upd-status').textContent) ? 1 : 0")
    pg.unroute('https://api.github.com/**')
    return [('melding bij v99.0.0', shown, 1, 0), ('geen melding bij gelijke versie', same, 1, 0)]



@case('Cellen uitzaaien', '24-wellsplaat', 'Rekentest: 5 × 10⁴ cellen × 24 putjes × 1,1 = 1,32 × 10⁶ cellen; bij 8 × 10⁵ cellen/mL → 1,65 mL suspensie in 13,2 mL totaal')
def _(pg):
    pg.evaluate("__go('seed');__set('sd-c','8e5');__set('sd-fmt','1.9|0.5');__set('sd-mode','well');__set('sd-n','5e4');__set('sd-v','0,5');__set('sd-w','24');__set('sd-x','10')")
    return [('mL suspensie', pg.evaluate("__big('#sd-out')"), 1.65, 0.001)]

@case('Primers oplossen', 'Stock 100 µM', 'IDT: V (µL) = nmol / µM × 1000 → 28,4 nmol in 284 µL; werkoplossing 10 µM, 100 µL → 10 µL stock')
def _(pg):
    pg.evaluate("__go('oligo');__tbl('ol-tbl',[['F',28.4]],'oligo');__set('ol-s','100');__set('ol-w','10');__set('ol-wv','100')")
    return [('µL buffer', pg.evaluate("__n(document.querySelector('#ol-tbl [data-o]').textContent)"), 284, 0.001), ('µL stock', pg.evaluate("__big('#ol-out')"), 10, 0.001)]

@case('SDS-PAGE monsters', 'Laadschema', 'Rekentest: 20 µg van 2,4 µg/µL = 8,33 µL; 4× buffer in 20 µL = 5 µL; water 6,67 µL')
def _(pg):
    pg.evaluate("__go('sds');__tbl('ss-tbl',[['A',2.4]],'sds');__set('ss-ug','20');__set('ss-x','4');__set('ss-v','20')")
    v = pg.evaluate("[...document.querySelector('#ss-res tbody tr').cells].slice(1,4).map(c=>__n(c.textContent))")
    return [('monster', v[0], 8.33, 0.002), ('buffer', v[1], 5, 0.001), ('water', v[2], 6.67, 0.002)]

@case('Microscoop-kalibratie', 'IJkfactor', 'Nikon MicroscopyU: 40 oculairdelen = 10 objectdelen van 10 µm → 2,5 µm per deel; gezichtsveld FN 20 / 40× = 500 µm')
def _(pg):
    pg.evaluate("__go('micro');__set('mc-obj','40');__set('mc-fn','20');__set('mc-od','40');__set('mc-sd','10');__set('mc-su','10')")
    return [('µm per schaaldeel', pg.evaluate("__big('#mc-out')"), 2.5, 0.001), ('gezichtsveld (µm)', pg.evaluate("__kv('#mc-out','Gezichtsvelddiameter')"), 500, 0.001)]

@case('Plaatindeling', 'Groepen toevoegen', 'Vier keer een kleur toevoegen geeft 8 groepen met 8 verschillende kleuren')
def _(pg):
    pg.evaluate("__go('plaat')")
    before = pg.evaluate("wPld.get().groups")
    n0 = len(before)
    # de plaatontwerper voegt groepen toe via de knop "+ kleur toevoegen" in de legenda
    pg.evaluate("for(let i=0;i<6;i++) document.querySelector('#w-pld [data-pl=\"add\"]').click()")
    v = pg.evaluate("(()=>{const g=wPld.get().groups; return [g.length, new Set(g.map(x=>x.c.toLowerCase())).size];})()")
    pg.evaluate("g=>wPld.set({fmt:wPld.get().fmt,wells:wPld.get().wells,vals:wPld.get().vals,groups:g})", before)
    return [('groepen erbij', v[0]-n0, 6, 0), ('unieke kleuren', v[1], v[0], 0)]


# ---------------- Nieuwe tools (v1.14) ----------------
@case('MPN', '3-buizenreeks 3-1-0', 'FDA BAM Appendix 2, tabel 1 (0,1/0,01/0,001 g): 3-1-0 → 43 MPN/g')
def _(pg):
    pg.evaluate("__go('mpn');__tbl('mp-tbl',[[0.1,3,3],[0.01,3,1],[0.001,3,0]],'mpn')")
    return [('MPN per g', pg.evaluate("__big('#mp-out')"), 43, 0.03)]

@case('MPN', '3-buizenreeks 2-1-0', 'FDA BAM Appendix 2, tabel 1: 2-1-0 → 15 MPN/g')
def _(pg):
    pg.evaluate("__tbl('mp-tbl',[[0.1,3,2],[0.01,3,1],[0.001,3,0]],'mpn')")
    return [('MPN per g', pg.evaluate("__big('#mp-out')"), 15, 0.05)]

@case('Titratiecurve', '25 mL 0,1 M azijnzuur met 0,1 M NaOH', 'Harris, Quantitative Chemical Analysis: pH start 2,88; ½-eq = pKₐ 4,76; equivalentiepunt 8,72')
def _(pg):
    pg.evaluate("__go('titr');__set('ti-type','acid');__set('ti-pka','4,76');__set('ti-ca','0,1');__set('ti-va','25');__set('ti-cb','0,1')")
    v = pg.evaluate("[...document.querySelectorAll('#ti-out tbody tr')].map(r=>__n(r.cells[2].textContent))")
    return [('pH start', v[0], 2.88, 0.005), ('pH ½-equivalentie', v[1], 4.76, 0.003), ('pH equivalentiepunt', v[2], 8.72, 0.003)]

@case('Titratiecurve', 'Schuif en verdeling over de vormen', 'Harris, Quantitative Chemical Analysis: bij ½-equivalentie is pH = pKₐ (4,76), dus HA en A⁻ elk 50 %; fosforzuur (2,15; 7,20; 12,35) 0,1 M met 0,1 M NaOH bij het tweede halve equivalentiepunt (37,5 mL op 25 mL): pH ≈ pKₐ₂ = 7,20, H₂PO₄⁻ ≈ HPO₄²⁻; de aandelen nagerekend met α_j ∝ [H⁺]^(n−j)·K₁⋯K_j bij de getoonde pH')
def _(pg):
    pg.evaluate("__go('titr');__set('ti-type','acid');__set('ti-pka','4,76');__set('ti-ca','0,1');__set('ti-va','25');__set('ti-cb','0,1');__set('ti-v','12.5')"); pg.wait_for_timeout(100)
    sp = pg.evaluate("[...document.querySelectorAll('#ti-sp tbody tr')].map(r=>__n(r.cells[1].textContent))")
    pg.evaluate("__set('ti-pka','2,15 7,20 12,35');__set('ti-v','37.5')"); pg.wait_for_timeout(100)
    lab = pg.evaluate("document.getElementById('ti-now').textContent")
    ph = pg.evaluate("t=>__n(t.split('pH')[1])", lab)
    sp3 = pg.evaluate("[...document.querySelectorAll('#ti-sp tbody tr')].map(r=>__n(r.cells[1].textContent))")
    H = 10 ** -ph; t = [H ** 3, H ** 2 * 10 ** -2.15, H * 10 ** (-2.15 - 7.20), 10 ** (-2.15 - 7.20 - 12.35)]; a = [x / sum(t) * 100 for x in t]
    pg.evaluate("__set('ti-pka','4,76');__set('ti-v','12.5')")
    return [('HA bij ½-eq (%)', sp[0], 50.0, 0.004), ('A⁻ bij ½-eq (%)', sp[1], 50.0, 0.004), ('pH bij 37,5 mL fosforzuur', ph, 7.20, 0.005),
            ('H₂PO₄⁻ (%)', sp3[1], a[1], 0.004), ('HPO₄²⁻ (%)', sp3[2], a[2], 0.004)]

@case('Kjeldahl', 'Melk, factor 6,38', 'AOAC 991.20: %N = 1,4007·c·(V−Vb)/m → 1,4007·0,1·15,2/1,0025 = 2,1237%; eiwit ×6,38 = 13,549%')
def _(pg):
    pg.evaluate("__go('kjel');__set('kj-m','1,0025');__set('kj-c','0,1');__set('kj-vs','15,40');__set('kj-vb','0,20');__set('kj-f','6.38')")
    return [('% eiwit', pg.evaluate("__big('#kj-out')"), 13.549, 0.001)]

@case('Osmolariteit & ionsterkte', 'Fysiologisch zout 154 mM NaCl', 'Ideale osmolariteit 2 × 154 = 308 mOsm/L; ionsterkte ½(154·1 + 154·1) = 154 mM')
def _(pg):
    pg.evaluate("__go('osmo');__set('os-phi','1');__tbl('os-tbl',[['NaCl',154,'']],'osmo')")
    return [('mOsm/L', pg.evaluate("__big('#os-out')"), 308, 0.001), ('ionsterkte (mM)', pg.evaluate("__kv('#os-out','Ionsterkte')"), 154, 0.001)]

@case('Osmolariteit & ionsterkte', 'Voorbeeldmedia en aanvullen tot isotoon', 'PBS volgens Cold Spring Harbor Protocols (pdb.rec8247): 137 mM NaCl, 2,7 mM KCl, 10 mM Na₂HPO₄, 1,8 mM KH₂PO₄ → 2·137 + 2·2,7 + 3·10 + 2·1,8 = 313 mOsm/L (ideaal). Met de hand: 100 mM NaCl naar 290 mOsm/L vraagt (290 − 200)/2 = 45 mM NaCl = 45 × 58,44/1000 = 2,630 g/L, of 90 mM glucose = 90 × 180,16/1000 = 16,21 g/L; 154 mM NaCl (308) verdunnen tot 290: 308/290 = 1,062×')
def _(pg):
    pg.evaluate("__go('osmo');__set('os-phi','1');__set('os-iso','290');__set('os-pre','pbs')"); pg.wait_for_timeout(150)
    pbs = pg.evaluate("__big('#os-out')")
    pg.evaluate("__set('os-pre','');__tbl('os-tbl',[['NaCl',100,'']],'osmo');__set('os-add','NaCl')"); pg.wait_for_timeout(100)
    a = pg.evaluate("[...document.getElementById('os-mk').textContent.matchAll(/\d+(?:[.,]\d+)?/g)].map(m=>__n(m[0]))")
    pg.evaluate("__set('os-add','Glucose')"); pg.wait_for_timeout(100)
    b = pg.evaluate("[...document.getElementById('os-mk').textContent.matchAll(/\d+(?:[.,]\d+)?/g)].map(m=>__n(m[0]))")
    pg.evaluate("__tbl('os-tbl',[['NaCl',154,'']],'osmo')"); pg.wait_for_timeout(100)
    c = pg.evaluate("__n(document.getElementById('os-mk').textContent.split('verdun')[1])")
    pg.evaluate("__set('os-add','NaCl')")
    return [('PBS (mOsm/L)', pbs, 313, 0.002), ('NaCl erbij (mM)', a[0], 45, 0.002), ('NaCl erbij (g/L)', a[1], 2.630, 0.002),
            ('glucose erbij (mM)', b[0], 90, 0.002), ('glucose erbij (g/L)', b[1], 16.21, 0.002), ('verdunnen (×)', c, 308 / 290, 0.002)]

@case('Verwantschapsindex', 'Trio, obligaat allel', 'Butler (2015) hfst. 15: vader heterozygoot voor obligaat allel → PI = 1/(2p); homozygoot → 1/p; CPI = product')
def _(pg):
    pg.evaluate("__go('kin');__set('kn-mo','1');__tbl('kn-tbl',[['L1',15,17,0.26,0.20,15,16,17,18],['L2',21,24,0.17,0.14,22,24,21,21]],'kin')")
    pis = pg.evaluate("[...document.querySelectorAll('#kn-out tbody tr')].map(r=>__n(r.cells[1].textContent))")
    return [('PI heterozygote vader', pis[0], 2.5, 0.001), ('PI homozygote vader', pis[1], 1/0.17, 0.002), ('CPI', pg.evaluate("__big('#kn-out')"), 2.5/0.17, 0.003)]

@case('Y-STR / mtDNA-frequentie', 'Niet waargenomen in 4500', 'SWGDAM Y-STR-richtlijnen: bovengrens 1 − 0,05^(1/N) = 6,655 × 10⁻⁴')
def _(pg):
    pg.evaluate("__go('ystr');__set('ys-x','0');__set('ys-n','4500');__set('ys-cl','0.95');__set('ys-th','0')")
    return [('bovengrens', pg.evaluate("__big('#ys-out')"), 1-0.05**(1/4500), 0.002)]

@case('Bloedvlekpatronen', 'Inslaghoek', 'Balthazard: arcsin(5/10) = 30°; arcsin(2,6/5,9) = 26,1°')
def _(pg):
    pg.evaluate("__go('bpa');__tbl('bp-tbl',[['a',5,10,'','',''],['b',2.6,5.9,'','','']],'bpa')")
    a = pg.evaluate("[...document.querySelectorAll('#bp-out tbody tr')].map(r=>__n(r.cells[2].textContent))")
    import math
    return [('α vlek a (°)', a[0], 30.0, 0.002), ('α vlek b (°)', a[1], math.degrees(math.asin(2.6/5.9)), 0.003)]

@case('Tijd sinds overlijden', 'Henssge, T_a 18 °C', 'Onafhankelijk opgelost met SciPy brentq uit de Henssge-vergelijking (Henssge & Madea 2004): T_r 30,5 °C, 75 kg, CF 1')
def _(pg):
    import math
    from scipy.optimize import brentq
    B = -1.2815*(75)**-0.625+0.0284; q = (30.5-18)/(37.2-18)
    t = brentq(lambda t: 1.25*math.exp(B*t)-0.25*math.exp(5*B*t)-q, 0.01, 200)
    pg.evaluate("__go('pmi');__set('pm-tr','30,5');__set('pm-ta','18');__set('pm-w','75');__set('pm-cf','1');__set('pm-at','')")
    h = pg.evaluate("(()=>{ const t=document.querySelector('#pm-out .big').textContent; const m=t.match(/(\\d+)\\D+(\\d+)/); return +m[1]+ +m[2]/60; })()")
    return [('PMI (h)', h, t, 0.005)]

@case('Pipetkalibratie', 'INTEGRA-rekenvoorbeeld', 'INTEGRA, Calibration check: volumes 100,40/100,42/100,43/100,54/100,47 µL → V̄ 100,452 µL, e_s 0,45%')
def _(pg):
    z = 1.0029; ms = ' '.join(f"{v/z:.5f}".replace('.', ',') for v in [100.40, 100.42, 100.43, 100.54, 100.47])
    pg.evaluate(f"__go('pipcal');__set('pc-v','100');__set('pc-nom','100');__set('pc-t','20');__set('pc-ch','1');__set('pc-m','{ms}')")
    return [('gemiddeld volume (µL)', pg.evaluate("__big('#pc-out')"), 100.452, 0.0001), ('e_s (%)', pg.evaluate("__kv('#pc-out','Systematische')"), 0.45, 0.02)]

@case('Dosis-respons (IC50/EC50)', '4PL zonder ruis', 'Data berekend uit y = 0,05 + 0,95/(1 + (x/3)^1,2): de fit moet IC50 = 3 teruggeven')
def _(pg):
    xs = [0.1, 0.3, 1, 3, 10, 30, 100]; f = lambda x: 0.05+0.95/(1+(x/3)**1.2)
    rows = [[x, round(f(x), 6), round(f(x), 6), ''] for x in xs]
    pg.evaluate(f"__go('ic50');__set('ic-norm','raw');__tbl('ic-tbl',{rows},'ic50')")
    return [('IC50', pg.evaluate("__big('#ic-out')"), 3.0, 0.005)]

@case('Dosis-respons (IC50/EC50)', 'Twee stoffen: IC50 met 95%-interval en F-toets', 'Zelfde 4PL-fit per stof (scipy.optimize.curve_fit; t-kwantiel scipy.stats.t) en extra-som-van-kwadraten-F-toets van gedeelde tegen aparte log-IC50 (Motulsky & Christopoulos, Fitting models to biological data, 2004, hfst. 22; scipy.optimize.least_squares en scipy.stats.f) voor verzonnen data')
def _(pg):
    conc = [0.1, 0.3, 1, 3, 10, 30, 100]
    A = [[1.00, 0.98], [0.97, 0.99], [0.90, 0.93], [0.70, 0.66], [0.38, 0.42], [0.15, 0.12], [0.07, 0.06]]
    B = [[1.01, 0.99], [1.00, 0.98], [0.95, 0.97], [0.88, 0.84], [0.62, 0.58], [0.30, 0.34], [0.12, 0.10]]
    txt = 'Concentratie;A;B\n' + '\n'.join(f"{c};{a[k]};{b[k]}".replace('.', ',') for c, a, b in zip(conc, A, B) for k in (0, 1))
    pg.evaluate("__go('ic50');__set('ic-norm','raw')")
    pg.evaluate("t=>__set('ic-multi',t)", txt)
    row = lambda i, j: pg.evaluate(f"__n(__el(document.querySelectorAll('#ic-multi-box table tbody tr')[{i}].cells[{j}]))")
    return [('IC50 A', row(0, 1), 6.1114, 0.005), ('ondergrens A', row(0, 2), 5.0916, 0.005), ('bovengrens A', pg.evaluate("__n(__el(document.querySelectorAll('#ic-multi-box table tbody tr')[0].cells[2]).split('–')[1])"), 7.3356, 0.005),
            ('IC50 B', row(1, 1), 14.435, 0.05), ('F', pg.evaluate("__kv('#ic-cmp-out','F')"), 52.811, 0.01), ('p', pg.evaluate("__kv('#ic-cmp-out','p')"), 4.9755e-7, 1e-9)]

@case('Sterilisatie (D, z, F₀)', 'F₀ van 15 min op 121,1 °C', 'Ph. Eur. 5.1.5: F₀ = Δt·Σ10^((T−121,1)/10) = 15 min; D uit log-lineaire overleving met D = 2,5 min')
def _(pg):
    pg.evaluate("__go('steril');__set('ste-dt','1');__set('ste-z','10');__set('ste-log','"+' '.join(['121,1']*15)+"');__set('ste-t','0 2,5 5 7,5');__set('ste-n','1e6 1e5 1e4 1e3')")
    return [('F₀ (min)', pg.evaluate("__kv('#ste-out','F₀')"), 15, 0.001), ('D-waarde (min)', pg.evaluate("__kv('#ste-out','D-waarde')"), 2.5, 0.001)]

@case('RNA-kwaliteit', 'Concentratie', 'Thermo Fisher T042: c = A260 × 40 × verdunning = 0,5 × 40 × 20 = 400 ng/µL')
def _(pg):
    pg.evaluate("__go('rnaq');__set('rq-a260','0,5');__set('rq-df','20');__set('rq-l','1')")
    return [('ng/µL', pg.evaluate("__big('#rq-out')"), 400, 0.0001)]

@case('cDNA-synthese (RT-mix)', 'RNA-volume en mix', 'High-Capacity cDNA RT Kit: 1000 ng uit 412 ng/µL = 2,427 µL; 2× mix per reactie 10 µL, 5 reacties + 10% = 55 µL')
def _(pg):
    pg.evaluate("__go('cdna');__set('cd-in','1000');__set('cd-vr','10');__set('cd-nort','1');__set('cd-mar','10');__tbl('cd-tbl',[['A',412],['B',388],['C',256],['D',1190]],'cdna')")
    v = pg.evaluate("__n([...document.querySelectorAll('#cd-out table')][1].querySelector('tbody tr').cells[1].textContent)")
    return [('RNA monster A (µL)', v, 1000/412, 0.002), ('mastermix (µL)', pg.evaluate("__big('#cd-out')"), 55, 0.001)]

@case('Celpassageplanner', 'Splitsing 1:4', 'N = N₀·2^(t/t_d): 1:4 bij t_d 24 h → 48 h + 12 h herstel = 2 d 12 u')
def _(pg):
    pg.evaluate("__go('passage');__set('ps-td','24');__set('ps-lag','12');__set('ps-n','2e6')")
    t = pg.evaluate("(()=>{ const r=[...document.querySelectorAll('#ps-out tbody tr')].find(r=>r.cells[0].textContent.trim()==='1:4'); const m=r.cells[2].textContent.match(/(\\d+) d (\\d+)/); return +m[1]*24+ +m[2]; })()")
    return [('uren tot confluent', t, 60, 0.001)]

@case('Meetonzekerheid', 'Relatieve onzekerheid', 'GUM/QUAM: √((0,0005/5,844)² + (0,005/√3/0,995)² + (0,4/√6/1000)²) = 0,2914%')
def _(pg):
    pg.evaluate("__go('munc');__set('mu-res','0,1');__set('mu-k','2');__tbl('mu-tbl',[['m',5.844,0.0005,MUT[0]],['P',0.995,0.005,MUT[1]],['V',1000,0.4,MUT[2]]],'munc')")
    import math
    ref = math.sqrt((0.0005/5.844)**2+(0.005/math.sqrt(3)/0.995)**2+(0.4/math.sqrt(6)/1000)**2)*100
    return [('u_c,rel (%)', pg.evaluate("__kv('#mu-out','Relatieve')"), ref, 0.002)]

@case('STR-profielcontrole', 'Piekhoogteverhouding', 'PHR = laagste/hoogste piek: 290/610 = 47,5%; 2 bijdragers bij 4 allelen')
def _(pg):
    pg.evaluate("__go('strchk');__tbl('sc-tbl',[['FGA',21,610],['FGA',24,290],['D8',12,880],['D8',13,930],['D8',14,410],['D8',15,380]],'strchk')")
    phr = pg.evaluate("__n(document.querySelector('#sc-out tbody tr').cells[2].textContent)")
    return [('PHR (%)', phr, 290/610*100, 0.02), ('min. bijdragers', pg.evaluate("__big('#sc-out')"), 2, 0)]

@case('qPCR-plaatindeling', 'Aantal wells', '4 monsters × 3 replicaten + 1 NTC × 3 = 15 wells per doelgen; 2 doelgenen = 30')
def _(pg):
    pg.evaluate("__go('qplate');__set('qp2-fmt','96');__set('qp2-rep','3');__set('qp2-s','A, B, C, D');__set('qp2-t','G1, G2');__set('qp2-std','0');__set('qp2-ntc','1')")
    return [('wells gebruikt', pg.evaluate("__kv('#qp2-out','Wells gebruikt')"), 30, 0)]

# ---------------- Nieuwe tools (v1.15) ----------------
@case('Bloedalcohol (Widmark)', 'Eén drankje, man 80 kg', 'Widmark: 500 mL × 5% × 0,789 = 19,725 g; 19,725/(0,68·80) × 1,055 = 0,3825 g/L; terugrekenen 0,62 + β·1,75 h; Seidl man: 0,31608 − 0,004821·80 + 0,004632·180')
def _(pg):
    pg.evaluate("__go('widmark');__set('wd-sex','m');__set('wd-w','80');__set('wd-h','180');__set('wd-rm','w');__set('wd-b','0,15');__tbl('wd-tbl',[['Bier',500,5,'20:00']],'widmark');__set('wd-m','0,62');__set('wd-mt','01:30');__set('wd-it','23:45');__set('wd-b1','0,10');__set('wd-b2','0,25')")
    peak = pg.evaluate("__big('#wd-out')")
    lo = pg.evaluate("__n(document.querySelectorAll('#wd-out .big')[1].textContent)")
    hi = pg.evaluate("__n(document.querySelectorAll('#wd-out .big')[1].textContent.split('–')[1])")
    pg.evaluate("__set('wd-rm','s')"); r = pg.evaluate("__kv('#wd-out','Verdelingsfactor')")
    return [('piek (g/L)', peak, 19.725/(0.68*80)*1.055, 0.02), ('teruggerekend laag', lo, 0.62+0.10*1.75, 0.01), ('teruggerekend hoog', hi, 0.62+0.25*1.75, 0.01), ('r Seidl', r, 0.31608-0.004821*80+0.004632*180, 0.002)]

@case('Lichaamslengte uit botten', 'Femur man en tibia vrouw', 'Trotter (1970) via Bass (1995): 2,32 × 47,2 + 65,53 = 175,03 cm; vrouw: 2,90 × 36,0 + 61,53 = 165,93 cm, met leeftijdscorrectie −0,06·(50 − 30)')
def _(pg):
    pg.evaluate("__go('stature');['fib','hum','rad','uln','tib'].forEach(k=>__set('sl-'+k,''));__set('sl-sex','m');__set('sl-pop','w');__set('sl-age','');__set('sl-fem','47,2')")
    m = pg.evaluate("__big('#sl-out')")
    pg.evaluate("__set('sl-fem','');__set('sl-sex','v');__set('sl-tib','36');__set('sl-age','50')")
    v = pg.evaluate("__big('#sl-out')")
    return [('man, femur (cm)', m, 2.32*47.2+65.53, 0.001), ('vrouw, tibia, 50 jaar (cm)', v, 2.90*36+61.53-1.2, 0.001)]

@case('Entomologie (graaddagen)', 'Constante temperatuur', '10 dagen van 15 °C met drempel 10 °C geven 5 °C·d per dag; 32 °C·d is na 6,4 dagen bereikt')
def _(pg):
    pg.evaluate("__go('ento');__set('en-base','10');__set('en-add','32');__set('en-off','0');__set('en-meth','avg');__set('en-t',Array(10).fill('15').join('\\n'))")
    return [('minimaal PMI (d)', pg.evaluate("__big('#en-out')"), 6.4, 0.001)]

@case('Glasvergelijking (brekingsindex)', 't-toets van Welch', 'Onafhankelijk berekend met scipy.stats.ttest_ind(equal_var=False)')
def _(pg):
    from scipy import stats
    K = [1.51824, 1.51828, 1.51821, 1.51830, 1.51826, 1.51823, 1.51827, 1.51825, 1.51829, 1.51822]; R = [1.51826, 1.51834, 1.51829, 1.51837]
    pg.evaluate(f"__go('glass');__set('gl-smin','0');__set('gl-crit','4');__set('gl-k','{' '.join(str(v).replace('.',',') for v in K)}');__set('gl-r','{' '.join(str(v).replace('.',',') for v in R)}')")
    t = stats.ttest_ind(R, K, equal_var=False)
    return [('t', pg.evaluate("__kv('#gl-out','t (Welch)')"), t.statistic, 0.002), ('p', pg.evaluate("__kv('#gl-out','p')"), t.pvalue, 0.01)]

@case('Hardy-Weinberg & forensische kengetallen', 'Kengetallen en exacte toets', 'Onafhankelijk in Python: H_e (Nei), PD, PIC, PE = h²(1 − 2hH²); exacte HWE-toets voor twee allelen met de volledige verdeling (Wigginton e.a., Am J Hum Genet 76:887–893, 2005)')
def _(pg):
    import math
    from collections import Counter
    G = [('12','12',30),('12','13',40),('13','13',30)]
    pg.evaluate("__go('hwe');__set('hw-g','12 12 30\\n12 13 40\\n13 13 30')")
    n = 100; nA = 2*30+40; nAB = 40
    def prob(h):
        aa = (nA-h)//2; bb = n-aa-h
        return math.lgamma(n+1)-math.lgamma(aa+1)-math.lgamma(h+1)-math.lgamma(bb+1)+h*math.log(2)+math.lgamma(nA+1)+math.lgamma(2*n-nA+1)-math.lgamma(2*n+1)
    hs = [h for h in range(nA % 2, min(nA, 2*n-nA)+1, 2)]; P = {h: math.exp(prob(h)) for h in hs}; pex = sum(v for v in P.values() if v <= P[nAB]*(1+1e-9))
    p = [0.5, 0.5]; He = 2*n/(2*n-1)*(1-sum(x*x for x in p)); PD = 1-sum((c/n)**2 for _,_,c in G); h = 0.4; Hh = 0.6
    return [('exacte p', pg.evaluate("__big('#hw-out')"), pex, 0.06), ('H_e', pg.evaluate("__kv('#hw-out','H')"), 0.4, 0.001), ('PD', pg.evaluate("__kv('#hw-out','Discriminatiekracht')"), PD, 0.001), ('PE', pg.evaluate("__kv('#hw-out','Uitsluitingskans')"), h*h*(1-2*h*Hh*Hh), 0.002)]

@case('Chromatografie (HPLC/GC)', 'Plaatgetal en resolutie', 'USP <621>: N = 5,54·(4,95/0,110)² = 11 219; R_s = 1,18·(4,95 − 3,42)/(0,082 + 0,110) = 9,40; k = (4,95 − 1,10)/1,10 = 3,50')
def _(pg):
    pg.evaluate("__go('chrom');__set('chr-t0','1,10');__set('chr-wt','h');__tbl('chr-tbl',[['a',3.42,0.082,'',''],['b',4.95,0.110,'','']],'chrom')")
    row = pg.evaluate("[...[...document.querySelectorAll('#chr-out tbody tr')][1].cells].map(td=>__n(td.textContent))")
    return [('k', row[2], 3.5, 0.002), ('N', row[3], 5.54*(4.95/0.110)**2, 0.001), ('R_s', row[7], 1.18*(4.95-3.42)/(0.082+0.110), 0.002)]

@case('Interne standaard & standaardadditie', 'Exacte lijnen', 'IS: verhouding = 0,2·c, monster met verhouding 0,7 → 3,5; standaardadditie: signaal = 0,1 + 0,05·x geeft x_E = 2, × verdunning 5 = 10')
def _(pg):
    pg.evaluate("__go('istd');__set('isd-mode','is');__tbl('isd-tbl',[[1,2000,10000],[2,4000,10000],[5,10000,10000],[10,20000,10000]],'istd');__tbl('isd-unk',[['M',7000,10000,1]],'istd')")
    a = pg.evaluate("__big('#isd-out')")
    pg.evaluate("__set('isd-mode','sa');__set('isd-df','5');__tbl('isd-sa',[[0,0.1],[2,0.2],[4,0.3],[6,0.4]],'istd')")
    return [('IS-monster', a, 3.5, 0.001), ('standaardadditie', pg.evaluate("__big('#isd-out')"), 10, 0.001)]

@case('Waterhardheid (EDTA-titratie)', 'Totale hardheid', 'ISO 6059: 0,0100 M × (12,35 − 0,05) mL / 50,00 mL = 2,460 mmol/L = 13,79 °dH (× 5,6077)')
def _(pg):
    pg.evaluate("__go('edta');__set('ed-c','0,0100');__set('ed-vs','50');__set('ed-vt','12,35');__set('ed-vb','0,05');__set('ed-vca','')")
    return [('mmol/L', pg.evaluate("__big('#ed-out')"), 2.46, 0.001), ('°dH', pg.evaluate("__kv('#ed-out','Duitse')"), 2.46*5.60774, 0.002)]

@case('Buffercapaciteit', 'Eenwaardig zuur', 'Van Slyke: β = 2,303·(K_w/[H⁺] + [H⁺] + C·K_a[H⁺]/(K_a + [H⁺])²), pKₐ 7,20, C = 50 mM, pH 6,80')
def _(pg):
    import math
    h = 10**-6.8; Ka = 10**-7.2; C = 0.05; b = 2.303*(1e-14/h + h + C*Ka*h/(Ka+h)**2)*1000
    pg.evaluate("__go('bufcap');__set('bc-pka','7.20');__set('bc-c','50');__set('bc-ph','6,80')")
    return [('β (mM/pH)', pg.evaluate("__big('#bc-out')"), b, 0.003)]

@case('Oplosbaarheid (Ksp)', 'AgCl en CaF₂', 'AgCl in 0,01 M Cl⁻: s = (−0,01 + √(10⁻⁴ + 4K_sp))/2; CaF₂ zuiver water: s = (K_sp/4)^(1/3)')
def _(pg):
    import math
    pg.evaluate("__go('ksp');__set('ks-k','1,77e-10');__set('ks-x','1');__set('ks-y','1');__set('ks-cc','0');__set('ks-ca','0,01');__set('ks-qc','');__set('ks-qa','')")
    a = pg.evaluate("__big('#ks-out')")
    pg.evaluate("__set('ks-k','3,45e-11');__set('ks-y','2');__set('ks-ca','0')")
    c = pg.evaluate("__big('#ks-out')")
    return [('AgCl met Cl⁻ (mol/L)', a, (-0.01+math.sqrt(1e-4+4*1.77e-10))/2, 0.005), ('CaF₂ (mol/L)', c, (3.45e-11/4)**(1/3), 0.005)]

@case('Assaykwaliteit (Z′-factor)', 'Z′', 'Zhang e.a. (1999): Z′ = 1 − 3(σp + σn)/|μp − μn|, onafhankelijk berekend met numpy (SD met n − 1)')
def _(pg):
    import numpy as np
    P = [1.80, 1.85, 1.90, 1.82, 1.88, 1.86, 1.79, 1.91]; N = [0.20, 0.22, 0.19, 0.21, 0.23, 0.20, 0.18, 0.22]
    z = 1-3*(np.std(P, ddof=1)+np.std(N, ddof=1))/abs(np.mean(P)-np.mean(N))
    pg.evaluate(f"__go('zprime');__set('zp-pos','{' '.join(str(v).replace('.',',') for v in P)}');__set('zp-neg','{' '.join(str(v).replace('.',',') for v in N)}');__set('zp-s','')")
    return [('Z′', pg.evaluate("__big('#zp-out')"), z, 0.002)]

@case('Assaykwaliteit (Z′-factor)', 'Herhalingen controleren (CV en Grubbs)', 'ISO 5725-2:1994 tabel 5: kritieke waarde van Grubbs 1,715 voor n = 5 (α = 0,05). Met de hand: 10,0 10,2 10,1 10,3 12,9 geeft x̄ = 10,7, s = 1,2349, CV = 11,54 % en G = 2,2/1,2349 = 1,782 > 1,715, dus 12,9 is een uitschieter; 1 1,1 0,9 1,05 geeft G = 1,32 < 1,481 (n = 4) en CV 8,4 %, geen melding')
def _(pg):
    pg.evaluate("__go('zprime');__set('zp-pos','10 10,2 10,1 10,3 12,9');__set('zp-neg','1 1,1 0,9 1,05');__set('zp-s','')"); pg.wait_for_timeout(100)
    r = pg.evaluate("[...document.querySelectorAll('#zp-out [data-reps]')].map(e=>[e.dataset.reps, e.textContent])")
    cv = pg.evaluate("t=>__n(t.split('CV')[1])", r[0][1])
    return [('positief: uitschieter gemeld', 1 if r[0][0] == 'out' and '12,9' in r[0][1] else 0, 1, 0), ('CV positief (%)', cv, 11.54, 0.005),
            ('negatief: geen melding', 1 if r[1][0] == 'ok' else 0, 1, 0)]

@case('RNA-kwaliteit', 'Zuiverheid tegen het verwachte bereik', 'Thermo Scientific T042 (NanoDrop): zuiver RNA heeft A₂₆₀/A₂₈₀ ≈ 2,0 en A₂₆₀/A₂₃₀ ≈ 2,0–2,2; Labkit gebruikt 1,8–2,2 en ≥ 1,8. A₂₆₀ 0,5 met A₂₈₀ 0,25 geeft 2,0 (binnen), met A₂₈₀ 0,32 geeft 1,5625 (onder)')
def _(pg):
    pg.evaluate("__go('rnaq');__set('rq-a260','0,5');__set('rq-a280','0,25');__set('rq-a230','0,24')"); pg.wait_for_timeout(100)
    a = pg.evaluate("[...document.querySelectorAll('#rq-out [data-range]')].map(e=>e.dataset.range)")
    pg.evaluate("__set('rq-a280','0,32')"); pg.wait_for_timeout(100)
    b = pg.evaluate("[...document.querySelectorAll('#rq-out [data-range]')].map(e=>e.dataset.range)")
    pg.evaluate("__set('rq-a280','0,262');__set('rq-a230','0,251')")
    return [('260/280 = 2,0 binnen', 1 if a[:2] == ['in', 'in'] else 0, 1, 0), ('260/280 = 1,56 onder', 1 if b[0] == 'low' else 0, 1, 0)]

@case('Assaykwaliteit (Z′-factor)', 'Plaatlezer-venster: putjes aanwijzen', 'Zelftest: de Tecan-export uit tests/fixtures/platereader (waarde = 0,05 + 0,1·rij + 0,013·kolom) in het venster Plaatlezer-bestand; rij B als positief en rij A als negatief aanwijzen geeft dezelfde Z′ als die 24 waarden met de hand (Zhang e.a. 1999, numpy met n − 1). ELISA krijgt hetzelfde bestand als absorptieblok van 8 × 12, Standaardcurve als plaatblok')
def _(pg):
    import numpy as np
    txt = open(ROOT / 'tests' / 'fixtures' / 'platereader' / 'tecan.csv', encoding='utf8').read()
    P = [round(0.05 + 0.1 + 0.013 * c, 3) for c in range(12)]; N = [round(0.05 + 0.013 * c, 3) for c in range(12)]
    z = 1 - 3 * (np.std(P, ddof=1) + np.std(N, ddof=1)) / abs(np.mean(P) - np.mean(N))
    pg.evaluate("__go('zprime'); document.getElementById('zp-pwiz').click()"); pg.wait_for_timeout(200)
    pg.evaluate(f"__pw.load({txt!r})")
    fmt = pg.evaluate("__pw.st.res.format")
    pg.evaluate("""(()=>{ const g=document.querySelector('.lk-modal [data-pw-grid]'), click=id=>g.querySelector('[data-w="'+id+'"]').click();
      document.querySelector('.lk-modal [data-pw-role="pos"]').click(); for(let c=1;c<=12;c++) click('B'+c);
      document.querySelector('.lk-modal [data-pw-role="neg"]').click(); for(let c=1;c<=12;c++) click('A'+c);
      document.querySelector('.lk-modal [data-pw-ok]').click(); })()"""); pg.wait_for_timeout(300)
    pg.evaluate("document.querySelectorAll('.lk-modal').forEach(m=>m.remove())")
    got = pg.evaluate("__big('#zp-out')")
    pg.evaluate("__go('elisa'); document.getElementById('el-pwiz').click()"); pg.wait_for_timeout(200)
    pg.evaluate(f"__pw.load({txt!r}); document.querySelector('.lk-modal [data-pw-ok]').click()"); pg.wait_for_timeout(300)
    pg.evaluate("document.querySelectorAll('.lk-modal').forEach(m=>m.remove())")
    el = pg.evaluate("(()=>{ const l=document.getElementById('el-a').value.split('\\n'); return [l.length, l[0].split('\\t').length, l[1].split('\\t')[0]]; })()")
    pg.evaluate("__go('curve'); document.getElementById('s-pwiz').click()"); pg.wait_for_timeout(200)
    pg.evaluate(f"__pw.load({txt!r}); document.querySelector('.lk-modal [data-pw-ok]').click()"); pg.wait_for_timeout(300)
    pg.evaluate("document.querySelectorAll('.lk-modal').forEach(m=>m.remove())")
    cv = pg.evaluate("Object.keys(parsePlate(document.getElementById('s-ptxt').value)).length")
    pg.evaluate("__go('elisa'); document.getElementById('el-a').value=''")
    return [('herkend als Tecan', int(fmt == 'tecan'), 1, 0), ('Z′', got, z, 0.002), ('ELISA: 8 rijen', el[0], 8, 0), ('ELISA: 12 kolommen', el[1], 12, 0),
            ('ELISA: B1', float(el[2]), 0.15, 0.001), ('Standaardcurve: 8 rijen', cv, 8, 0)]

@case('Transfectie (Lipofectamine 3000)', '6-well', 'Thermo Fisher MAN0009872: 6-well 2 × 125 µL Opti-MEM, 2,5 µg DNA, 5 µL P3000, 7,5 µL Lipofectamine 3000 (hoog)')
def _(pg):
    pg.evaluate("__go('transfect');__set('trf-type','dna');__set('trf-fmt','5');__set('trf-dose','hi');__set('trf-n','1');__set('trf-x','0');__set('trf-st','1')")
    rows = pg.evaluate("[...document.querySelectorAll('#trf-out table')].map(t=>[...t.querySelectorAll('tbody tr')].map(r=>__n(r.cells[1].textContent)))")
    return [('Opti-MEM per buis (µL)', rows[0][0], 125, 0.001), ('DNA (µL van 1 µg/µL)', rows[0][1], 2.5, 0.001), ('P3000 (µL)', rows[0][2], 5, 0.001), ('Lipofectamine 3000 (µL)', rows[1][1], 7.5, 0.001)]

@case('Viabiliteit (trypaanblauw)', 'Neubauer-telling', 'Strober (2015): 182 levend / 4 vierkanten × 2 × 10⁴ = 9,10 × 10⁵ per mL; viabiliteit 182/196 = 92,86%')
def _(pg):
    pg.evaluate("__go('viab');__set('vb-l','182');__set('vb-d','14');__set('vb-sq','4');__set('vb-df','2')")
    return [('levend/mL', pg.evaluate("__big('#vb-out')"), 9.1e5, 0.001), ('viabiliteit (%)', pg.evaluate("__kv('#vb-out','Viabiliteit')"), 182/196*100, 0.001)]

@case('Desinfectietest (log-reductie)', 'EN 1276', 'N = 3,0 × 10⁸ kve/mL, N₀ = N/10, N_a = 300 kve/mL: R = lg(3 × 10⁷) − lg 300 = 5,00')
def _(pg):
    pg.evaluate("__go('desinf');__set('ds-req','5');__set('ds-dil','10');__set('ds-dl','140');__tbl('ds-tbl',[['org',3e8,300]],'desinf')")
    r = pg.evaluate("__n(document.querySelector('#ds-out tbody tr').cells[3].textContent)")
    return [('reductie (lg)', r, 5.0, 0.001)]

@case('Bland-Altman (methodevergelijking)', 'Bias en grenzen', 'Bland & Altman (1986): d̄ ± 1,96·s_d, onafhankelijk berekend met numpy')
def _(pg):
    import numpy as np
    A = [4.8, 6.2, 7.9, 5.5, 9.8, 3.1, 6.7, 8.4]; B = [5.1, 6.0, 8.3, 5.9, 10.4, 3.0, 7.2, 8.6]
    d = np.array(B)-np.array(A); b = d.mean(); s = d.std(ddof=1)
    pg.evaluate("__go('bland');__set('ba-m','abs');__set('ba-lim','');__set('ba-d',"+repr('\n'.join(f"{a} {c}".replace('.',',') for a,c in zip(A,B)))+")")
    lo = pg.evaluate("__kv('#ba-out','Grenzen')"); hi = pg.evaluate("__n(([...document.querySelectorAll('#ba-out dt')].find(d=>d.textContent.startsWith('Grenzen')).nextElementSibling.textContent.split('–')[1]))")
    return [('bias', pg.evaluate("__big('#ba-out')"), b, 0.002), ('ondergrens', lo, b-1.96*s, 0.003), ('bovengrens', hi, b+1.96*s, 0.003)]

@case('ROC-curve & diagnostische test', 'AUC', 'AUC = U/(n_p·n_n) uit scipy.stats.mannwhitneyu')
def _(pg):
    from scipy import stats
    P = [2.8, 3.5, 1.9, 4.2, 3.1, 2.4, 5.0, 3.8, 2.2]; N = [1.1, 0.8, 1.5, 2.0, 0.6, 2.4, 1.9, 0.9, 1.2, 2.6]
    U = stats.mannwhitneyu(P, N).statistic
    pg.evaluate(f"__go('roc');__set('ro-dir','hi');__set('ro-c','');__set('ro-p','{' '.join(str(v).replace('.',',') for v in P)}');__set('ro-n','{' '.join(str(v).replace('.',',') for v in N)}')")
    return [('AUC', pg.evaluate("__big('#ro-out')"), U/(len(P)*len(N)), 0.002)]

@case('Overlevingscurve (Kaplan-Meier)', 'Mediaan en log-ranktoets', 'scipy.stats.ecdf (Kaplan-Meier) en scipy.stats.logrank op dezelfde gecensureerde data')
def _(pg):
    from scipy import stats
    import numpy as np
    g1 = [(3,1),(5,1),(6,1),(6,0),(8,1),(9,1),(11,1),(12,0),(14,1),(15,0)]; g2 = [(5,1),(8,0),(10,1),(12,1),(14,0),(16,1),(18,0),(20,1),(22,0),(25,0)]
    cd = lambda g: stats.CensoredData(uncensored=[t for t,e in g if e], right=[t for t,e in g if not e])
    lr = stats.logrank(cd(g1), cd(g2))
    sf = stats.ecdf(cd(g1)).sf; med = sf.quantiles[np.argmax(sf.probabilities <= 0.5)]
    txt = '\\n'.join([f"controle {t} {e}" for t,e in g1]+[f"behandeld {t} {e}" for t,e in g2])
    pg.evaluate(f"__go('km');__set('km-d','{txt}')")
    chi = pg.evaluate("(()=>{ const dt=[...document.querySelectorAll('#km-out dt')].find(d=>d.textContent.startsWith('Log')); return __n(dt.nextElementSibling.textContent.split('=')[1]); })()")
    p = pg.evaluate("(()=>{ const dt=[...document.querySelectorAll('#km-out dt')].find(d=>d.textContent.startsWith('Log')); return __n(dt.nextElementSibling.textContent.split('p')[1]); })()")
    m = pg.evaluate("__n(document.querySelector('#km-out tbody tr').cells[3].textContent)")
    return [('mediaan controle', m, float(med), 0.001), ('χ²', chi, lr.statistic**2, 0.005), ('p', p, lr.pvalue, 0.02)]

@case('Bland-Altman (methodevergelijking)', 'Log-verhouding', 'Bland & Altman (1999), §5: d = ln(B/A), verhouding e^d̄ en grenzen e^(d̄ ± 1,96·s_d); onafhankelijk berekend met numpy')
def _(pg):
    import numpy as np
    A = [4.8, 6.2, 7.9, 5.5, 9.8, 3.1, 6.7, 8.4]; B = [5.1, 6.0, 8.3, 5.9, 10.4, 3.0, 7.2, 8.6]
    d = np.log(np.array(B) / np.array(A)); b = d.mean(); s = d.std(ddof=1)
    pg.evaluate("__go('bland');__set('ba-m','log');__set('ba-lim','');__set('ba-d',"+repr('\n'.join(f"{a} {c}".replace('.',',') for a,c in zip(A,B)))+")")
    lo = pg.evaluate("__kv('#ba-out','Grenzen')"); hi = pg.evaluate("__n(([...document.querySelectorAll('#ba-out dt')].find(d=>d.textContent.startsWith('Grenzen')).nextElementSibling.textContent.split('–')[1]))")
    out = [('verhouding B/A', pg.evaluate("__big('#ba-out')"), np.exp(b), 0.005), ('ondergrens', lo, np.exp(b-1.96*s), 0.005), ('bovengrens', hi, np.exp(b+1.96*s), 0.005)]
    pg.evaluate("__set('ba-m','abs')")
    return out

@case('ROC-curve & diagnostische test', 'Kruistabel bij de Youden-afkapwaarde', 'Youden (1950): J = sens + spec − 1, maximaal over alle afkapwaarden (waarde ≥ afkap = positief); aantallen met de hand geteld in Python')
def _(pg):
    P = [2.8, 3.5, 1.9, 4.2, 3.1, 2.4, 5.0, 3.8, 2.2]; N = [1.1, 0.8, 1.5, 2.0, 0.6, 2.4, 1.9, 0.9, 1.2, 2.6]
    best = max(sorted(set(P + N), reverse=True), key=lambda c: sum(v >= c for v in P) / len(P) + sum(v < c for v in N) / len(N))
    tp = sum(v >= best for v in P); tn = sum(v < best for v in N)
    pg.evaluate(f"__go('roc');__set('ro-dir','hi');__set('ro-c','');__set('ro-p','{' '.join(str(v).replace('.',',') for v in P)}');__set('ro-n','{' '.join(str(v).replace('.',',') for v in N)}')")
    cell = lambda r, c: pg.evaluate(f"__n(document.querySelectorAll('#ro-cm tbody tr')[{r}].cells[{c}].textContent)")
    return [('echt positief, test positief', cell(0, 1), tp, 0), ('vals positief', cell(0, 2), len(N) - tn, 0),
            ('vals negatief', cell(1, 1), len(P) - tp, 0), ('echt negatief', cell(1, 2), tn, 0)]

@case('Overlevingscurve (Kaplan-Meier)', 'Aantal at risk', 'Aantal met tijd ≥ t op 0, 5, …, 25 (zoals de risk table van survminer::ggsurvplot), met de hand geteld in Python')
def _(pg):
    g1 = [(3,1),(5,1),(6,1),(6,0),(8,1),(9,1),(11,1),(12,0),(14,1),(15,0)]; g2 = [(5,1),(8,0),(10,1),(12,1),(14,0),(16,1),(18,0),(20,1),(22,0),(25,0)]
    txt = '\\n'.join([f"controle {t} {e}" for t,e in g1]+[f"behandeld {t} {e}" for t,e in g2])
    pg.evaluate(f"__go('km');__set('km-d','{txt}')")
    rows = pg.evaluate("[...document.querySelectorAll('#km-risk tbody tr')].map(r=>[...r.cells].slice(1).map(c=>__n(c.textContent)))")
    out = []
    for gi, g in enumerate((g1, g2)):
        for ti, t in enumerate(range(0, 30, 5)):
            out.append((f"{'controle' if gi == 0 else 'behandeld'} op t = {t}", rows[gi][ti], sum(x >= t for x, _ in g), 0))
    return out

@case('Statistiek', 'Zin in APA-stijl', 'Student (1908), twee groepen: scipy.stats.ttest_ind (gelijke varianties, zoals de F-toets kiest) en Cohen d met de gepoolde s; APA 7 §6.36–6.46')
def _(pg):
    from scipy import stats
    import numpy as np
    a = [0.7, -1.6, -0.2, -1.2, -0.1, 3.4, 3.7, 0.8, 0.0, 2.0]; b = [1.9, 0.8, 1.1, 0.1, -0.1, 4.4, 5.5, 1.6, 4.6, 3.4]
    r = stats.ttest_ind(a, b); sp = np.sqrt((np.var(a, ddof=1) + np.var(b, ddof=1)) / 2); d = (np.mean(a) - np.mean(b)) / sp
    pg.evaluate("__go('stat');__set('st-alpha','0.05');__set('st-side','2');__set('st-a','0,7 -1,6 -0,2 -1,2 -0,1 3,4 3,7 0,8 0,0 2,0');__set('st-b','1,9 0,8 1,1 0,1 -0,1 4,4 5,5 1,6 4,6 3,4');__set('st-test','t2')")
    txt = pg.evaluate("document.getElementById('st-apa-txt').textContent")
    num = lambda s: float(s.strip().replace('−', '-').replace(',', '.'))
    df = num(txt.split('(')[1].split(')')[0]); tv = num(txt.split('=')[1].split(', p')[0])
    pv = num('0,' + txt.split('p = ,')[1][:3])   # APA: p zonder voorloopnul
    dv = num(txt.split('d =')[1])
    pg.evaluate("__set('st-test','desc')")
    return [('df', df, 18, 0), ('t (2 decimalen)', tv, round(r.statistic, 2), 0.001), ('p (3 decimalen)', pv, round(r.pvalue, 3), 0.001), ('d (2 decimalen)', dv, round(d, 2), 0.001)]

@case('Significante cijfers & afronden', 'Afronden en onzekerheid', 'Half naar boven: 0,004565 → 0,00457; half naar even: 0,00456; 9,995 → 10,0; GUM §7.2.6: 0,0045650 ± 0,0000234 → 0,004565 ± 0,000023')
def _(pg):
    pg.evaluate("__go('sigfig');__set('sf-x','0,004565');__set('sf-n','3');__set('sf-m','up');__set('sf-u','')")
    up = pg.evaluate("__big('#sf-out')")
    pg.evaluate("__set('sf-m','even')"); ev = pg.evaluate("__big('#sf-out')")
    pg.evaluate("__set('sf-m','up');__set('sf-x','9,995')"); nn = pg.evaluate("document.querySelector('#sf-out .big').textContent.trim()")
    pg.evaluate("__set('sf-x','0,0045650');__set('sf-u','0,0000234');__set('sf-ud','2')"); u = pg.evaluate("document.querySelectorAll('#sf-out .big')[1].textContent.trim()")
    return [('half naar boven', up, 0.00457, 0), ('half naar even', ev, 0.00456, 0), ('9,995 → 3 cijfers', 1 if nn=='10,0' else 0, 1, 0), ('met onzekerheid', 1 if u=='0,004565 ± 0,000023' else 0, 1, 0)]

@case('Welke pipet?', '15 µL', 'ISO 8655-2 grenzen voor 20 µL: e_s 1% = 0,2 µL, CV 0,5% = 0,1 µL; P20 heeft de kleinste totale fout')
def _(pg):
    pg.evaluate("__go('pipkeus');__set('pk-v','15');__set('pk-set','2 10 20 100 200 1000')")
    return [('beste pipet', pg.evaluate("__big('#pk-out')"), 20, 0), ('e_s (µL)', pg.evaluate("__kv('#pk-out','Systematische')"), 0.2, 0.001)]

@case('QR-code (delen)', 'QR-code leesbaar', 'QR-code volgens ISO/IEC 18004, gecontroleerd door de QR-decoder van OpenCV')
def _(pg):
    import base64, cv2, numpy as np
    out = []
    for t in ['S-001', 'https://svgbml.github.io/labkit_public/?d=zAbC#widmark', 'X'*300]:
        u = pg.evaluate("t=>{ const n=qrMatrix(t,'M').length, s=Math.max(4,Math.ceil(800/(n+8))), c=document.createElement('canvas'); c.width=c.height=(n+8)*s; drawQR(c.getContext('2d'),t,0,0,c.width,'M'); return c.toDataURL(); }", t)
        img = cv2.imdecode(np.frombuffer(base64.b64decode(u.split(',')[1]), np.uint8), cv2.IMREAD_GRAYSCALE)
        v, _, _ = cv2.QRCodeDetector().detectAndDecode(img)
        if v != t:
            try: v, _, _ = cv2.QRCodeDetectorAruco().detectAndDecode(img)
            except Exception: pass
        out.append((f'decodeert ({len(t)} tekens)', 1 if v == t else 0, 1, 0))
    return out

# ---------------- v1.16: bugfixes en nieuwe modules ----------------
@case('Verdunning', 'Eigen eenheid per concentratie', '50 mM naar 2,5 µM in 25 mL: V₁ = 2,5 × 10⁻⁶ × 25 mL / 0,050 = 1,25 µL; C₂ > C₁ geeft een foutmelding')
def _(pg):
    pg.evaluate("__go('verdunning');__set('d-c1u','mM');__set('d-c2u','µM');__set('d-c1','50');__set('d-c2','2,5');__set('d-v1','');__set('d-v2u','mL');__set('d-v2','25')")
    v = pg.evaluate("__big('#d-out')")
    pg.evaluate("__set('d-c2u','mM');__set('d-c2','80')"); bad = pg.evaluate("document.querySelector('#d-out').textContent.includes('niet hoger zijn dan')||document.querySelector('#d-out').textContent.includes('cannot be higher')")
    pg.evaluate("__set('d-c1u','X');__set('d-c2u','X');__set('d-c1','50');__set('d-c2','1');__set('d-v2','500')")
    return [('V₁ (µL)', v, 1.25, 0.001), ('foutmelding bij C₂ > C₁', 1 if bad else 0, 1, 0)]

@case('Verdunning', 'Verdunningsreeks 1:10 × 5', 'Seriële verdunning (Harris, Quantitative Chemical Analysis): 1000 µL per buis, factor 10 → 100 µL over, 900 µL verdunningsmiddel; 10⁹ → buis 5 = 10⁴')
def _(pg):
    pg.evaluate("__go('verdunning');__set('d-mode','reeks')")
    pg.wait_for_timeout(100)
    pg.evaluate("__set('d-c1u','X');__set('d-c1','1000000000');__set('ds-f','10');__set('ds-n','5');__set('ds-v','1000')")
    pg.wait_for_timeout(100)
    r = pg.evaluate("[...document.querySelectorAll('#d-out tbody tr')].map(tr=>[...tr.cells].map(c=>c.textContent))")
    pg.evaluate("__set('d-mode','een')")
    num = lambda x: float(''.join(ch for ch in x.split()[0] if ch.isdigit()))  # whole numbers only: separators dropped
    return [('buis 5 (X)', num(r[5][3]), 1e4, 0.001), ('overdracht (µL)', num(r[1][1]), 100, 0), ('verdunningsmiddel (µL)', num(r[1][2]), 900, 0)]

@case('Eenheden omrekenen', 'Tweewegomrekening', '0,9% NaCl (58,44 g/mol) = 9 g/L = 154 mmol/L; typen in het mM-vak geeft 0,9% terug')
def _(pg):
    pg.evaluate("__go('units');__set('un-mw','58,44');__set('un2-pct','0,9')"); pg.wait_for_timeout(100)
    mm = pg.evaluate("document.getElementById('un2-mM').value")
    pg.evaluate("__set('un2-mM','154')"); pg.wait_for_timeout(100)
    pc = pg.evaluate("document.getElementById('un2-pct').value")
    f = lambda x: float(x.replace(',', '.'))
    return [('mM', f(mm), 154.0, 0.002), ('% w/v', f(pc), 0.9, 0.002)]

@case('Verdunning', 'Antistofverdunning met overmaat', 'Onafhankelijk berekend: 1:1000, 2 blots × 10 mL + 10% = 22 mL → 22 µL antistof en 21,978 mL buffer; met +1 reactie 3 × 10 mL → 30 µL')
def _(pg):
    pg.evaluate("__go('verdunning');__set('ab-d','1000');__set('ab-u','mL');__set('ab-v','10');__set('ab-k','2');__set('ab-ov','pct');__set('ab-x','10')")
    pg.wait_for_timeout(100)
    ab = pg.evaluate("__big('#ab-out')"); buf = pg.evaluate("__kv('#ab-out','Buffer')")
    pg.evaluate("__set('ab-ov','plus1')"); pg.wait_for_timeout(100)
    p1 = pg.evaluate("__big('#ab-out')")
    pg.evaluate("__set('ab-ov','pct')")
    return [('antistof (µL)', ab, 22, 0.001), ('buffer (mL)', buf, 21.978, 0.001), ('antistof met +1 reactie (µL)', p1, 30, 0.001)]

@case('Telkamer', 'Komma als scheidingsteken', '"12,15,14,18" zijn vier vaktellingen: gemiddeld 14,75 per vak')
def _(pg):
    pg.evaluate("__go('telkamer');__set('k-ch','0.1');kSq();__set('k-sq','1');__set('k-live','12,15,14,18');__set('k-dead','');__set('k-df','1')")
    return [('vakken', pg.evaluate("__kv('#k-out','Vakken')"), 4, 0), ('cellen/mL', pg.evaluate("__big('#k-out')"), 14.75e4, 0.01)]

@case('Verdunningsreeks & KVE', 'ISO 7218 en ontelbare platen', 'NEN-EN-ISO 7218 §10.3.2: N = ΣC / (V × (n₁ + 0,1·n₂) × d) = 422 / (0,1 × 2,2 × 10⁻²) = 1,9 × 10⁵; ">300" telt als ontelbaar')
def _(pg):
    pg.evaluate("__go('reeks');__set('r-f','10');__set('r-n','3');__set('r-pv','0,1');__set('r-range','10-300-iso')")
    pg.evaluate("(()=>{ const s=(i,j,v)=>{ const el=document.querySelectorAll('#r-tbl tbody tr')[i].querySelectorAll('input')[j]; el.value=v; el.dispatchEvent(new Event('input',{bubbles:true})); }; s(0,0,'>300');s(0,1,'ontelbaar');s(1,0,'168');s(1,1,'215');s(2,0,'14');s(2,1,'25'); })()")
    return [('KVE/mL', pg.evaluate("__big('#r-out')"), 422/(0.1*0.022), 0.03), ('telbare platen', pg.evaluate("__kv('#r-out','Telbare')"), 4, 0)]

@case('DNA-kwantificatie', 'Ratio met A₃₂₀-correctie', '(A₂₆₀ − A₃₂₀)/(A₂₈₀ − A₃₂₀) = (1,00 − 0,05)/(0,55 − 0,05) = 1,90')
def _(pg):
    pg.evaluate("__go('dna');__set('n-a260','1,00');__set('n-a280','0,55');__set('n-a230','0,50');__set('n-a320','0,05')")
    return [('260/280', pg.evaluate("__kv('#n-out','A₂₆₀/A₂₈₀')"), 1.9, 0.003), ('260/230', pg.evaluate("__kv('#n-out','A₂₆₀/A₂₃₀')"), 0.95/0.45, 0.003)]

@case('Oplossing & buffer', 'Hydraatvariant', '10 mM Na₂HPO₄·7H₂O (268,07 g/mol) in 1 L = 2,681 g')
def _(pg):
    pg.evaluate("__go('oplossing');__set('o-v','1');__set('o-vu','L');__tbl('o-tbl',[['Na₂HPO₄',141.96,10,'mM']],'oplossing')")
    pg.evaluate("(()=>{ const h=document.querySelector('#o-tbl tbody tr [data-k=h]'); h.value='2'; h.dispatchEvent(new Event('input',{bubbles:true})); })()")
    return [('afwegen (g)', pg.evaluate("__n(document.querySelector('#o-tbl tbody tr [data-k=out]').textContent)"), 2.6807, 0.001)]

@case('Enzymkinetiek', 'Eadie-Hofstee', 'Exacte Michaelis-Menten-data (V_max 100, K_m 2): v tegen v/[S] heeft helling −K_m en y-asafsnede V_max')
def _(pg):
    S = [0.5, 1, 2, 4, 8, 16]; rows = [[s, round(100*s/(2+s), 6), ''] for s in S]
    pg.evaluate(f"__go('enzym');__tbl('k-tbl',{rows},'enzym')")
    r = pg.evaluate("(()=>{ const tr=[...document.querySelectorAll('#k-res table')].pop().querySelectorAll('tbody tr')[2]; return [__n(tr.cells[2].textContent),__n(tr.cells[3].textContent)]; })()")
    return [('helling', r[0], -2, 0.002), ('y-asafsnede', r[1], 100, 0.002)]

@case('Enzymkinetiek', 'Remmingstype (AICc, Akaike-gewichten)', 'Exacte competitieve data (V_max 100, K_m 2, K_i 1; [S] 0,5–16; [I] 0, 1, 3): Copeland, Enzymes (2e dr., Wiley 2000) hfst. 8 voor v = V[S]/(K_m(1+[I]/K_i)+[S]); Burnham & Anderson 2002 voor AICc = n·ln(RSS/n) + 2k + 2k(k+1)/(n−k−1) en w = exp(−Δ/2)/Σ. Het gemengde model bevat het competitieve en past even exact, dus alleen de AICc-straf scheidt ze: w = 1/(1+exp(−Δ/2)) met Δ = AICc(k=4) − AICc(k=3) bij gelijke RSS (0,84 bij n = 18; > 0,9 is hier niet haalbaar)')
def _(pg):
    import math
    rows = '\\n'.join(f'{s} {round(100*s/(2*(1+i)+s), 6)} {i}' for i in (0, 1, 3) for s in (0.5, 1, 2, 4, 8, 16))
    pg.evaluate(f"__go('enzym');__set('ki-d','{rows}'.replace(/\\./g,','))")
    n = 18; aicc = lambda k: 2*k + 2*k*(k+1)/(n-k-1)
    w = 1/(1+math.exp(-(aicc(4)-aicc(3))/2))
    return [('Ki', pg.evaluate("__kv('#ki-det','Ki')"), 1.0, 0.005), ('Km', pg.evaluate("__kv('#ki-det','Km')"), 2.0, 0.005),
            ('Vmax', pg.evaluate("__kv('#ki-det','Vmax')"), 100.0, 0.005),
            ('Akaike-gewicht competitief (%)', pg.evaluate("__cells('#ki-det tr.hl td:nth-child(3)')[0]"), w*100, 0.01),
            ('beste model is competitief', 1 if pg.evaluate("document.querySelector('#ki-det tr.hl td').textContent") == 'Competitief' else 0, 1, 0)]

@case('Plasmidekaart', 'pFA6a-kanMX6 uit GenBank', 'Het GenBank-bestand zelf (Addgene 39296, tests/fixtures/pFA6a-kanMX6.gb: 3938 bp circulair, SP6-promotor op 3922..2 over het nulpunt) en Biopython Bio.Restriction (REBASE): 22 van de 50 enzymen knippen één keer, EcoRI op 1517 en BamHI op 44')
def _(pg):
    gb = (ROOT / 'tests' / 'fixtures' / 'pFA6a-kanMX6.gb').read_text(encoding='utf-8')
    pg.evaluate("gb=>{__go('plasmid');__set('pl-enz','');__set('pl-uniq',true);__set('pl-prim','');__set('pl-seq',gb)}", gb)
    kv = lambda lab: pg.evaluate("l=>__kv('#pl-out',l)", lab)
    # de knipplaatsentabel is de tweede tabel in de uitvoer; zoek de rij van een enzym op
    site = lambda e: pg.evaluate("e=>{const tb=[...document.querySelectorAll('#pl-out table')][1];"
                                 "const r=[...tb.querySelectorAll('tbody tr')].find(r=>r.cells[0].textContent.trim()===e);"
                                 "return r?__n(__el(r.cells[1])):NaN}", e)
    # het kenmerk dat over het nulpunt loopt staat in de eerste tabel
    sp6 = pg.evaluate("{const tb=document.querySelector('#pl-out table');"
                      "const r=[...tb.querySelectorAll('tbody tr')].find(r=>/SP6 promoter/.test(r.cells[0].textContent));"
                      "r?__n(__el(r.cells[2])):NaN}")
    return [('lengte (bp)', kv('Lengte'), 3938, 0), ('GC (%)', kv('GC'), 47.92, 0.001),
            ('kenmerken', kv('Kenmerken'), 18, 0), ('enzymen die één keer knippen', kv('Enzymen'), 22, 0),
            ('EcoRI (positie)', site('EcoRI'), 1517, 0), ('BamHI (positie)', site('BamHI'), 44, 0),
            ('SP6-promotor over het nulpunt (start)', sp6, 3922, 0)]

@case('Alignment bekijken', 'Zes formaten tegen Biopython', 'Bestanden uit de testsuite van Biopython (tests/fixtures/aln: Clustal opuntia.aln, dezelfde als FASTA, PHYLIP one.phy, NEXUS test_Nexus_input.nex met geneste commentaren en een naam met _ en met aanhalingstekens, GCG MSF W_prot.msf, PIR clustalw.pir) en hun lezing door Biopython Bio.AlignIO (biopython.json): aantal sequenties, lengte en namen')
def _(pg):
    import json
    D = ROOT / 'tests' / 'fixtures' / 'aln'
    ref = json.loads((D / 'biopython.json').read_text(encoding='utf-8'))
    pg.evaluate("__go('aln')")
    out = []
    for f, r in ref.items():
        if f.startswith('_'): continue
        if f == 'opuntia.aln':  # één bestand via de bestandskiezer, zoals een gebruiker het opent
            pg.set_input_files('#al-file', str(D / f)); pg.wait_for_timeout(300)
        else:
            pg.evaluate("t=>__set('al-in',t)", (D / f).read_text(encoding='utf-8'))
        names = pg.evaluate("[...document.querySelectorAll('#al-seqs tbody tr')].map(r=>r.cells[0].textContent.trim())")
        out += [(f + ': sequenties', pg.evaluate("__kv('#al-out','Sequenties')"), r['n'], 0),
                (f + ': lengte', pg.evaluate("__kv('#al-out','Lengte')"), r['len'], 0),
                (f + ': namen gelijk', sum(a == b for a, b in zip(names, r['names'])), r['n'], 0)]
    return out

@case('Alignment bekijken', 'Kleurschema\'s in alle vijf thema\'s', 'ClustalX-regels uit colprot.par van Clustal X (Larkin e.a., Bioinformatics 23:2947, 2007) zoals Jalview ze documenteert (Jalview-help "Clustal X colours": G altijd oranje, P altijd geel; Waterhouse e.a., Bioinformatics 25:1189, 2009); nucleotidekleuren en procentuele identiteit volgens dezelfde Jalview-help; tekstcontrast minstens 4,5:1 volgens WCAG 2.1, criterium 1.4.3; kleurenblind-veilig palet van Okabe & Ito (2008, Color Universal Design)')
def _(pg):
    D = ROOT / 'tests' / 'fixtures' / 'aln'
    pg.evaluate("__go('aln')")
    # per klasse welke letters erin staan, het laagste tekstcontrast en het kleinste verschil met de achtergrond van het venster
    js = r"""()=>{ const P=c=>{const f=c.startsWith('color(')?1:255; return c.match(/[\d.]+/g).map(Number).slice(0,3).map(v=>v*255/f)};
      const L=c=>{const m=P(c).map(v=>{v/=255; return v<=.03928?v/12.92:((v+.055)/1.055)**2.4}); return .2126*m[0]+.7152*m[1]+.0722*m[2]};
      const C=(a,b)=>(Math.max(a,b)+.05)/(Math.min(a,b)+.05), vm=__alnVm, v=vm.vis, view=document.getElementById('al-view');
      const sf=L(getComputedStyle(view).backgroundColor), ink=L(getComputedStyle(view.querySelector('.aln-seq')).color);
      const r={chars:{}, txt:99, bg:99, all:'', px:0};
      for(const row of v.rows.filter(r=>!r.x)) for(let c=v.c0;c<v.c1;c++){ const ch=vm.m.seqs[row.i][c], k=vm.cellCls(row.i,c); r.all+=ch;
        if(!k) continue; r.chars[k]=(r.chars[k]||'')+ch; const b=L(vm.shade(k)); r.txt=Math.min(r.txt,C(b,ink)); r.bg=Math.min(r.bg,C(b,sf)); }
      /* steekproef: het midden van de eerste gekleurde cel op het canvas heeft die tint */
      const row=v.rows[0], c=[...Array(v.c1-v.c0).keys()].map(d=>v.c0+d).find(c=>vm.cellCls(row.i,c)), cv=vm.$refs.cv, d=devicePixelRatio||1;
      if(c!=null){ const p=cv.getContext('2d').getImageData(Math.round((v.left+(c-v.c0+.5)*vm.cw)*d),Math.round((row.top+9)*d),1,1).data, e=P(vm.shade(vm.cellCls(row.i,c)));
        r.px=e.every((x,j)=>Math.abs(x-p[j])<=2)?1:0; }
      return r; }"""
    prot, nt = (D / 'W_prot.msf').read_text(encoding='utf-8'), (D / 'opuntia.aln').read_text(encoding='utf-8')
    worst_txt, worst_bg, ok_rules, px = 99, 99, 0, 0
    for th in ('licht', 'donker', 'papier', 'contrast', 'leisteen'):
        pg.evaluate("t=>t==='licht'?document.documentElement.removeAttribute('data-theme'):document.documentElement.setAttribute('data-theme',t)", th)
        for txt, sch in ((prot, 'clustalx'), (nt, 'nt'), (prot, 'ident')):
            pg.evaluate("t=>__set('al-in',t)", txt)
            for cb in (0, 1):
                pg.evaluate("([s,c])=>{__set('al-col',s);__set('al-cbs',c)}", [sch, cb]); pg.wait_for_timeout(80)
                r = pg.evaluate(js)
                worst_txt, worst_bg = min(worst_txt, r['txt']), min(worst_bg, r['bg'])
                ch = r['chars']
                if sch == 'clustalx':  # elke G oranje, elke P geel, en die klassen bevatten niets anders
                    ok_rules += (set(ch.get('co', '')) == {'G'} and len(ch['co']) == r['all'].count('G')
                                 and set(ch.get('cy', '')) == {'P'} and len(ch['cy']) == r['all'].count('P'))
                elif sch == 'nt':  # elke A, C, G, T in zijn eigen kleur
                    ok_rules += all(len(ch.get('n' + k.lower(), '')) == r['all'].upper().count(k) and set(ch.get('n' + k.lower(), '').upper()) == {k} for k in 'ACGT')
                else:  # identiteit: alleen de drie tinten
                    ok_rules += bool(ch) and set(ch) <= {'i1', 'i2', 'i3'}
                px += r['px']
    pg.evaluate("()=>{document.documentElement.removeAttribute('data-theme');__set('al-col','auto');__set('al-cbs',0)}")
    return [('schema\'s × thema\'s × kleurenblind die de regels volgen', ok_rules, 30, 0),
            ('laagste tekstcontrast ≥ 4,5:1', 1 if worst_txt >= 4.5 else 0, 1, 0),
            ('elke tint zichtbaar tegen de achtergrond (≥ 1,1:1)', 1 if worst_bg >= 1.1 else 0, 1, 0),
            ('canvas toont de tint van de cel', px, 30, 0)]

@case('Alignment bekijken', 'Conservering tegen de * : . -regel van Clustal', 'Clustal-uitvoer uit de testsuite van Biopython (tests/fixtures/aln: opuntia.aln, DNA uit Clustal W 1.81; hedgehog.aln, eiwit uit Clustal 2.0.9; clustalw.aln, eiwit uit Clustal W 1.81) met de * : . -regel die Clustal zelf schreef; groepen volgens Clustal W/X (Thompson, Higgins & Gibson 1994; Larkin e.a. 2007). Consensus bij een drempel van 100%: precies de kolommen met *')
def _(pg):
    D = ROOT / 'tests' / 'fixtures' / 'aln'
    pg.evaluate("__go('aln')")
    out = []
    for f in ('opuntia.aln', 'hedgehog.aln', 'clustalw.aln'):
        pg.evaluate("t=>{__set('al-in',t);__set('al-thr','100')}", (D / f).read_text(encoding='utf-8')); pg.wait_for_timeout(150)
        r = pg.evaluate("()=>{const m=__alnVm.m, c=m.cons.padEnd(m.len,' '), k=__alnVm.cons;"
                        "return {len:m.len, same:[...k].filter((x,i)=>x===c[i]).length, star:c.split('*').length-1,"
                        "cons100:[...__alnVm.consensus].filter(x=>!'xn-'.includes(x)).length}}")
        out += [(f + ': kolommen gelijk aan Clustal', r['same'], r['len'], 0),
                (f + ': volledig geconserveerd (*)', pg.evaluate("__kv('#al-out','Volledig geconserveerd')"), r['star'], 0),
                (f + ': consensus bij 100%', r['cons100'], r['star'], 0)]
    pg.evaluate("()=>__set('al-thr','50')")
    return out

@case('Alignment bekijken', 'Gaten en kolomdetails na een klik', 'tests/fixtures/aln/hedgehog.aln (Biopython-testsuite, Clustal 2.0.9, 5 eiwitsequenties van 447 kolommen); verwachte tellingen in Python rechtstreeks uit het bestand geteld (naam + stuk sequentie per regel, blokken aan elkaar)')
def _(pg):
    f = ROOT / 'tests' / 'fixtures' / 'aln' / 'hedgehog.aln'
    seqs = {}
    for ln in f.read_text(encoding='utf-8').splitlines()[1:]:
        if ln.strip() and not ln[0].isspace():
            name, chunk = ln.split()[:2]; seqs[name] = seqs.get(name, '') + chunk
    rows = list(seqs.values())
    pg.evaluate("__go('aln')"); pg.evaluate("t=>__set('al-in',t)", f.read_text(encoding='utf-8')); pg.wait_for_timeout(200)
    gaps = pg.evaluate("[...document.querySelectorAll('#al-seqs tbody tr')].map(r=>__n(r.cells[2].textContent))")
    out = [('gaten per sequentie gelijk', sum(a == r.count('-') for a, r in zip(gaps, rows)), len(rows), 0),
           ('kolommen met gaten', pg.evaluate("__kv('#al-out','Kolommen met gaten')"), sum('-' in col for col in zip(*rows)), 0)]
    pg.evaluate("typeof tourStop==='function'&&tourStop()")  # de rondleiding bij het eerste bezoek ligt anders over het raster
    for c in (1, 46, 300, 447):  # 1-based; de kolom in beeld schuiven en er echt op klikken
        pg.evaluate("c=>{const v=document.getElementById('al-view'); v.scrollIntoView({block:'center',behavior:'instant'}); v.scrollLeft=Math.max(0,(c-5)*__alnVm.cw); v.dispatchEvent(new Event('scroll'))}", c)
        pg.wait_for_timeout(100)
        x, y = pg.evaluate("c=>{const vm=__alnVm, v=document.getElementById('al-view'), r=v.getBoundingClientRect();"
                           "return [r.left+v.clientLeft+vm.g.nameW+(c-0.5)*vm.cw-vm.sx, r.top+v.clientTop+40]}", c)
        pg.mouse.click(x, y); pg.wait_for_timeout(150)
        got = pg.evaluate("Object.fromEntries([...document.querySelectorAll('#al-coldet tbody tr')].map(r=>[r.cells[0].textContent.trim(),__n(r.cells[1].textContent)]))")
        col = [r[c - 1].upper() for r in rows]
        exp = {k: col.count(k) for k in set(col) if k != '-'}
        out += [(f'kolom {c}: tellingen per letter', 1 if got == exp else 0, 1, 0),
                (f'kolom {c}: gaten', pg.evaluate("__kv('#al-coldet','Gaten')"), col.count('-'), 0)]
    return out

@case('Alignment bekijken', 'Motief zoeken en volgorde', 'tests/fixtures/aln/hedgehog.aln (eiwit) en opuntia.aln (DNA) uit de Biopython-testsuite. Verwacht in Python berekend: treffers met re op de sequenties zonder gaten (motief G[IV][HF]WY, het geconserveerde stuk bij kolom 416 van hedgehog; TATACATTRAAG met IUPAC R = A/G in opuntia), de kolom van de eerste letter, de volgorde op naam (natuurlijke sortering) en op identiteit met de eerste sequentie (gelijke letters / kolommen waar beide een letter hebben)')
def _(pg):
    import re
    D = ROOT / 'tests' / 'fixtures' / 'aln'
    def clustal(f):
        seqs = {}
        for ln in (D / f).read_text(encoding='utf-8').splitlines()[1:]:
            if ln.strip() and not ln[0].isspace():
                name, chunk = ln.split()[:2]; seqs[name] = seqs.get(name, '') + chunk
        return seqs
    def first_cols(seqs, pat):
        out = []
        for s in seqs.values():
            cols = [i for i, ch in enumerate(s) if ch != '-']
            m = re.search(pat, s.replace('-', '').upper())
            out.append(cols[m.start()] + 1 if m else 0)
        return out
    pg.evaluate("__go('aln')")
    seqcol = "()=>{const h=[...document.querySelectorAll('#al-seqs thead th')].map(t=>t.textContent.trim()), k=h.indexOf('Motief');" \
             "return [...document.querySelectorAll('#al-seqs tbody tr')].map(r=>{const m=r.cells[k].textContent.match(/kolom (\\d+)/); return m?+m[1]:0})}"
    names = "[...document.querySelectorAll('#al-seqs tbody tr')].map(r=>r.cells[0].textContent.trim())"
    view = "__alnVm.vis.rows.filter(r=>!r.x).map(r=>r.name)"
    out = []
    for f, motif, pat in (('hedgehog.aln', 'G[IV][HF]WY', 'G[IV][HF]WY'), ('opuntia.aln', 'TATACATTRAAG', 'TATACATT[AG]AAG')):
        seqs = clustal(f); exp = first_cols(seqs, pat)
        pg.evaluate("([t,m])=>{__set('al-in',t);__set('al-ord','file');__set('al-motif',m)}", [(D / f).read_text(encoding='utf-8'), motif]); pg.wait_for_timeout(150)
        out += [(f + ': sequenties met het motief', pg.evaluate("__kv('#al-out','Motief gevonden in')"), sum(1 for c in exp if c), 0),
                (f + ': kolom van de treffer gelijk', sum(a == b for a, b in zip(pg.evaluate(seqcol), exp)), len(exp), 0)]
    seqs = clustal('hedgehog.aln'); ns = list(seqs)
    pg.evaluate("t=>{__set('al-in',t);__set('al-motif','');__set('al-ord','name')}", (D / 'hedgehog.aln').read_text(encoding='utf-8')); pg.wait_for_timeout(150)
    nat = lambda x: [int(p) if p.isdigit() else p.lower() for p in re.split(r'(\d+)', x)]
    out.append(('volgorde op naam', 1 if pg.evaluate(names) == sorted(ns, key=nat) else 0, 1, 0))
    r0 = seqs[ns[0]].upper()
    def ident(s):
        both = [(a, b) for a, b in zip(s.upper(), r0) if a != '-' and b != '-']
        return sum(a == b for a, b in both) / len(both)
    pg.evaluate("()=>__set('al-ord','ident')"); pg.wait_for_timeout(150)
    by_id = sorted(ns, key=lambda n: (-ident(seqs[n]), ns.index(n)))
    out.append(('volgorde op identiteit', 1 if pg.evaluate(names) == by_id and pg.evaluate(view) == by_id else 0, 1, 0))
    pg.click('#al-seqs tbody tr:nth-child(1) [data-mv="1"]'); pg.wait_for_timeout(150)  # eerste rij een plek omlaag
    hand = [by_id[1], by_id[0]] + by_id[2:]
    out.append(('met de hand: ▼ wisselt rij 1 en 2 (tabel en raster)', 1 if pg.evaluate(names) == hand and pg.evaluate(view) == hand
                and pg.evaluate("document.getElementById('al-ord').value") == 'hand' else 0, 1, 0))
    pg.evaluate("()=>__set('al-ord','file')")
    return out

@case('Alignment bekijken', 'Verschilweergave tegen een referentie', 'tests/fixtures/aln/hedgehog.aln (Biopython-testsuite); verwacht in Python berekend: een punt waar een letter gelijk is aan die van de referentie, de referentie zelf ongewijzigd, en uit/aan/uit geeft weer precies de oorspronkelijke rijen')
def _(pg):
    f = ROOT / 'tests' / 'fixtures' / 'aln' / 'hedgehog.aln'
    seqs = {}
    for ln in f.read_text(encoding='utf-8').splitlines()[1:]:
        if ln.strip() and not ln[0].isspace():
            name, chunk = ln.split()[:2]; seqs[name] = seqs.get(name, '') + chunk
    rows = list(seqs.values())
    diff = lambda s, r: ''.join('.' if a != '-' and a.upper() == b.upper() else a for a, b in zip(s, r))
    shown = "__alnVm.vis.rows.filter(r=>!r.x).map(r=>[r.i,r.txt])"
    c0 = "__alnVm.vis.c0"
    pg.evaluate("__go('aln')")
    pg.evaluate("t=>{__set('al-in',t);__set('al-ord','file');__set('al-motif','');__set('al-ref','')}", f.read_text(encoding='utf-8')); pg.wait_for_timeout(150)
    def same(ref):
        a, k = pg.evaluate(shown), pg.evaluate(c0)
        exp = [r if ref is None or i == ref else diff(r, rows[ref]) for i, r in enumerate(rows)]
        return sum(t == exp[i][k:k + len(t)] for i, t in a), len(a)
    out = []
    for step, ref in (('uit', None), ('referentie 1', 0), ('uit', None), ('referentie 3', 2), ('weer uit', None)):
        pg.evaluate("v=>__set('al-ref',v)", '' if ref is None else str(ref)); pg.wait_for_timeout(120)
        ok, n = same(ref)
        out.append((step + ': rijen zoals verwacht', ok, n, 0))
    return out

ALN_RESET = "()=>{for(const [i,v] of [['al-gap',''],['al-from',''],['al-to',''],['al-tr','0'],['al-gm','ign'],['al-ct','90'],['al-cl','20'],['al-ref',''],['al-motif','']]) __set(i,v)}"
ALN_OPEN = "d=>{const e=document.getElementById(d); if(!e.open) e.querySelector('summary').click()}"

def _aln_rows(f):
    seqs = {}
    for ln in f.read_text(encoding='utf-8').splitlines()[1:]:
        if ln.strip() and not ln[0].isspace():
            name, chunk = ln.split()[:2]; seqs[name] = seqs.get(name, '') + chunk
    return list(seqs.values())

@case('Alignment bekijken', 'Bijsnijden en opslaan: de bijgesneden uitlijning opent weer goed', 'tests/fixtures/aln/hedgehog.aln (Biopython-testsuite); verwacht in Python berekend: de kolommen met hoogstens 20% gaten binnen kolom 50 t/m 400 (zoals trimAl -gt: een kolom blijft als het aandeel gaten de drempel niet overschrijdt); het bestand dat LabKit als FASTA, Clustal en PHYLIP schrijft wordt weer ingelezen en moet dezelfde rijen geven')
def _(pg):
    f = ROOT / 'tests' / 'fixtures' / 'aln' / 'hedgehog.aln'
    rows = _aln_rows(f); n = len(rows)
    keep = [c for c in range(49, 400) if sum(r[c] == '-' for r in rows) * 100 / n <= 20]
    exp = [''.join(r[c] for c in keep) for r in rows]
    pg.evaluate("__go('aln')"); pg.evaluate(ALN_RESET); pg.evaluate("t=>__set('al-in',t)", f.read_text(encoding='utf-8')); pg.wait_for_timeout(200)
    pg.evaluate("()=>{__set('al-gap','20');__set('al-from','50');__set('al-to','400')}"); pg.wait_for_timeout(250)
    out = [('kolommen na bijsnijden', pg.evaluate("__alnVm.m.len"), len(keep), 0),
           ('rijen zoals verwacht', sum(a == b for a, b in zip(pg.evaluate("__alnVm.m.seqs"), exp)), n, 0)]
    for fmt in ('fasta', 'clustal', 'phylip'):
        pg.evaluate("v=>__set('al-xf',v)", fmt); pg.wait_for_timeout(100)
        txt = pg.evaluate("__alnVm.outText")
        pg.evaluate("()=>{__set('al-gap','');__set('al-from','');__set('al-to','')}")
        pg.evaluate("t=>__set('al-in',t)", txt); pg.wait_for_timeout(200)
        out.append((fmt + ': opnieuw ingelezen rijen gelijk', sum(a == b for a, b in zip(pg.evaluate("__alnVm.m.seqs"), exp)), n, 0))
        out.append((fmt + ': lengte', pg.evaluate("__alnVm.m.len"), len(keep), 0))
        pg.evaluate("t=>__set('al-in',t)", f.read_text(encoding='utf-8'))
        pg.evaluate("()=>{__set('al-gap','20');__set('al-from','50');__set('al-to','400')}"); pg.wait_for_timeout(150)
    pg.evaluate(ALN_RESET); pg.evaluate("__set('al-xf','fasta')")
    return out

@case('Alignment bekijken', 'Identiteitsmatrix komt overeen met een Clustal .pim', 'tests/fixtures/aln/small_pim.aln met de verwachte matrix tests/fixtures/aln/small_pim.pim (Clustal .pim-indeling), apart in Python berekend als gelijke letters / kolommen waar geen van beide een gat heeft, zoals Clustal Omega rekent; gatenopties: een gat tegenover een letter als verschil, en alle kolommen in de noemer')
def _(pg):
    f = ROOT / 'tests' / 'fixtures' / 'aln' / 'small_pim.aln'
    ref = [[float(x) for x in ln.split()[2:]] for ln in (ROOT / 'tests' / 'fixtures' / 'aln' / 'small_pim.pim').read_text(encoding='utf-8').splitlines() if ln.strip()[:2].rstrip(':').isdigit()]
    rows = _aln_rows(f)
    pg.evaluate("__go('aln')"); pg.evaluate(ALN_RESET); pg.evaluate("t=>__set('al-in',t)", f.read_text(encoding='utf-8')); pg.wait_for_timeout(200)
    pg.evaluate(ALN_OPEN, 'al-pim-d'); pg.wait_for_timeout(250)
    shown = pg.evaluate("[...document.querySelectorAll('#al-hm tbody tr')].map(r=>[...r.querySelectorAll('td')].map(c=>__n(c.textContent)))")
    out = [('cellen in de matrix', sum(abs(shown[i][j] - ref[i][j]) < 0.06 for i in range(5) for j in range(5)), 25, 0)]
    both = lambda a, b: [(x, y) for x, y in zip(a, b) if not (x == '-' and y == '-')]
    for mode, den in (('mis', lambda p, a, b: len(p)), ('len', lambda p, a, b: len(a))):
        pg.evaluate("v=>__set('al-gm',v)", mode); pg.wait_for_timeout(200)
        shown = pg.evaluate("[...document.querySelectorAll('#al-hm tbody tr')].map(r=>[...r.querySelectorAll('td')].map(c=>__n(c.textContent)))")
        ok = 0
        for i in range(5):
            for j in range(5):
                if i == j: ok += shown[i][j] == 100; continue
                p = both(rows[i], rows[j]); same = sum(x == y != '-' for x, y in p)
                ok += abs(shown[i][j] - 100 * same / den(p, rows[i], rows[j])) < 0.06
        out.append(('gatenoptie ' + mode, ok, 25, 0))
    pg.evaluate("__set('al-gm','ign')")
    pg.evaluate("()=>{__set('al-pa','0');__set('al-pb','4')}"); pg.wait_for_timeout(200)
    out.append(('paar 1-5 identiteit', pg.evaluate("__n(__alnVm.pair[0][1].split('%')[0])"), ref[0][4], 0.06))
    return out

@case('Alignment bekijken', 'Geconserveerd stuk naar de primerkaart', 'Kolommen van twee gelijke DNA-sequenties met twee afwijkende posities (kolom 20 en 60 in de derde); verwacht in Python: de langste doorlopende stuk met 100% conservering is kolom 21 t/m 59, en het stuk komt als regel naam<tab>sequentie in de Primerkaart (veld ol-seq)')
def _(pg):
    base = 'ATGGCCAAATAGGCATGGAACCCGGGTTTAAATGCGTACGATCGATCGATGCATGCGTACGATGCCCGGATAGCTAGCTAGGATCGGATTACAGGTCCATTGACCA'[:90]
    v = list(base); v[19] = 'A' if base[19] != 'A' else 'C'; v[59] = 'A' if base[59] != 'A' else 'C'
    fa = f">a\n{base}\n>b\n{base}\n>c\n{''.join(v)}\n"
    cols = [i for i in range(90) if i not in (19, 59)]
    runs, s = [], None
    for i in range(91):
        ok = i < 90 and i in cols
        if ok and s is None: s = i
        if not ok and s is not None: runs.append((s, i)); s = None
    best = max(runs, key=lambda r: (r[1] - r[0], -r[0]))
    pg.evaluate("__go('aln')"); pg.evaluate(ALN_RESET); pg.evaluate("t=>__set('al-in',t)", fa); pg.wait_for_timeout(200)
    pg.evaluate(ALN_OPEN, 'al-cons-d'); pg.evaluate("__set('al-cl','10')"); pg.wait_for_timeout(250)
    pg.evaluate("()=>__set('ol-seq','Forward\\tAGCTGACCTGAAGGCTCTGAAG')")
    pg.click('#al-regs .aln-mv'); pg.wait_for_timeout(300)
    last = pg.evaluate("document.getElementById('ol-seq').value.split('\\n').pop()")
    out = [('stuk van', last.split('\t')[0], f'Region_{best[0] + 1}-{best[1]}', 0) if False else
           ('regel in de primerkaart', 1 if last.split('\t')[1:] == [base[best[0]:best[1]]] and last.split('\t')[0].endswith(f'_{best[0] + 1}-{best[1]}') else 0, 1, 0),
           ('de tool wisselde naar de primerkaart', 1 if pg.evaluate("location.hash") == '#oligo' else 0, 1, 0)]
    pg.evaluate("__go('aln')"); pg.evaluate(ALN_RESET)
    return out

@case('Alignment bekijken', 'Vertalen naar eiwit met codonbewuste kolommen', 'Standaard genetische code (NCBI tabel 1) op ATG GCC AAA TAG = M A K * (leesraam 1), TGG CCA AAT = W P N (leesraam 2) en GGC CAA ATA = G Q I (leesraam 3); een gat van drie kolommen geeft een gat in het eiwit (M - K *), een codon met één of twee gaten een X (leesraam 2 en 3 geven dat bij de rijen met een gat); RNA (U) wordt als T gelezen')
def _(pg):
    aln = '>een\nATGGCCAAATAG\n>twee\nATG---AAATAG\n>drie\nATGG-CAAATAG\n>vier\naugGCCAAAuag\n'
    pg.evaluate("__go('aln')"); pg.evaluate(ALN_RESET); pg.evaluate("t=>__set('al-in',t)", aln); pg.wait_for_timeout(200)
    out = []
    for fr, exp in (('1', ['MAK*', 'M-K*', 'MXK*', 'MAK*']), ('2', ['WPN', 'XXN', 'WXN', 'WPN']), ('3', ['GQI', 'XXI', 'XQI', 'GQI'])):
        pg.evaluate("v=>__set('al-tr',v)", fr); pg.wait_for_timeout(200)
        got = pg.evaluate("__alnVm.m.seqs")
        out.append((f'leesraam {fr}: eerste sequentie', 1 if got[0] == exp[0] else 0, 1, 0))
        out.append((f'leesraam {fr}: alle vier de rijen', 1 if got == exp else 0, 1, 0))
    pg.evaluate(ALN_RESET)
    return out

@case('Chromatogram', 'ABIF-bestand 3730.ab1 inlezen', 'Biopython 1.84, Tests/test_SeqIO_AbiIO.py (data_3730) en het bestand zelf (tests/fixtures/3730.ab1, Applied Biosystems 3730): monster 226032_C-ME-18_pCAGseqF, 1165 basen, eerste 12 basen GGGCGAGCKYYA; ABIF-indeling volgens de Applied Biosystems ABIF File Format Specification (2009)')
def _(pg):
    pg.evaluate("__go('sanger')")
    pg.set_input_files('#sg-file', str(ROOT / 'tests' / 'fixtures' / '3730.ab1'))
    pg.wait_for_function("[...document.querySelectorAll('#sg-out dt')].some(d=>d.textContent.trim().startsWith('Monster'))", timeout=15000)
    name = pg.evaluate("[...document.querySelectorAll('#sg-out dt')].find(d=>d.textContent.trim().startsWith('Monster')).nextElementSibling.textContent.trim()")
    first = pg.evaluate("__sgVm.read.bases.slice(0,12)")
    return [('leeslengte (basen)', pg.evaluate("__kv('#sg-out','Leeslengte')"), 1165, 0),
            ('monsternaam', 1 if name == '226032_C-ME-18_pCAGseqF' else 0, 1, 0),
            ('eerste 12 basen', 1 if first == 'GGGCGAGCKYYA' else 0, 1, 0)]

@case('Chromatogram', 'Trimvoorstel met een schuivend venster op 3730.ab1', 'Kwaliteitswaarden PCON2 van tests/fixtures/3730.ab1 zoals Biopython 1.84 ze leest (phred_quality); regel: het eerste en laatste venster waarvan de gemiddelde Phred-kwaliteit de drempel haalt (schuivend venster zoals in Trimmomatic SLIDINGWINDOW, Bolger, Lohse & Usadel, Bioinformatics 30:2114–2120, 2014); verwachte grenzen onafhankelijk in Python berekend')
def _(pg):
    pg.evaluate("__go('sanger')")
    pg.set_input_files('#sg-file', str(ROOT / 'tests' / 'fixtures' / '3730.ab1')); pg.wait_for_timeout(800)
    out = []
    for win, q, a, b in ((10, 20, 13, 1093), (10, 30, 23, 1037)):
        pg.evaluate("([w,q])=>{__set('sg-win',w);__set('sg-q',q)}", [win, q]); pg.wait_for_timeout(200)
        t = pg.evaluate("__sgVm.trim")
        out += [(f'venster {win} Q{q} start', t['start'], a, 0), (f'venster {win} Q{q} einde', t['end'], b, 0)]
    pg.evaluate("()=>{__set('sg-win',10);__set('sg-q',20)}"); pg.wait_for_timeout(200)
    out.append(('na trimmen (basen)', pg.evaluate("__kv('#sg-out','Na trimmen')"), 1081, 0))
    return out

@case('Chromatogram', 'Heterozygoten als IUPAC-code uit de piekverhouding op 3730.ab1', 'De gemengde calls die de KB-basecaller van de Applied Biosystems 3730 zelf in tests/fixtures/3730.ab1 zette (PBAS2, zoals Biopython 1.84 ze leest): K op 9, Y op 10, 11 en 13, R op 1091 en 1109, Y op 1155; methode: verhouding tweede/hoogste piek per base (Nickerson, Tobe & Taylor, PolyPhred, Nucleic Acids Res 25:2745–2751, 1997; Rausch e.a., Tracy, BMC Genomics 21:230, 2020), drempel 0,2')
def _(pg):
    pg.evaluate("__go('sanger')")
    pg.set_input_files('#sg-file', str(ROOT / 'tests' / 'fixtures' / '3730.ab1')); pg.wait_for_timeout(800)
    pg.evaluate("__set('sg-het','0.2')"); pg.wait_for_timeout(200)
    pos, exp = (9, 10, 11, 13, 1091, 1109, 1155), 'KYYYRRY'
    got = pg.evaluate("p=>p.map(i=>__sgVm.seq[i-1]).join('')", list(pos))
    out = [(f'positie {p} ({e})', 1 if g == e else 0, 1, 0) for p, e, g in zip(pos, exp, got)]
    return out

SG_TEACH = 'CATAGGCGGACCTCCGTAGCGACCTAGCTATGCAGGTGTATTTAAGGCGCATCGTCCTCTAGAGACTATTTTCGTAAGAGCCCAGCCCCTCCCGTGACACCTAACCGTCCCTGGCCATCTTCACACAGACCAGTGTTCCTAGGAGAGTATCATGCCTGATTTCGGACCTCCAGCCTTTTGGAGGAACCCTACTTTGAACTGTCGCTACAAGCAACCGCTGATACTACTTCAATAGCGTTG'
def _sg_rc(s): return s[::-1].translate(str.maketrans('ACGTRY', 'TGCAYR'))
def _sg_put(s, p, b): return s[:p - 1] + b + s[p:]

@case('Chromatogram', 'Read tegen een referentie: offset, streng, HGVS-notatie, rs-nummer en forward/reverse', 'Synthetische reads uit het verzonnen oefenamplicon (240 basen) met bekende offset (15 en 30), streng, heterozygote Y op 60, A op 180, een C op 120 alleen in de reverse read en een deletie van één T uit TTTT; verwachte waarden met de hand afgeleid. Notatie volgens de HGVS-aanbevelingen (den Dunnen e.a., Hum Mutat 37:564–569, 2016): substitutie g.180G>A, heterozygoot g.[60T>C];[60=], deletie in een herhaling op de meest 3′-positie')
def _(pg):
    f = _sg_put(_sg_put(SG_TEACH, 60, 'Y'), 180, 'A')[15:225]
    r = _sg_rc(_sg_put(_sg_put(_sg_put(SG_TEACH, 60, 'Y'), 180, 'A'), 120, 'C')[30:238])
    pg.evaluate("__go('sanger')")
    pg.evaluate("([f,r])=>{__sgVm.clear();__set('sg-win',10);__set('sg-q',20);__set('sg-het','0.2');__set('sg-assay','oefen');__set('sg-paste','>F\\n'+f);__set('sg-paste2','>R\\n'+r)}", [f, r])
    pg.wait_for_function("()=>__sgVm.aln2&&__sgVm.aln2.offset===30&&__sgVm.vars.length")
    v = pg.evaluate("({a1:[__sgVm.aln1.strand,__sgVm.aln1.offset],a2:[__sgVm.aln2.strand,__sgVm.aln2.offset],h:__sgVm.vars.map(x=>x.hgvs+' '+x.rs),gt:__sgVm.snpc.map(x=>x.gt),gt2:__sgVm.snpc2.map(x=>x.gt),d:__sgVm.conf.rows.filter(x=>x.st==='diff').map(x=>x.r+1)})")
    out = [('read 1 forward, offset 15', 1 if v['a1'] == ['+', 15] else 0, 1, 0),
           ('read 2 reverse, offset 30', 1 if v['a2'] == ['-', 30] else 0, 1, 0),
           ('varianten g.[60T>C];[60=] OEF-1 en g.180G>A OEF-3', 1 if v['h'] == ['g.[60T>C];[60=] OEF-1', 'g.180G>A OEF-3'] else 0, 1, 0),
           ('genotypes read 1 (OEF-2 op de minstreng: T wordt A)', 1 if v['gt'] == ['C/T', 'A/A', 'A/A'] else 0, 1, 0),
           ('genotypes read 2', 1 if v['gt2'] == ['C/T', 'G/G', 'A/A'] else 0, 1, 0),
           ('forward/reverse oneens alleen op 120', 1 if v['d'] == [120] else 0, 1, 0)]
    i = SG_TEACH.index('TTTT')
    d = SG_TEACH[10:i + 1] + SG_TEACH[i + 2:200]   # de tweede T van TTTT weg; 3'-regel: de laatste T (1-gebaseerd i + 4)
    pg.evaluate("d=>{__set('sg-paste2','');__set('sg-paste','>D\\n'+d)}", d)
    pg.wait_for_function("()=>__sgVm.aln1&&__sgVm.aln1.offset===10&&!__sgVm.aln2")
    h = pg.evaluate("__sgVm.vars.map(x=>x.hgvs)")
    out.append((f'deletie in TTTT als g.{i + 4}del', 1 if h == [f'g.{i + 4}del'] else 0, 1, 0))
    pg.evaluate("()=>{__sgVm.clear();__set('sg-assay','');__set('sg-ref','')}")
    return out

SG_HEAD = "sampleid,rs312262906_A,rs11547464_A,rs885479_T,rs1805008_T,rs1805005_T,rs1805006_A,rs1805007_T,rs1805009_C,rs201326893_A,rs2228479_A,rs1110400_C,rs28777_C,rs16891982_C,rs12821256_G,rs4959270_A,rs12203592_T,rs1042602_T,rs1800407_A,rs2402130_G,rs12913832_T,rs2378249_C,rs12896399_T,rs1393350_T,rs683_G,rs3114908_T,rs1800414_C,rs10756819_G,rs2238289_C,rs17128291_C,rs6497292_C,rs1129038_G,rs1667394_C,rs1126809_A,rs1470608_A,rs1426654_G,rs6119471_C,rs1545397_T,rs6059655_T,rs12441727_A,rs3212355_A,rs8051733_C"

@case('Chromatogram', 'HIrisPlex-S-genotypeblad: koptekst, paneelwissel en voorbeeld', 'Lijst, volgorde en te tellen allel van de 41 SNPs volgens inst/extdata/hirisplex_panels.csv van het R-pakket hirisplexr 0.1.0 (CRAN), dat de webtool van het Erasmus MC (hirisplex.erasmusmc.nl) en de handleiding volgt; HIrisPlex = de eerste 24, IrisPlex = zes SNPs. De koptekst van het sjabloon van de webtool zelf is niet gecontroleerd')
def _(pg):
    pg.evaluate("__go('sanger')")
    pg.evaluate("()=>{__sgVm.clear();__sgVm.hs.samples=[];__sgVm.loadExample()}")
    pg.wait_for_function("()=>__sgVm.hs.samples.length===1")
    v = pg.evaluate("()=>{const c=__sgVm.sheetCsv().split('\\n');return {h:c[0],n:c[1].split(',').length,r:__sgVm.hsSnps.length,ok:!__sgVm.hsMsgs.some(m=>m[0]==='bad'||/leeg|empty/.test(m[1]))}}")
    out = [('koptekst van de export (41 SNPs)', 1 if v['h'] == SG_HEAD else 0, 1, 0), ('kolommen in de monsterrij', v['n'], 42, 0), ('rijen in het blad (HIrisPlex-S)', v['r'], 41, 0),
           ('voorbeeld zonder lege of ongeldige cellen', 1 if v['ok'] else 0, 1, 0)]
    for panel, n in (('hirisplex', 24), ('irisplex', 6)):
        pg.evaluate("p=>{__sgVm.hs.panel=p}", panel)
        pg.wait_for_function("n=>__sgVm.hsSnps.length===n", arg=n)
        h = pg.evaluate("__sgVm.sheetCsv().split('\\n')[0]")
        out.append((f'koptekst {panel} ({n} SNPs)', 1 if h.count(',') == n and (panel != 'hirisplex' or h == ','.join(SG_HEAD.split(',')[:25])) else 0, 1, 0))
    pg.evaluate("()=>{__sgVm.hs.panel='hirisplexs';__sgVm.hs.samples=[];__sgVm.clear();__set('sg-assay','');__set('sg-ref','')}")
    return out

@case('Chromatogram', 'SNaPshot/SBE: lengte met lokale Southern en een genotype per SNP', 'Verzonnen SBE-run (sbeDemo in src/lib/snapshot.js) waarvan de looptijd exact de vergelijking van Southern volgt, L = L0 + c/(m − m0) met L0 = 300, c = −200 000, m0 = 0, met GeneScan-120 LIZ (15, 20, 25, 35, 50, 62, 80, 110, 120 nt; Applied Biosystems). Lokale Southern (Elder & Southern, Anal Biochem 128:227–231, 1983; de methode van GeneMapper) moet de lengtes van de ingezette pieken (30,2; 29,8; 45; 70 nt) dan terugvinden; genotypen uit de ingezette kleuren')
def _(pg):
    pg.evaluate("__go('sanger')")
    pg.wait_for_function("window.__sgVm")
    pg.evaluate("()=>{document.getElementById('sg-sbep').open=true;__sgVm.sbeDemoLoad()}")
    pg.wait_for_function("document.querySelectorAll('#sg-sbe-tbl tbody tr').length===3")
    v = pg.evaluate("()=>({gt:__sgVm.sbeRes.calls.map(c=>c.gt),p:__sgVm.sbeRes.calls.map(c=>c.peaks.map(x=>x.size))})")
    out = [(f'genotype {n}', 1 if g == e else 0, 1, 0) for n, g, e in zip(('OEF-A', 'OEF-B', 'OEF-C'), v['gt'], ('A/G', 'C/C', 'T/T'))]
    out += [('lengte G-piek OEF-A (nt)', v['p'][0][0], 30.2, 0.002), ('lengte A-piek OEF-A (nt)', v['p'][0][1], 29.8, 0.002),
            ('lengte C-piek OEF-B (nt)', v['p'][1][0], 45.0, 0.002), ('lengte T-piek OEF-C (nt)', v['p'][2][0], 70.0, 0.002)]
    pg.evaluate("()=>{__sgVm.sbe=null;__set('sg-sbe-panel','')}")
    return out

@case('Restrictiedigestie', 'In-silico digestie van pFA6a-kanMX6', 'Biopython Bio.Restriction 1.84 (REBASE, dezelfde enzymdata als NEBcutter) op pFA6a-kanMX6 (Addgene 39296, 3938 bp); tests/fixtures/pFA6a-kanMX6.fa')
def _(pg):
    fa = (ROOT / 'tests' / 'fixtures' / 'pFA6a-kanMX6.fa').read_text(encoding='utf-8')
    out = []
    for e1, e2, circ, exp in (('EcoRI', 'HindIII', True, [2441, 983, 514]), ('EcoRI', 'HindIII', False, [2422, 983, 514, 19]),
                              ('BsaI', 'SfiI', True, [2746, 1169, 23]), ('PstI', 'NotI', True, [2390, 1270, 249, 29])):
        pg.evaluate("([fa,e1,e2,c])=>{__go('digest');__set('dg-e1',e1);__set('dg-e2',e2);__set('dg-circ',c);__set('dg-seq',fa)}", [fa, e1, e2, circ])
        # de laatste tabel in #dg-frag is die met de fragmenten (de eerste geeft de knipplaatsen)
        got = pg.evaluate("[...[...document.querySelectorAll('#dg-frag table')].pop().querySelectorAll('tbody tr td:first-child')].map(e=>__n(__el(e)))")
        for i, x in enumerate(exp):
            out.append((f"{e1}+{e2} {'circ' if circ else 'lin'} fragment {i + 1} (bp)", got[i] if i < len(got) else float('nan'), x, 0))
        out.append((f"{e1}+{e2} aantal fragmenten", len(got), len(exp), 0))
    pg.evaluate("__set('dg-e1','EcoRI');__set('dg-e2','HindIII');__set('dg-seq','')")
    return out

@case('Restrictiedigestie', 'Enzymvolume en star-activiteit', '1 µg DNA × 10 U/µg / 20 U/µL = 0,5 µL per enzym; twee enzymen in 50 µL = 2% (glycerol 1%)')
def _(pg):
    pg.evaluate("__go('digest');__set('dg-c','250');__set('dg-ng','1000');__set('dg-v','50');__set('dg-u1','20');__set('dg-u2','20');__set('dg-upg','10');__set('dg-e2','HindIII')")
    return [('enzymvolume (µL)', pg.evaluate("__kv('#dg-out','Enzymvolume')"), 1.0, 0.001), ('glycerol (%)', pg.evaluate("__kv('#dg-out','Glycerol')"), 1.0, 0.001)]

@case('Eiwitzuiveringstabel', 'Zuiveringsfactor en ammoniumsulfaat', 'SA stap 4 / SA stap 1 = (480/0,9)/(40/12,5) = 166,7; opbrengst 4800/8000 = 60%; 0 → 40% bij 0 °C: 515,35 × 0,4/(1 − 0,2722 × 0,4) = 231,3 g/L (Wingfield 2016)')
def _(pg):
    pg.evaluate("__go('purif');__tbl('pf-tbl',[['a',200,12.5,40],['b',10,0.9,480]],'purif');__set('pf-s1','0');__set('pf-s2','40');__set('pf-t','0');__set('pf-v','50')")
    return [('zuiveringsfactor', pg.evaluate("__big('#pf-out')"), (480/0.9)/(40/12.5), 0.003), ('g (NH₄)₂SO₄ per L', pg.evaluate("__n(document.querySelectorAll('#pf-out .big')[1].textContent)"), 515.35*0.4/(1-0.2722*0.4), 0.001)]

@case('Gradiënt-PCR', 'Lineaire gradiënt', 'T₆ = 52 + 5 × (66 − 52)/11 = 58,36 °C')
def _(pg):
    pg.evaluate("__go('gradient');__set('gr-lo','52');__set('gr-hi','66');__set('gr-n','12');__set('gr-m','lin')")
    return [('kolom 6 (°C)', pg.evaluate("__n(document.querySelector('#gr-out tbody tr').cells[6].textContent)"), 52+5*14/11, 0.002)]

@case('ELISA-plaatanalyse', '4PL terugrekenen', 'Standaarden exact op y = 0,05 + 2,4/(1 + (x/180)^−1,15); monster met de absorptie van 100 pg/mL en verdunning 10 moet 1000 opleveren')
def _(pg):
    f = lambda x: 0.05+2.4/(1+(x/180)**-1.15); S = [1000, 500, 250, 125, 62.5, 31.25, 15.625]
    A = ['\t'.join([f"{f(S[r]):.5f}" if r < 7 else '0', f"{f(100):.5f}" if r == 0 else '']+['']*10) for r in range(8)]
    L = ['\t'.join([f"S{r+1}" if r < 7 else 'B', 'M1' if r == 0 else '-']+['-']*10) for r in range(8)]
    pg.evaluate("([a,l])=>{ __go('elisa'); __set('el-r',''); __set('el-s','1000 500 250 125 62,5 31,25 15,625'); __set('el-fit','4pl'); __set('el-d','M1=10'); __set('el-l',l); __set('el-a',a); }", ['\n'.join(A).replace('.', ','), '\n'.join(L)])
    return [('M1 (pg/mL)', pg.evaluate("__n(document.querySelector('#el-out tbody tr').cells[6].textContent)"), 1000, 0.01)]

@case('ELISA-plaatanalyse', 'Plaatheatmap met uitschieter', 'Tukey 1977, 1.5×IQR: duplo\'s met identieke waarden, behalve G4 (×1,3); de heatmap (el-hm) moet G4 (en zijn duplo G3) als uitschieter melden en min/max van de plaat kennen')
def _(pg):
    f = lambda x: 0.05+2.4/(1+(x/180)**-1.15); S = [1000, 500, 250, 125, 62.5, 31.25, 15.625]
    A = []; L = []
    for r in range(8):
        s = f(S[r]) if r < 7 else 0; m = f(40+r*30)*(1.3 if r == 6 else 1)
        A.append('\t'.join([f"{s:.5f}"]*2+[f"{f(40+r*30):.5f}", f"{m:.5f}"]+['']*8)); L.append('\t'.join([f"S{r+1}" if r < 7 else 'B']*2+[f"M{r+1}"]*2+['-']*8))
    pg.evaluate("([a,l])=>{ __go('elisa'); __set('el-r',''); __set('el-s','1000 500 250 125 62,5 31,25 15,625'); __set('el-fit','4pl'); __set('el-l',l); __set('el-a',a); }", ['\n'.join(A).replace('.', ','), '\n'.join(L)])
    pg.wait_for_timeout(400)
    h = pg.evaluate("(()=>{ const c=document.getElementById('el-hm'); return c&&c._heat?{min:c._heat.min,max:c._heat.max,out:c._heat.out}:null; })()")
    out = h['out'] if h else []
    return [('heatmap aanwezig', 1 if h else 0, 1, 0), ('G4 als uitschieter gemeld', 1 if 'G4' in out else 0, 1, 0), ('aantal gemarkeerde wells', len(out), 2, 0), ('maximum van de plaat (A)', h['max'] if h else float('nan'), max(f(1000), f(40+6*30)*1.3, f(40+7*30)), 0.002)]

@case('ELISA-plaatanalyse', 'Datatabel onder de grafiek', 'De tabel onder de kalibratiecurve (knop Tabel tonen) heeft evenveel rijen als cv._data.rows')
def _(pg):
    pg.wait_for_timeout(300)
    r = pg.evaluate("""(async()=>{ const cv=document.getElementById('el-cv2'), b=cv.nextElementSibling.querySelector('[data-tbl-tog]'); if(!b) return [-1,0]; b.click(); await new Promise(r=>setTimeout(r,400));
      const d=cv.nextElementSibling.nextElementSibling, n=d&&d.classList.contains('lk-dtbl')?d.querySelectorAll('tbody tr').length:-2; const k=cv._data.rows.length; b.click(); return [n,k]; })()""")
    return [('rijen in de tabel', r[0], r[1], 0)]

@case('Flowcytometrie (panel & controles)', 'Cocktail, stain index en telbeads', '50 µL / 200 = 0,25 µL; SI = (18500 − 210)/(2 × 95) = 96,3; cellen/µL = 24500/5200 × 1000 × 50/100 = 2356')
def _(pg):
    pg.evaluate("__go('facs');__set('fc-n','10');__set('fc-x','0');__set('fc-v','50');__tbl('fc-tbl',[['CD4','PE',200,'nee']],'facs');__set('fc-mp','18500');__set('fc-mn','210');__set('fc-sd','95');__set('fc-ce','24500');__set('fc-be','5200');__set('fc-bc','1000');__set('fc-bv','50');__set('fc-sv','100')")
    b = pg.evaluate("[...document.querySelectorAll('#fc-out .big')].map(e=>__n(e.textContent))")
    return [('antilichaam per test (µL)', pg.evaluate("__n(document.querySelector('#fc-out tbody tr').cells[2].textContent)"), 0.25, 0.001), ('stain index', b[1], 18290/190, 0.002), ('cellen/µL', b[2], 24500/5200*500, 0.002)]

@case('Flowcytometrie (panel & controles)', 'Populaties uit FlowJo en FACSDiva', 'Testbestanden tests/fixtures/flow/ (dezelfde twee buisjes in beide vormen): CD3+ 71,3 % van de ouder in T1; met telbeads (zoals BD Trucount: cellen/µL = events cellen / events beads × beads toegevoegd / monstervolume) 10234/5012 × 1000 × 50/100 = 1021 en 9120/4870 × 500 = 936,3 cellen/µL')
def _(pg):
    out = []
    pg.evaluate("__go('facs');__set('fc-bc','1000');__set('fc-bv','50');__set('fc-sv','100')")
    for f in ('flowjo.csv', 'facsdiva.csv'):
        pg.set_input_files('#fc-flf', str(ROOT / 'tests' / 'fixtures' / 'flow' / f)); pg.wait_for_timeout(300)
        p = pg.evaluate("[...document.querySelectorAll('#fc-fltbl tbody tr')].map(tr=>[...tr.cells].slice(1).map(td=>__n(td.textContent)))")
        a = pg.evaluate("[...document.querySelectorAll('#fc-flabs tbody tr')].map(tr=>[...tr.cells].slice(1).map(td=>__n(td.textContent)))")
        out += [(f + ' CD3+ % T1', p[0][2], 71.3, 0.001), (f + ' Lymphocytes % T2', p[1][0], 58.0, 0.001),
                (f + ' CD3+ cellen/µL T1', a[0][-1], 10234 / 5012 * 500, 0.002), (f + ' CD3+ cellen/µL T2', a[1][-1], 9120 / 4870 * 500, 0.002)]
    pg.evaluate("__set('fc-fl','')")
    return out

@case('Mengprofiel & LR', 'LR en mengverhouding', 'Vier allelen, slachtoffer 14/15, verdachte 16/18, θ = 0: LR = 1/(2·p₁₆·p₁₈) = 1/(2 × 0,25 × 0,15) = 13,3; M_x = (420 + 390)/3640 = 0,22. Met θ = 0,03 onafhankelijk in Python (Balding & Nichols 1994)')
def _(pg):
    pg.evaluate("__go('mix');__set('mx-th','0');__tbl('mx-tbl',[['D3','14 15 16 18','1450 1380 420 390','0,12 0,26 0,25 0,15','14 15','16 18']],'mix')")
    c = pg.evaluate("[...document.querySelector('#mx-out tbody tr').cells].map(td=>__n(td.textContent))")
    pg.evaluate("__set('mx-th','0,03')"); c2 = pg.evaluate("__n(document.querySelector('#mx-out tbody tr').cells[5].textContent)")
    th = 0.03; p1 = (1*th+(1-th)*0.25)/(1+3*th); p2 = (1*th+(1-th)*0.15)/(1+4*th)
    return [('LR (θ = 0)', c[5], 1/(2*0.25*0.15), 0.003), ('M_x', c[2], 810/3640, 0.03), ('LR (θ = 0,03)', c2, 1/(2*p1*p2), 0.005)]

def main():
    rows = []; fails = 0
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1400, 'height': 900})
        pg.add_init_script("try{localStorage.setItem('labkit:v1:lang','"+__import__('os').environ.get('LABKIT_LANG','nl')+"')}catch(e){}")
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(URL); pg.wait_for_timeout(800); pg.evaluate(HELPERS)
        for tool, name, src, fn in CASES:
            try:
                checks = fn(pg)
            except Exception as e:
                checks = [('fout bij uitvoeren', float('nan'), 0, 0)]; print('  !', tool, name, e)
            for label, got, exp, tol in checks:
                ok = got == got and abs(got - exp) <= abs(exp) * tol + 1e-9
                dev = (got - exp) / exp * 100 if exp else 0
                fails += 0 if ok else 1
                rows.append((tool, name, label, exp, got, dev, ok, src))
                print(f"{'OK ' if ok else 'FOUT'} {tool:24} {name:32} {label:28} verwacht {exp:<12.6g} Labkit {got:<12.6g} ({dev:+.2f}%)")
        b.close()
    fmtn = lambda v: (f"{v:.4g}" if abs(v) < 1e5 else f"{v:.4e}").replace('.', ',')
    md = ['# Validatie Labkit BML', '', f'Automatisch gegenereerd op {datetime.date.today().isoformat()} door `tests/validate.py`.',
          'Elke rij voert gepubliceerde of onafhankelijk berekende data in via de interface van Labkit en vergelijkt de getoonde uitkomst met de referentie.', '',
          f'**Resultaat: {len(rows) - fails} van {len(rows)} controles binnen tolerantie.**', '',
          '| Tool | Dataset | Grootheid | Referentie | Labkit | Afwijking | Status | Bron |', '|---|---|---|---:|---:|---:|---|---|']
    for tool, name, label, exp, got, dev, ok, src in rows:
        md.append(f"| {tool} | {name} | {label} | {fmtn(exp)} | {fmtn(got) if got == got else '–'} | {dev:+.2f}% | {'✅' if ok else '❌'} | {src} |")
    md += ['', 'Toleranties: rekenregels 0,1–0,5%; gepubliceerde receptgrammen (afgerond in de bron) 1–3%; densitometrie op de getekende demo-gel 5%.']
    (ROOT / 'tests' / 'VALIDATIE.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
    if errs: print('Paginafouten:', errs); fails += 1
    print(f"\n{len(rows) - fails} / {len(rows)} geslaagd"); sys.exit(1 if fails else 0)
# ---------------- Nieuwe tools (S40) ----------------
@case('pH bijstellen', 'Tris-Cl uit Tris-base', 'Sambrook & Russell, Molecular Cloning (3e druk), Appendix 1: 1 L 1 M Tris-Cl uit Tris-base vraagt ongeveer 70 / 60 / 42 mL geconcentreerd HCl (12,1 M) voor pH 7,4 / 7,6 / 8,0')
def _(pg):
    pg.evaluate("__go('phadj')")
    out = []
    for ph, exp, tol in (('7,4', 70, 0.05), ('7,6', 60, 0.05), ('8,0', 42, 0.06)):
        pg.evaluate("ph=>{__set('pa-sys','8.06');__set('pa-pka','8,06');__set('pa-ph',ph);"
                    "__set('pa-c','1000');__set('pa-v','1000');__set('pa-start','base');__set('pa-titr','12,1');}", ph)
        out.append(('HCl bij pH ' + ph + ' (mL)', pg.evaluate("__mlbig()"), exp, tol))
    return out


@case('pH bijstellen', 'Acetaatbuffer met NaOH', 'Henderson-Hasselbalch: 100 mL 0,1 M azijnzuur naar pH 4,76 (= pKa) vraagt de helft aan NaOH, dus 5,0 mmol; uit 1 M is dat 5,0 mL')
def _(pg):
    pg.evaluate("__go('phadj')")
    pg.evaluate("__set('pa-sys','4.76');__set('pa-pka','4,76');__set('pa-ph','4,76');"
                "__set('pa-c','100');__set('pa-v','100');__set('pa-start','acid');__set('pa-titr','1')")
    return [('NaOH (mL)', pg.evaluate("__mlbig()"), 5.0, 0.002),
            ('omgezet deel (%)', pg.evaluate("__kv('#pa-out','Deel van de buffer')"), 50, 0.002)]


@case('Celkweekmedium klaarmaken', '500 mL met 10% FBS', 'Thermo Fisher, Cell Culture Basics: percentages gaan over het eindvolume, dus 500 mL met 10% FBS, 1x pen/strep uit 100x en 2 mM glutamine uit 200 mM geeft 50 + 5 + 5 mL supplement en 440 mL basismedium')
def _(pg):
    pg.evaluate("__go('medium');__set('md-v','500');__set('md-fbs','10');__set('md-ps','1');__set('md-gln','2')")
    rows = pg.evaluate("[...document.querySelectorAll('#md-out tbody tr')].map(r=>__n(r.cells[2].textContent))")
    return [('basismedium (mL)', rows[0], 440, 0.001), ('FBS (mL)', rows[1], 50, 0.001),
            ('pen/strep (mL)', rows[2], 5, 0.001), ('glutamine (mL)', rows[3], 5, 0.001),
            ('totaal (mL)', rows[4], 500, 0.001)]


# ---------------- Sequentie (S191–S194) ----------------
@case('Sequentie', 'Reverse complement met ambigue basen', 'IUPAC-complementen volgens NC-IUB (Cornish-Bowden, Nucleic Acids Res 13:3021–3030, 1985); onafhankelijk nagerekend met Biopython Seq.reverse_complement(): ATGCRYSWKMBDHVN → NBDHVKMWSRYGCAT')
def _(pg):
    pg.evaluate("__go('seq');__set('sq-op','rc');__set('sq-in','>t\\n1 ATGC RYSW\\n9 KMBD HVN')")
    rc = pg.evaluate("document.getElementById('sq-out').value")
    pg.evaluate("__set('sq-in','>a\\nACGU\\n>b\\nGGA')")
    multi = pg.evaluate("document.getElementById('sq-out').value")
    return [('reverse complement gelijk', int(rc == 'NBDHVKMWSRYGCAT'), 1, 0),
            ('multi-FASTA per record', int(multi == '>a_rc\nACGT\n>b_rc\nTCC'), 1, 0)]

@case('Sequentie', 'M13 forward (−20): GC en molmassa', 'Thermo Fisher, DNA and RNA Molecular Weights and Conversions: ssDNA = A×313,21 + T×304,2 + C×289,18 + G×329,21 − 61,96 (5′-OH); voor GTAAAACGACGGCCAGT 5228,47 g/mol. Onafhankelijk nagerekend met Biopython: molecular_weight (5′-fosfaat) − HPO₃ (79,98) = 5228,42; gc_fraction = 52,94%; dubbelstrengs 10380,76')
def _(pg):
    pg.evaluate("__go('seq');__set('sq-type','dna');__set('sq-in','GTAAAACGACGGCCAGT')")
    kv = lambda k: pg.evaluate("k=>__kv('#sq-facts',k)", k)
    return [('lengte (nt)', kv('Lengte'), 17, 0), ('GC (%)', kv('GC'), 52.94, 0.001),
            ('molmassa ssDNA (g/mol)', kv('Molmassa ssDNA'), 5228.42, 0.0005),
            ('molmassa dsDNA (g/mol)', kv('Molmassa dsDNA'), 10380.76, 0.0005)]

@case('Sequentie', 'ORF van kanR in pFA6a-kanMX6', 'Het GenBank-bestand zelf (Addgene 39296, tests/fixtures/pFA6a-kanMX6.gb): CDS KanR, aph(3′)-Ia, op 459..1268 (+ streng), 810 nt inclusief stop = 269 aa; codetabel 1 van NCBI (The Genetic Codes), alle zes tabellen gelijk aan Biopython Bio.Data.CodonTable')
def _(pg):
    fa = (ROOT / 'tests' / 'fixtures' / 'pFA6a-kanMX6.fa').read_text(encoding='utf-8')
    pg.evaluate("fa=>{__go('seq');__set('sq-code','1');__set('sq-min','200');__set('sq-in',fa)}", fa)
    rows = pg.evaluate("[...document.querySelectorAll('#sq-orf tbody tr')].map(r=>[r.cells[0].textContent.trim(),...[...r.cells].slice(1).map(c=>__n(c.textContent))])")
    k = next((r for r in rows if r[0] == '+3' and r[1] == 459), [None, float('nan')] * 3)
    return [('ORF +3 begin', k[1], 459, 0), ('ORF +3 einde (met stop)', k[2], 1268, 0), ('lengte (aa)', k[3], 269, 0)]

@case('Sequentie', 'Knipplaatsen en doorsturen, pFA6a-kanMX6', 'Biopython Bio.Restriction (REBASE) op pFA6a-kanMX6 (Addgene 39296, 3938 bp circulair), dezelfde referentie als de Plasmidekaart: 22 van de 50 enzymen knippen één keer, EcoRI op 1517 en BamHI op 44. Doorsturen: het reverse complement komt als FASTA in de in-silico digestie (3938 bp) en "Naar Sequentie" zet een selectie terug')
def _(pg):
    fa = (ROOT / 'tests' / 'fixtures' / 'pFA6a-kanMX6.fa').read_text(encoding='utf-8')
    pg.evaluate("fa=>{__go('seq');__set('sq-op','rc');__set('sq-enz','');__set('sq-uniq',true);__set('sq-circ',true);__set('sq-in',fa)}", fa)
    site = lambda e: pg.evaluate("e=>{const r=[...document.querySelectorAll('#sq-re tbody tr')].find(r=>r.cells[0].textContent.trim()===e);return r?__n(r.cells[2].textContent):NaN}", e)
    out = [('enzymen die één keer knippen', pg.evaluate("__big('#sq-re')"), 22, 0),
           ('EcoRI (positie)', site('EcoRI'), 1517, 0), ('BamHI (positie)', site('BamHI'), 44, 0)]
    pg.evaluate("__set('sq-op','rc');[...document.querySelectorAll('#sq-send button')].find(b=>b.textContent.includes('Restrictiedigestie')).click()")
    dg = pg.evaluate("const v=document.getElementById('dg-seq').value;[v.startsWith('>pFA6a-kanMX6_rc\\n')?1:0,v.split('\\n')[1].length]")
    out += [('FASTA-kop in de digestie', dg[0], 1, 0), ('lengte in de digestie (bp)', dg[1], 3938, 0)]
    back = pg.evaluate("""(()=>{const t=document.getElementById('dg-seq');t.value='>x\\nGAATTCAAAA';t.dispatchEvent(new Event('input',{bubbles:true}));
        t.setSelectionRange(3,9);document.querySelector('[data-to-seq=dg-seq]').click();return document.getElementById('sq-in').value})()""")
    out.append(('selectie terug in Sequentie', int(back == 'GAATTC'), 1, 0))
    pg.evaluate("__set('dg-seq','');__set('sq-in','')")
    return out

@case('Alignment bekijken', 'Invoercontrole voor Clustal Omega', "Eisen van Clustal Omega aan zijn invoer (EBI-handleiding; leesbibliotheek squid: naam tot 64 tekens, daarom hier de strengere grens van 30 voor vervolgprogramma's): unieke namen, IUPAC-tekens voor het soort, één soort per run, geen lege reeksen; elke controle krijgt één kapotte invoer en moet precies die ene melding geven")
def _(pg):
    pg.evaluate("__go('aln');document.getElementById('al-prep-d').open=true")
    cases = {'dup': '>a\nACGT\n>a\nACGA\n', 'chars': '>a\nACGT1\n>b\nACGA\n', 'mixed': '>a\nACGTACGT\n>b\nMKVLAAGIVGLLLAQ\n',
             'long': '>' + 'x' * 31 + '\nACGT\n>b\nACGA\n', 'empty': '>a\n>b\nACGA\n'}
    out = []
    chk = "[...document.querySelectorAll('#al-fb-chk [data-chk]')].map(e=>e.dataset.chk).join()"
    for k, t in cases.items():
        pg.evaluate("t=>__set('al-fb',t)", t); pg.wait_for_timeout(150)
        out.append((k + ': precies die melding', int(pg.evaluate(chk) == k), 1, 0))
    # regeleinden via een bestand (een tekstvak slaat CR al plat)
    for name, buf in (('CRLF', b'>a\r\nACGT\r\n>b\r\nACGA\r\n'), ('CR', b'>a\rACGT\r>b\rACGA\r')):
        pg.set_input_files('#al-fb-file', files=[{'name': 'x.fa', 'mimeType': 'text/plain', 'buffer': buf}]); pg.wait_for_timeout(250)
        out.append((name + ': melding en schone uitvoer', pg.evaluate("()=>+(" + chk + "==='eol'&&document.getElementById('al-fb-out').value===['>a','ACGT','>b','ACGA',''].join(String.fromCharCode(10)))"), 1, 0))
    pg.evaluate("__set('al-fb','>a'+String.fromCharCode(10)+'ACGT'+String.fromCharCode(10)+'>b'+String.fromCharCode(10)+'ACGA')"); pg.wait_for_timeout(150)
    out.append(('goede invoer: geen melding', pg.evaluate("document.querySelectorAll('#al-fb-chk [data-chk]').length"), 0, 0))
    pg.evaluate("__set('al-fb','')")
    return out


@case('Alignment bekijken', 'Clustal → FASTA → Clustal zonder verlies', "De vier .aln-bestanden uit tests/fixtures/aln (Biopython-testsuite): Opslaan als FASTA, dat weer inlezen, opslaan als Clustal en weer inlezen geeft dezelfde namen, sequenties en volgorde; de formaatlezers en -schrijvers van de viewer zelf (geen externe referentie nodig: de wet is gelijkheid)")
def _(pg):
    D = ROOT / 'tests' / 'fixtures' / 'aln'
    pg.evaluate("__go('aln')")
    out = []
    for f in sorted(p.name for p in D.glob('*.aln')):
        pg.evaluate("t=>{__set('al-in',t);__set('al-gap','');__set('al-from','');__set('al-to','');__set('al-tr','0')}", (D / f).read_text(encoding='utf-8')); pg.wait_for_timeout(120)
        r = pg.evaluate("""()=>{const v=__alnVm, j=m=>JSON.stringify([m.names,m.seqs]), a=j(v.m); const step=fm=>{__set('al-xf',fm); const t=v.outText; __set('al-in',t); return t};
            const fa=step('fasta'), b=j(v.m), fm1=v.m.format; const cl=step('clustal'), c=j(v.m); return [a===b?1:0, fm1==='fasta'?1:0, a===c?1:0, v.m.format==='clustal'?1:0]}""")
        out += [(f + ': FASTA gelijk', r[0], 1, 0), (f + ': Clustal gelijk', r[2], 1, 0)]
    pg.evaluate("__set('al-in','');__set('al-xf','fasta')")
    pg.evaluate("document.getElementById('al-prep-d').open=true")
    out.append(('koppeling naar EBI', int(pg.evaluate("document.getElementById('al-ebi').href") == 'https://www.ebi.ac.uk/jdispatcher/msa/clustalo'), 1, 0))
    return out


@case('Alignment bekijken', 'Figuur: blokken, residuen en één afgedrukte pagina', "tests/fixtures/aln/hedgehog.aln (Biopython-testsuite, 5 sequenties × 447 kolommen): bij n residuen per regel zijn het ceil(447/n) blokken en staat elke kolom van elke sequentie en van de conserveringsregel precies één keer in de figuur; afdrukken (print-CSS, A4) geeft één pagina; het eigen telwerk is de wet, geen externe referentie")
def _(pg):
    import re, math
    f = ROOT / 'tests' / 'fixtures' / 'aln' / 'hedgehog.aln'
    pg.evaluate("__go('aln')"); pg.evaluate("t=>{__set('al-in',t);__set('al-fg-from','');__set('al-fg-to','')}", f.read_text(encoding='utf-8'))
    pg.evaluate("document.getElementById('al-fig-d').open=true"); pg.wait_for_timeout(300)
    n, L = pg.evaluate("[__alnVm.m.names.length, __alnVm.m.len]")
    out = []
    for per in (50, 100):
        pg.evaluate("p=>__set('al-fg-per',p)", str(per)); pg.wait_for_timeout(150)
        r = pg.evaluate("()=>{const f=__alnVm.makeFig(); return [f.blocks, f.texts.filter(t=>t[3].mono).reduce((s,t)=>s+t[2].length,0)]}")
        out += [(f'{per} per regel: blokken', r[0], math.ceil(L / per), 0), (f'{per} per regel: residuen in de figuur', r[1], (n + 1) * L, 0)]
    pg.evaluate("__set('al-fg-from','101');__set('al-fg-to','300');__set('al-fg-per','50')"); pg.wait_for_timeout(150)
    out.append(('deel 101-300: residuen', pg.evaluate("__alnVm.makeFig().texts.filter(t=>t[3].mono).reduce((s,t)=>s+t[2].length,0)"), (n + 1) * 200, 0))
    pg.evaluate("__set('al-fg-from','');__set('al-fg-to','');__set('al-fg-per','60')"); pg.wait_for_timeout(150)
    pg.evaluate("__alnVm.printSetup()"); pg.emulate_media(media='print')
    pdf = pg.pdf(format='A4', print_background=True)
    out.append(('afdruk: pagina\'s', len(re.findall(rb'/Type\s*/Page[^s]', pdf)), 1, 0))
    pg.emulate_media(media='screen'); pg.evaluate("document.body.classList.remove('al-printing');__set('al-in','');__set('al-fg-per','60')")
    return out


@case('Alignment bekijken', 'Projectbestand: opslaan, wissen, openen', "tests/fixtures/aln/hedgehog.aln met een boom en instellingen van elk blok (kleur, drempel, motief, volgorde met de hand, referentie, bijsnijden, vertaling-uit, figuur); het opgeslagen JSON-bestand terugladen moet elke waarde, de boom en de handmatige volgorde teruggeven; gelijkheid is de wet")
def _(pg):
    import json, tempfile, os
    f = ROOT / 'tests' / 'fixtures' / 'aln' / 'hedgehog.aln'
    pg.evaluate("__go('aln')")
    pg.evaluate("t=>__set('al-in',t)", f.read_text(encoding='utf-8')); pg.wait_for_timeout(300)
    pg.evaluate("()=>{__set('al-col','ident');__set('al-cbs',true);__set('al-thr','70');__set('al-motif','C');__set('al-gap','30');__set('al-from','10');__set('al-to','300');"
                "__set('al-xf','clustal');__set('al-gm','mis');__set('al-ct','80');__set('al-cl','8');__set('al-fg-per','40');__set('al-fg-title','Proef');__set('al-fg-cons',false);__set('al-dnd','(a:0.1,b:0.2);')}")
    pg.wait_for_timeout(200)
    pg.evaluate("()=>{__set('al-ref','1');const v=__alnVm; v.hand=v.m.names.map((_,i)=>v.m.names.length-1-i); __set('al-ord','hand')}"); pg.wait_for_timeout(200)
    snap = "()=>{const v=__alnVm; return JSON.stringify([v.txt,v.dnd,v.col,v.cbs,v.thr,v.motif,v.ord,v.hand,v.ref,v.tr,v.gap,v.from,v.to,v.xf,v.gm,v.ct,v.cl,v.fgPer,v.fgTitle,v.fgCons,v.m.len,v.m.names])}"
    before = pg.evaluate(snap)
    pg.evaluate("document.getElementById('al-proj-d').open=true")
    with pg.expect_download() as d: pg.evaluate("document.getElementById('al-proj-save').click()")
    path = d.value.path()
    j = json.loads(open(path, encoding='utf-8').read())
    out = [('bestand: app en tool', int(j['app'] == 'Labkit BML' and j['tool'] == 'aln'), 1, 0), ('bestand: boom', int(j['boom'] == '(a:0.1,b:0.2);'), 1, 0)]
    pg.evaluate("()=>{for (const k of ['al-dnd','al-motif','al-gap','al-from','al-to','al-fg-title']) __set(k,''); __set('al-col','auto');__set('al-cbs',false);__set('al-ord','file');__set('al-ref','');__set('al-thr','50');__set('al-fg-per','60');__set('al-fg-cons',true);__set('al-xf','fasta');__set('al-gm','ign');__set('al-ct','90');__set('al-cl','20');__set('al-in','')}")
    pg.wait_for_timeout(200)
    out.append(('na wissen: anders', int(pg.evaluate(snap) != before), 1, 0))
    pg.set_input_files('#al-proj-file', path); pg.wait_for_timeout(600)
    out.append(('na openen: alles gelijk', int(pg.evaluate(snap) == before), 1, 0))
    # de invoeropslag heeft de nieuwe waarden: na herladen staan ze er nog (de handmatige volgorde zit alleen in het projectbestand)
    pg.reload(); pg.wait_for_timeout(1200); pg.evaluate(HELPERS); pg.evaluate("__go('aln')"); pg.wait_for_timeout(300)
    out.append(('na herladen: instellingen en boom', int(pg.evaluate("()=>{const v=__alnVm; return JSON.stringify([v.txt,v.dnd,v.col,v.thr,v.motif,v.gap,v.from,v.to,v.xf,v.fgPer,v.fgTitle])}") == json.dumps([j['uitlijning'], j['boom'], 'ident', '70', 'C', '30', '10', '300', 'clustal', '40', 'Proef'], separators=(',', ':'), ensure_ascii=False)), 1, 0))
    bad = os.path.join(tempfile.gettempdir(), 'labkit_bad_proj.json'); open(bad, 'w').write('{"app":"Labkit BML","data":{}}')
    pg.evaluate("document.getElementById('al-proj-d').open=true"); pg.set_input_files('#al-proj-file', bad); pg.wait_for_timeout(300)
    out.append(('sessiebestand wordt geweigerd', pg.evaluate("document.querySelectorAll('#al-proj-d .note.bad, #al-proj-d [class*=bad]').length>0?1:0"), 1, 0))
    pg.evaluate("()=>{for (const k of ['al-dnd','al-motif','al-gap','al-from','al-to','al-fg-title']) __set(k,''); __set('al-col','auto');__set('al-ord','file');__set('al-thr','50');__set('al-fg-per','60');__set('al-xf','fasta');__set('al-gm','ign');__set('al-ct','90');__set('al-cl','20');__set('al-cbs',false);__set('al-fg-cons',true);__set('al-in','')}")
    return out

@case('Alignment bekijken', 'Eigen Sanger-read in de uitlijning: de variant staat in referentienummering', 'Verzonnen referentie van 150 basen (vaste pseudo-willekeurige reeks) en een tweede rij met een insertie, zodat de referentie een gat heeft; de read is basen 21-130 met één substitutie op referentiepositie 71 en gaat via de knop Naar Alignment bekijken in het Chromatogram. Verwacht: HGVS g.-notatie (den Dunnen e.a. 2016, Hum Mutat 37:564) g.71X>Y op de referentie zonder gaten, de read als derde rij met de gewijzigde base in de kolom van referentiepositie 71')
def _(pg):
    s = 5; ref = ''
    for _ in range(150):
        s = (s * 1103515245 + 12345) % 2147483648; ref += 'ACGT'[s * 4 // 2147483648]
    oth = {'A': 'C', 'C': 'G', 'G': 'T', 'T': 'A'}
    rrow = ref[:40] + '-' + ref[40:]; orow = ref[:40] + 'G' + ref[40:]
    read = ref[20:70] + oth[ref[70]] + ref[71:130]
    hg = 'g.71' + ref[70] + '>' + oth[ref[70]]
    pg.evaluate("__go('aln')")
    pg.evaluate("t=>{__set('al-read','');__set('al-in',t)}", '>ref\n' + rrow + '\n>ander\n' + orow + '\n'); pg.wait_for_timeout(200)
    pg.evaluate(ALN_RESET); pg.evaluate("__set('al-vref','0')")
    pg.evaluate("__go('sanger')"); pg.wait_for_timeout(200)
    pg.evaluate("r=>{__sgVm.clear();__set('sg-paste','>mijnread\\n'+r)}", read); pg.wait_for_timeout(300)
    pg.evaluate("document.getElementById('sg-to-aln').click()"); pg.wait_for_timeout(400)
    pg.evaluate(ALN_OPEN, 'al-var-d'); pg.wait_for_timeout(250)
    rows = pg.evaluate("[...document.querySelectorAll('#al-var tbody tr')].map(r=>[...r.cells].map(c=>c.textContent.trim()))")
    mine = [r for r in rows if r[0] == 'mijnread']
    m = pg.evaluate("({names: __alnVm.m.names, seqs: __alnVm.m.seqs})")
    col = 71  # referentiepositie 71 staat na het gat in kolom 41 in kolom 72 (0-gebaseerd 71)
    out = [('tool gewisseld naar de uitlijning', 1 if pg.evaluate("location.hash") == '#aln' else 0, 1, 0),
           ('read als derde rij', 1 if m['names'][2:] == ['mijnread'] else 0, 1, 0),
           ('variant van de read ' + hg, 1 if len(mine) == 1 and mine[0][1] == hg else 0, 1, 0),
           ('positie op de referentie', int(mine[0][2]) if mine else -1, 71, 0),
           ('gewijzigde base in de kolom van positie 71', 1 if m['seqs'][2][col] == oth[ref[70]] and m['seqs'][0][col] == ref[70] else 0, 1, 0),
           ('read zonder gaten gelijk aan de ingevoerde read', 1 if m['seqs'][2].replace('-', '') == read else 0, 1, 0)]
    pg.evaluate("()=>{__set('al-read','');__set('al-in','')}"); pg.evaluate("()=>{__go('sanger');__sgVm.clear();__go('aln')}")
    return out


@case('Alignment bekijken', 'Clustal-gidsboom (.dnd) tekenen met taklengtes', 'tests/fixtures/aln/small.dnd in de opmaak van Clustal W/Omega (een knoop per regel, drietak in de wortel; Newick-formaat volgens Felsenstein, PHYLIP-documentatie). Verwacht, met de hand opgeteld: afstand tot de wortel A 0,15, B 0,25, C 0,36, D e 0,46, E 0,70; in de rechthoekige tekening staat elk label op x = 14 + afstand x 360/0,70 (taklengtes op schaal), in de radiale op straal 4 + afstand x 160/0,70 van het midden; schaalstreep 0,2')
def _(pg):
    exp = {'A': 0.15, 'B': 0.25, 'C': 0.36, 'D e': 0.46, 'E': 0.70}
    pg.evaluate("__go('aln')"); pg.evaluate("t=>__set('al-dnd',t)", (ROOT / 'tests' / 'fixtures' / 'aln' / 'small.dnd').read_text(encoding='utf-8'))
    pg.evaluate("__set('al-tmode','rect')"); pg.evaluate(ALN_OPEN, 'al-tv-d'); pg.wait_for_timeout(300)
    lab = "[...document.querySelectorAll('#al-tree svg text')].map(e=>[e.textContent,+e.getAttribute('x'),+e.getAttribute('y')])"
    t = pg.evaluate(lab)
    out = [('labels (5 bladen + schaal)', len(t), 6, 0)]
    for name, d in exp.items():
        x = [r[1] for r in t if r[0] == name]
        out.append(('rechthoekig: x van ' + name, x[0] if x else -1, 14 + d * 360 / 0.7, 0.002))
    out.append(('schaalstreep', float(t[-1][0]) if t else -1, 0.2, 0))
    pg.evaluate("__set('al-tmode','radial')"); pg.wait_for_timeout(300)
    t = pg.evaluate(lab); svg = pg.evaluate("document.querySelector('#al-tree svg').getAttribute('width')")
    c = float(svg) / 2
    for name, d in exp.items():
        r = [((x - c) ** 2 + (y - c) ** 2) ** 0.5 for n, x, y in t if n == name]
        out.append(('radiaal: straal van ' + name, r[0] if r else -1, 4 + d * 160 / 0.7, 0.002))
    pg.evaluate("()=>{__set('al-tmode','rect');__set('al-dnd','')}")
    return out

@case('Alignment bekijken', 'Neighbour-joining uit de identiteitsmatrix: uitgewerkt voorbeeld', 'Het vijf-taxa-voorbeeld uit het Wikipedia-artikel Neighbor joining (methode Saitou & Nei 1987, Mol Biol Evol 4:406; Q-criterium Studier & Keppler 1988): afstanden a-b 5, a-c 9, a-d 9, a-e 8, b-c 10, b-d 10, b-e 9, c-d 8, c-e 7, d-e 3 met als boom a 2, b 3, c 4, d 2, e 1 en binnentakken 3 (ab|cde) en 2 (abc|de). Als uitlijning van 40 basen waarin elke tak zijn eigen posities muteert, zodat het aantal verschillen per paar precies die afstand is; afstand = 1 - identiteit, dus elke tak gedeeld door 40')
def _(pg):
    import re
    br = [('a', 2), ('b', 3), ('ab', 3), ('c', 4), ('abc', 2), ('d', 2), ('e', 1)]
    seqs = {x: ['A'] * 40 for x in 'abcde'}; k = 0
    for side, n in br:
        for _ in range(n):
            for x in side: seqs[x][k] = 'C'
            k += 1
    fa = ''.join('>' + x + '\n' + ''.join(v) + '\n' for x, v in seqs.items())
    pg.evaluate("__go('aln')"); pg.evaluate("t=>__set('al-in',t)", fa); pg.wait_for_timeout(200)
    pg.evaluate(ALN_RESET); pg.evaluate("()=>{__set('al-tsrc','nj');__set('al-tmode','rect')}"); pg.wait_for_timeout(100); pg.evaluate("__set('al-tdist','p')")
    pg.evaluate(ALN_OPEN, 'al-tv-d'); pg.wait_for_timeout(300)
    nwk = pg.evaluate("document.getElementById('al-nj-out').value")
    leaf = {m[0]: float(m[1]) * 40 for m in re.findall(r'([a-e]):([0-9.]+)', nwk)}
    inner = sorted(float(x) * 40 for x in re.findall(r'\):([0-9.]+)', nwk))
    out = [('tak ' + x, leaf.get(x, -1), v, 1e-6) for x, v in [('a', 2), ('b', 3), ('c', 4), ('d', 2), ('e', 1)]]
    out += [('binnentakken', len(inner), 2, 0), ('binnentak ab|cde', inner[1] if len(inner) == 2 else -1, 3, 1e-6), ('binnentak abc|de', inner[0] if inner else -1, 2, 1e-6)]
    pg.evaluate("__set('al-ord','tree')"); pg.wait_for_timeout(200)
    order = pg.evaluate("__alnVm.order.map(i=>__alnVm.m.names[i])")
    leaves = re.findall(r'([a-e]):', nwk)
    side = pg.evaluate("[...document.querySelectorAll('#al-tree .aln-tside > div')].map(d=>d.textContent)")
    out += [('rijvolgorde = volgorde van de bladen', 1 if order == leaves else 0, 1, 0),
            ('uitlijning naast elk blad', 1 if side == [''.join(seqs[x]) for x in leaves] else 0, 1, 0)]
    pg.evaluate("()=>{__set('al-ord','file');__set('al-tsrc','dnd');__set('al-in','')}")
    return out

@case('Alignment bekijken', 'Paarsgewijs uitlijnen: Durbin et al. 1998 en een affien gat', 'Durbin, Eddy, Krogh & Mitchison 1998, Biological Sequence Analysis, par. 2.3 (fig. 2.5 en 2.6): HEAGAWGHEE tegen PAWHEAE met BLOSUM50 en lineaire gatstraf 8 geeft globaal (Needleman-Wunsch) score 1 en lokaal (Smith-Waterman) AWGHE / AW-HE met score 28 (5 + 15 - 8 + 10 + 6). BLOSUM50 uit het NCBI-bestand. Affien, met de hand: AAAGGGTTT tegen AAATTT, DNA +5/-4, gat openen 10 en verlengen 0,5 (EMBOSS-conventie: een gat van k kost 10 + (k - 1) x 0,5) geeft 6 x 5 - 11 = 19 met een gat van drie')
def _(pg):
    pg.evaluate("__go('aln')"); pg.evaluate(ALN_OPEN, 'al-pw-d')
    pg.evaluate("()=>{__set('al-pw-a','>x\\nHEAGAWGHEE');__set('al-pw-b','>y\\nPAWHEAE');__set('al-pw-mat','BLOSUM50');__set('al-pw-go','8');__set('al-pw-ge','8');__set('al-pw-mode','global')}"); pg.wait_for_timeout(250)
    out = [('globaal: score', pg.evaluate("__alnVm.pw.score"), 1, 0)]
    pg.evaluate("__set('al-pw-mode','local')"); pg.wait_for_timeout(250)
    r = pg.evaluate("({s: __alnVm.pw.score, a: __alnVm.pw.a, b: __alnVm.pw.b, pre: document.getElementById('al-pw-out').textContent})")
    out += [('lokaal: score', r['s'], 28, 0), ('lokaal: AWGHE / AW-HE', 1 if (r['a'], r['b']) == ('AWGHE', 'AW-HE') and 'AWGHE' in r['pre'] and 'AW-HE' in r['pre'] else 0, 1, 0)]
    pg.evaluate("()=>{__set('al-pw-a','AAAGGGTTT');__set('al-pw-b','AAATTT');__set('al-pw-mat','DNA');__set('al-pw-go','10');__set('al-pw-ge','0,5');__set('al-pw-mode','global')}"); pg.wait_for_timeout(250)
    r = pg.evaluate("({s: __alnVm.pw.score, b: __alnVm.pw.b})")
    out += [('affien: score', r['s'], 19, 0), ('affien: een gat van drie', 1 if r['b'] == 'AAA---TTT' else 0, 1, 0)]
    pg.evaluate("document.getElementById('al-pw-use').click()"); pg.wait_for_timeout(250)
    out.append(('als uitlijning geopend', 1 if pg.evaluate("__alnVm.m.seqs.join(',')") == 'AAAGGGTTT,AAA---TTT' else 0, 1, 0))
    pg.evaluate("()=>{__set('al-pw-a','');__set('al-pw-b','');__set('al-pw-mat','auto');__set('al-pw-go','10');__set('al-pw-ge','0,5');__set('al-in','')}")
    return out

@case('Alignment bekijken', 'Een paar korte sequenties uitlijnen (progressief)', 'Zelf opgesteld uit één voorouder (33 aminozuren) met een substitutie, een deletie van drie, een insertie van drie en een kortere staart; methode in grote lijnen als Clustal W (Thompson, Higgins & Gibson 1994, Nucleic Acids Res 22:4673): de rijen zonder gaten zijn de invoer, de gemeenschappelijke stukken staan in één kolom, de deletie is één gat van drie')
def _(pg):
    base = 'MKTAYIAKQRQISFVKSHFSRQLEERLGLIEVQ'
    S = [('orig', base), ('subst', base.replace('AYIAK', 'AYLAK')), ('del3', base[:12] + base[15:]), ('ins3', base[:20] + 'GGG' + base[20:]), ('kort', base[:28])]
    fasta = '\n'.join('>' + n + '\n' + s for n, s in S)
    pg.evaluate("__go('aln')"); pg.evaluate(ALN_OPEN, 'al-msa-d')
    pg.evaluate("t=>__set('al-msa-in',t)", fasta)
    pg.wait_for_function("document.getElementById('al-msa-out')", timeout=10000)
    r = pg.evaluate("({names: __alnVm.msa.names, seqs: __alnVm.msa.seqs, note: !!document.querySelector('#al-msa-d .note')})")
    rows = r['seqs']
    same = all(row.replace('-', '') == s for row, (n, s) in zip(rows, S))
    col = rows[0].find('LEERLG')
    ins = rows[3].find('GGG')
    dele = ''.join(c for i, c in enumerate(rows[2]) if not (ins <= i < ins + 3))
    out = [('rijen zonder gaten = invoer', 1 if same and r['names'] == [n for n, _ in S] else 0, 1, 0),
           ('alle rijen even lang', len(set(map(len, rows))), 1, 0),
           ('LEERLG in één kolom', 1 if all(row.find('LEERLG') == col for row in rows[:4]) else 0, 1, 0),
           ('deletie als één gat van drie', 1 if dele == 'MKTAYIAKQRQI---KSHFSRQLEERLGLIEVQ' else 0, 1, 0),
           ('melding over EBI zichtbaar', 1 if r['note'] else 0, 1, 0)]
    pg.evaluate("document.getElementById('al-msa-use').click()"); pg.wait_for_timeout(250)
    out.append(('als uitlijning geopend', 1 if pg.evaluate("__alnVm.m.seqs.length") == 5 else 0, 1, 0))
    pg.evaluate("()=>{__set('al-msa-in','');__set('al-in','')}")
    return out

if __name__ == '__main__':
    main()
