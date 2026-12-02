"""
Labkit BML - opstarttijd en taalbestanden.

Laadt de app in het Nederlands en het Engels en controleert:
- DOMContentLoaded blijft onder het budget (standaard 2500 ms; LABKIT_BUDGET_MS om aan te passen); ook het eerste beeld (FCP, S124) staat erbij;
- het Engelse woordenboek (i18n-en.js) wordt alleen voor Engels geladen;
- in het Engels zijn de koppen van alle tools vertaald, ook van tools die niet open staan
  (sinds S271 in één vertaalronde bij het opstarten, zonder observer of luie modus);
- de alignmentviewer (S171) houdt bij 60 x 5000 kolommen alleen de zichtbare rijen in de DOM en
  tekent een scrollstap binnen één frame (ALN_FRAME_MS, standaard 16 ms);
- web/index.html en web/i18n-en.js groeien niet meer dan 5% boven tests/perf_baseline.json (S134);
- de JS-heap na het openen van alle tools en de gel-editor met de testgel blijft onder LABKIT_HEAP_MB (standaard 40);
- de gel-editor verwerkt de realistische testgel (rechtzetten, lanen, banden, meten) binnen GEL_MS (standaard 1000 ms) (S135);
- typen in de zwaarste tools geeft binnen INP_MS (standaard 100 ms) een nieuw beeld (Event Timing, zoals INP) (S135);
- in GitHub Actions komt een tabel met alle metingen in de samenvatting van de run (GITHUB_STEP_SUMMARY) (S136);
- het opstarten (fase 10): tijd van start() en de hele opstartvolgorde, DOM-knopen en JS-heap direct na het laden;
  de knopen blijven onder LABKIT_DOM (standaard 30000), de opstartvolgorde onder LABKIT_INIT_MS (standaard 1500 ms);
- geen scriptfouten.
Gebruik: python tests/perf_budget.py            (exitcode 1 bij problemen)
         python tests/perf_budget.py --baseline legt de huidige groottes vast als nieuwe basis (na een bewuste groei)
"""
import json, os, pathlib, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
URL = (ROOT / 'web' / 'index.html').as_uri()
BUDGET = int(os.environ.get('LABKIT_BUDGET_MS', '2500'))
ROWS = []  # (meting, waarde, budget) voor de CI-samenvatting

def run(lang):
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1400, 'height': 900})
        pg.add_init_script("try{localStorage.setItem('labkit:v1:lang','" + lang + "')}catch(e){}")
        errs, files = [], []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('request', lambda r: files.append(r.url.split('/')[-1].split('?')[0]))
        best = None
        for _ in range(3):  # beste van drie: de eerste keer is de schijfcache nog koud
            pg.goto('about:blank'); pg.goto(URL); pg.wait_for_load_state('load')
            dcl, fcp = pg.evaluate("async()=>{ await new Promise(r=>requestAnimationFrame(()=>setTimeout(r,50)));"  # het eerste beeld valt na 'load'
                                   " return [Math.round(performance.getEntriesByType('navigation')[0].domContentLoadedEventEnd),"
                                   " Math.round((performance.getEntriesByName('first-contentful-paint')[0]||{startTime:-1}).startTime)]; }")
            if best is None or dcl < best: best, bfcp = dcl, fcp
        pending = pg.evaluate("LANG!=='en'?[]:[...document.querySelectorAll('section.tool .tool-head h2')].filter(h=>{ const v=I18N_EN[h.innerHTML.trim()]; return v!=null&&v!==h.innerHTML.trim(); }).map(h=>h.closest('section').id)")
        b.close()
    issues = []
    if best > BUDGET: issues.append(f'DOMContentLoaded {best} ms > budget {BUDGET} ms')
    if lang == 'nl' and 'i18n-en.js' in files: issues.append('Engels woordenboek geladen in het Nederlands')
    if lang == 'en' and 'i18n-en.js' not in files: issues.append('Engels woordenboek niet geladen')
    if pending: issues.append(f'{len(pending)} toolkoppen niet vertaald: ' + ', '.join(pending[:5]))
    issues += ['scriptfout: ' + e for e in errs]
    print(f'[{lang}] DOMContentLoaded {best} ms (budget {BUDGET} ms), eerste beeld (FCP) {bfcp} ms' + ('' if issues else ', in orde'))
    ROWS.append((f'Opstarttijd (DOMContentLoaded, {lang})', f'{best} ms', f'{BUDGET} ms'))
    ROWS.append((f'Eerste beeld (first contentful paint, {lang})', f'{bfcp} ms', '—'))
    return issues

ALN_FRAME_MS = float(os.environ.get('ALN_FRAME_MS', '16'))
ALN_PIM_MS = float(os.environ.get('ALN_PIM_MS', '250'))  # S190: zonder worker ~350 ms (hier) en ver daarboven in CI; met worker ~60 ms hier en 88–158 ms in CI (het tekenen van de 3600 cellen)

def aln():
    """60 sequenties van 5000 kolommen: alleen zichtbare rijen in de DOM, scrollen binnen een frame."""
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1400, 'height': 900})
        pg.add_init_script("try{localStorage.setItem('labkit:v1:lang','nl')}catch(e){}")
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(URL); pg.wait_for_load_state('load'); pg.evaluate("location.hash='aln'"); pg.wait_for_timeout(200)
        r = pg.evaluate("""async()=>{ const s='ACGT-'.repeat(1000), e=document.getElementById('al-in');
          e.value=Array.from({length:60},(_,i)=>'>s'+i+'\\n'+s.slice(i%5)+s.slice(0,i%5)).join('\\n');
          e.dispatchEvent(new Event('input')); await new Promise(r=>setTimeout(r,300));
          const v=document.getElementById('al-view'), max=v.scrollWidth-v.clientWidth, ts=[];
          for(let i=1;i<=100;i++){ const t0=performance.now(); v.scrollLeft=max*i/100; v.scrollTop=i%2?9999:0;
            v.dispatchEvent(new Event('scroll')); await Promise.resolve(); await Promise.resolve();
            document.body.offsetHeight; ts.push(performance.now()-t0); }
          ts.sort((a,b)=>a-b);
          return {rows:document.querySelectorAll('#al-view .aln-seq').length, p95:ts[95],
                  last:[...document.querySelectorAll('#al-view .aln-ruler span')].pop().textContent}; }""")
        # S190: de identiteitsmatrix van deze 60 x 5000 gaat naar de worker; de pagina mag niet langer dan ALN_PIM_MS vastzitten
        r.update(pg.evaluate("""async()=>{ let gap=0, last=performance.now(), go=true;
          const tick=()=>{ const n=performance.now(); gap=Math.max(gap,n-last); last=n; if(go) requestAnimationFrame(tick); }; requestAnimationFrame(tick);
          document.getElementById('al-pim-d').open=true;
          for(let i=0;i<500&&document.querySelectorAll('#al-hm tbody tr').length<60;i++) await new Promise(r=>setTimeout(r,10));
          go=false; return {pimGap:gap, pimRows:document.querySelectorAll('#al-hm tbody tr').length, pimMode:__alnVm.workerMode()}; }"""))
        b.close()
    issues = []
    if r['rows'] >= 60 or r['rows'] < 10: issues.append(f"alignmentviewer: {r['rows']} rijen in de DOM (verwacht alleen de zichtbare)")
    if r['last'] != '5000': issues.append(f"alignmentviewer: liniaal eindigt op {r['last']}, verwacht 5000")
    if r['p95'] > ALN_FRAME_MS: issues.append(f"alignmentviewer: scrollstap {r['p95']:.1f} ms > {ALN_FRAME_MS} ms")
    if r['pimRows'] != 60: issues.append(f"identiteitsmatrix: {r['pimRows']} van de 60 rijen")
    if r['pimMode'] != 'worker': issues.append(f"identiteitsmatrix: worker draait niet vanaf file:// (mode {r['pimMode']})")
    if r['pimGap'] > ALN_PIM_MS: issues.append(f"identiteitsmatrix: pagina {r['pimGap']:.0f} ms vast > {ALN_PIM_MS:.0f} ms")
    issues += ['scriptfout: ' + e for e in errs]
    print(f"[aln] 60 x 5000 kolommen: {r['rows']} rijen in de DOM, scrollstap p95 {r['p95']:.1f} ms, identiteitsmatrix ({r['pimMode']}) langste blokkade {r['pimGap']:.0f} ms" + ('' if issues else ', in orde'))
    ROWS.append(('Identiteitsmatrix 60 x 5000, langste blokkade', f"{r['pimGap']:.0f} ms", f'{ALN_PIM_MS:.0f} ms'))
    ROWS.append(('Alignmentviewer scrollstap p95', f"{r['p95']:.1f} ms", f'{ALN_FRAME_MS:g} ms'))
    return issues

INIT_MS = float(os.environ.get('LABKIT_INIT_MS', '1500'))
DOM_MAX = int(os.environ.get('LABKIT_DOM', '30000'))

# tools die bewust direct opgezet worden: de app-schil, de gelfoto-editor, Oplossing (bufImg bij het
# opstarten), Plaatindeling en Curve (tblSnap leest ze elke 1,5 s), de timers en het rapport
EAGER = {'start', 'inst', 'timers', 'report'}  # de app-schil (S127: gel-editor, oplossing, curve en plaat zijn ook lui)

def startup():
    """Opstarten zonder iets te openen (beste van drie): start() (de componenten opzetten), de hele
    opstartvolgorde (lk-init0 tot lk-init1 in src/legacy/init.js), DOM-knopen, opgezette Vue-apps, heap."""
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1400, 'height': 900})
        pg.add_init_script("try{localStorage.clear();localStorage.setItem('labkit:v1:lang','nl')}catch(e){}")
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        cdp = pg.context.new_cdp_session(pg)
        best = None
        for _ in range(3):
            pg.goto('about:blank'); pg.goto(URL); pg.wait_for_load_state('load')
            r = pg.evaluate("""()=>{ const m=n=>performance.getEntriesByName(n)[0].startTime;
              return {mount:m('lk-mount')-m('lk-init0'), init:m('lk-init1')-m('lk-init0'),
                      nodes:document.getElementsByTagName('*').length,
                      apps:document.querySelectorAll('[data-v-app]').length,
                      eager:TOOLS.filter(t=>!lkLazy(t))}; }""")
            if best is None or r['init'] < best['init']: best = r
        cdp.send('HeapProfiler.collectGarbage')
        best['heap'] = cdp.send('Runtime.getHeapUsage')['usedSize'] / 2**20
        b.close()
    issues = []
    if best['init'] > INIT_MS: issues.append(f"opstartvolgorde {best['init']:.0f} ms > {INIT_MS:.0f} ms")
    if best['nodes'] > DOM_MAX: issues.append(f"{best['nodes']} DOM-knopen na het laden > {DOM_MAX}")
    stray = [t for t in best['eager'] if t not in EAGER]
    if stray: issues.append('tools die bij het opstarten al zijn opgezet (horen lui te wachten): ' + ', '.join(stray))
    print('[start] niet-lui bij het opstarten:', ', '.join(best['eager']))
    issues += ['scriptfout: ' + e for e in errs]
    print(f"[start] componenten opzetten {best['mount']:.0f} ms, hele opstartvolgorde {best['init']:.0f} ms, "
          f"{best['nodes']} DOM-knopen, {best['apps']} Vue-apps opgezet, heap {best['heap']:.1f} MB" + ('' if issues else ', in orde'))
    ROWS.append(('Opstarten: componenten opzetten', f"{best['mount']:.0f} ms", '—'))
    ROWS.append(('Opstarten: hele opstartvolgorde', f"{best['init']:.0f} ms", f'{INIT_MS:.0f} ms'))
    ROWS.append(('DOM-knopen na het laden', str(best['nodes']), str(DOM_MAX)))
    ROWS.append(('JS-heap na het laden', f"{best['heap']:.1f} MB", '—'))
    return issues

SIZES = ['web/index.html', 'web/i18n-en.js']
BASE = ROOT / 'tests' / 'perf_baseline.json'

def size():
    """Groei van de gebouwde bestanden ten opzichte van de vastgelegde basis; meer dan 5% is een fout."""
    now = {f: (ROOT / f).stat().st_size for f in SIZES}
    if '--baseline' in sys.argv: BASE.write_text(json.dumps(now, indent=1) + '\n')
    base = json.loads(BASE.read_text())
    issues = []
    for f in SIZES:
        g = now[f] / base[f] - 1
        print(f'[size] {f}: {now[f] / 1024:.0f} kB ({g:+.1%} t.o.v. basis)')
        ROWS.append((f'Grootte {f}', f'{now[f] / 1024:.0f} kB ({g:+.1%})', f"{base[f] * 1.05 / 1024:.0f} kB"))
        if g > 0.05: issues.append(f'{f} is {g:.1%} groter dan de basis (max 5%); bewust? python tests/perf_budget.py --baseline')
    return issues

HEAP_MB = float(os.environ.get('LABKIT_HEAP_MB', '40'))

def heap():
    """JS-heap na garbage collection, nadat elke tool open is geweest en de gel-editor de testgel heeft verwerkt."""
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1400, 'height': 900})
        pg.add_init_script("try{localStorage.setItem('labkit:v1:lang','nl')}catch(e){}")
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        cdp = pg.context.new_cdp_session(pg)
        pg.goto(URL); pg.wait_for_load_state('load')
        pg.evaluate("async()=>{ for(const t of TOOLS){ location.hash=t; await new Promise(r=>setTimeout(r,30)); } location.hash='gelfoto'; }")
        pg.set_input_files('#gf-file', str(ROOT / 'tests' / 'fixtures' / 'gel_realistic.png')); pg.wait_for_timeout(700)
        pg.evaluate("$('#gf-n').value=''; document.getElementById('gf-auto').click()"); pg.wait_for_timeout(1500)
        lanes = pg.evaluate("gf.lanes.length")
        cdp.send('HeapProfiler.collectGarbage')
        mb = cdp.send('Runtime.getHeapUsage')['usedSize'] / 2**20
        b.close()
    issues = [f'JS-heap {mb:.1f} MB > {HEAP_MB:.0f} MB'] if mb > HEAP_MB else []
    if not lanes: issues.append('heap: de gel-editor vond geen lanen in de testgel; de meting telt dan niet')
    issues += ['scriptfout: ' + e for e in errs]
    print(f'[heap] alle tools + gel-editor: {mb:.1f} MB (limiet {HEAP_MB:.0f} MB)' + ('' if issues else ', in orde'))
    ROWS.append(('JS-heap na alle tools + gel-editor', f'{mb:.1f} MB', f'{HEAP_MB:.0f} MB'))
    return issues

GEL_MS = float(os.environ.get('GEL_MS', '1000'))
INP_MS = float(os.environ.get('INP_MS', '100'))
# zwaarste tools bij typen (S135: alle tools gemeten, deze zaten bovenaan) plus de grote dataplakvelden
INP_TOOLS = ['qplate', 'km', 'oplossing', 'curve', 'qpcr', 'pcr', 'reeks', 'stat', 'elisa', 'seq', 'hwe']  # hwe sinds S131 (de exacte toets liep bij elke toets)

def gel_inp():
    """Gel-editorbenchmark (beste van drie) en de reactietijd bij typen in INP_TOOLS."""
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1400, 'height': 900})
        pg.add_init_script("try{localStorage.setItem('labkit:v1:lang','nl')}catch(e){}"
                           "window.__ev=[]; new PerformanceObserver(l=>{ for(const e of l.getEntries()) __ev.push([e.name,e.duration]); }).observe({type:'event',durationThreshold:16,buffered:true});")
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(URL); pg.wait_for_load_state('load'); pg.evaluate("location.hash='gelfoto'")
        pg.set_input_files('#gf-file', str(ROOT / 'tests' / 'fixtures' / 'gel_realistic.png')); pg.wait_for_timeout(700)
        runs = [pg.evaluate("""()=>{ const T=[]; let t=performance.now(); const lap=()=>{ const n=performance.now(); T.push(n-t); t=n; };
          gfAutoStraighten(); lap(); gfDetectLanes(); lap(); gfDetectBands(); lap(); gf.marks=[]; document.getElementById('gf-measall').click(); lap();
          return {T, lanes:gf.lanes.length, marks:gf.marks.length}; }""") for _ in range(3)]
        g = min(runs, key=lambda r: sum(r['T']))
        pg.wait_for_timeout(600)  # rechtzetten start na 350 ms nog een lanedetectie (gfUpdate); niet meetellen bij het typen
        slow = []
        for t in INP_TOOLS:
            pg.evaluate(f"location.hash='{t}'"); pg.wait_for_timeout(50)
            box = pg.locator(f'#t-{t} textarea:visible')
            if not box.count(): box = pg.locator(f'#t-{t} input:not([type]):visible, #t-{t} input[type=text]:visible, #t-{t} input[inputmode]:visible')
            box.first.focus(); pg.keyboard.press('End'); ms = []
            for _ in range(2):  # beste van twee rondes: één hapering van de CI-machine is geen trage tool
                pg.evaluate("__ev=[]")
                for _ in range(4): pg.keyboard.type('1', delay=20); pg.keyboard.press('Backspace', delay=20)  # 3 -> 31 -> 3: echte waarden, geen onzin
                pg.wait_for_timeout(150)
                ms.append(pg.evaluate("Math.max(0,...__ev.map(e=>e[1]))"))
            slow.append((min(ms), t))
        b.close()
    issues = []
    gms = sum(g['T'])
    if gms > GEL_MS: issues.append(f'gel-editor: testgel verwerken {gms:.0f} ms > {GEL_MS:.0f} ms')
    if g['lanes'] != 11 or not g['marks']: issues.append(f"gel-editor: {g['lanes']} lanen en {g['marks']} metingen (verwacht 11 lanen en metingen)")
    worst = max(slow)
    issues += [f'typen in {t}: {ms:.0f} ms > {INP_MS:.0f} ms' for ms, t in slow if ms > INP_MS]
    issues += ['scriptfout: ' + e for e in errs]
    print(f"[gel] testgel: {gms:.0f} ms (rechtzetten {g['T'][0]:.0f}, lanen {g['T'][1]:.0f}, banden {g['T'][2]:.0f}, meten {g['T'][3]:.0f}; budget {GEL_MS:.0f} ms)"
          + ('' if gms <= GEL_MS else ' TE TRAAG'))
    print(f'[inp] typen in {len(slow)} tools: traagste {worst[1]} {worst[0]:.0f} ms (budget {INP_MS:.0f} ms)' + ('' if worst[0] <= INP_MS else ' TE TRAAG'))
    ROWS.append(('Gel-editor testgel', f'{gms:.0f} ms', f'{GEL_MS:.0f} ms'))
    ROWS.append((f'Typen (traagste: {worst[1]})', f'{worst[0]:.0f} ms', f'{INP_MS:.0f} ms'))
    return issues

GEL_BIG_MS = float(os.environ.get('GEL_BIG_MS', '250'))  # S129: zonder worker ~310-340 ms hier, met worker ~110 ms

def gel_big():
    """Een foto van 2400 px (de testgel opgeschaald, zoals een telefoonfoto na gfFromImage) laden: de pixelstap en de
    kamtanden gaan naar de gel-worker; de langste taak op de hoofddraad blijft onder GEL_BIG_MS (S129)."""
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1400, 'height': 900})
        pg.add_init_script("try{localStorage.clear();localStorage.setItem('labkit:v1:lang','nl')}catch(e){}")
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(URL); pg.wait_for_load_state('load'); pg.evaluate("location.hash='gelfoto'"); pg.wait_for_timeout(500)
        import base64
        b64 = base64.b64encode((ROOT / 'tests' / 'fixtures' / 'gel_realistic.png').read_bytes()).decode()
        r = pg.evaluate("""async (b64)=>{ const a=new Image(); a.src='data:image/png;base64,'+b64; await a.decode();
          const c=document.createElement('canvas'); c.width=2400; c.height=Math.round(a.naturalHeight*2400/a.naturalWidth); c.getContext('2d').drawImage(a,0,0,c.width,c.height);
          const big=new Image(); big.src=c.toDataURL('image/png'); await big.decode();
          const lt=[]; const ob=new PerformanceObserver(l=>{ for(const e of l.getEntries()) lt.push(e.duration); }); ob.observe({type:'longtask'});
          await gfFromImage(big); await new Promise(r=>setTimeout(r,300)); ob.disconnect();
          return {max:Math.max(0,...lt), lanes:gf.lanes.length, mode:gfWorkerMode(), w:gf.src.width}; }""", b64)
        b.close()
    issues = []
    if r['mode'] != 'worker': issues.append(f"gel-editor: worker draait niet vanaf file:// (mode {r['mode']})")
    if r['lanes'] != 11: issues.append(f"gel-editor (2400 px): {r['lanes']} lanen (verwacht 11)")
    if r['max'] > GEL_BIG_MS: issues.append(f"gel-editor: foto van 2400 px laden houdt de pagina {r['max']:.0f} ms vast > {GEL_BIG_MS:.0f} ms")
    issues += ['scriptfout: ' + e for e in errs]
    print(f"[gelbig] foto van {r['w']} px ({r['mode']}): langste taak {r['max']:.0f} ms, {r['lanes']} lanen" + ('' if issues else ', in orde'))
    ROWS.append(('Gel-editor foto 2400 px laden, langste taak', f"{r['max']:.0f} ms", f'{GEL_BIG_MS:.0f} ms'))
    return issues

SG_GAP_MS = float(os.environ.get('SG_GAP_MS', '100'))

# 20 .ab1-bestanden op de batch van het chromatogram slepen en meten hoe lang de hoofddraad
# hoogstens vastzit (het grootste gat tussen twee requestAnimationFrames) tot alle 20 zijn uitgelijnd (S163)
SG_DROP = """async (b64)=>{ const bin=atob(b64), u=new Uint8Array(bin.length); for(let i=0;i<bin.length;i++) u[i]=bin.charCodeAt(i);
  const vm=__sgVm; vm.bclear(); vm.clear();
  const ab=await new Promise(r=>{ const dt=new DataTransfer(); dt.items.add(new File([u],'a.ab1'));
    vm.load(dt.files[0]).then(()=>r(vm.read)); });
  const el=document.getElementById('sg-ref'); el.value='>ref\\n'+ab.bases.slice(50,1050); el.dispatchEvent(new Event('input'));
  await new Promise(r=>setTimeout(r,100));
  const dt=new DataTransfer(); for(let i=0;i<20;i++) dt.items.add(new File([u],'m'+i+'.ab1'));
  let gap=0, last=performance.now(), go=true;
  const tick=()=>{ const n=performance.now(); gap=Math.max(gap,n-last); last=n; if(go) requestAnimationFrame(tick); };
  requestAnimationFrame(tick);
  const t0=performance.now();
  document.querySelector('#sg-bp .dropzone').dispatchEvent(new DragEvent('drop',{dataTransfer:dt,bubbles:true,cancelable:true}));
  while(!(vm.bsamples.length===20&&!vm.bbusy)) await new Promise(r=>setTimeout(r,10));
  const ms=performance.now()-t0; go=false;
  return {gap, ms, mode:vm.workerMode(), ok:vm.bsamples.filter(x=>x.aln).length}; }"""

def sanger(worker=True):
    import base64
    b64 = base64.b64encode((ROOT / 'tests' / 'fixtures' / '3730.ab1').read_bytes()).decode()
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1400, 'height': 900})
        pg.add_init_script("try{localStorage.clear();localStorage.setItem('labkit:v1:lang','nl')}catch(e){}" + ('' if worker else ';window.Worker=undefined'))
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(URL); pg.wait_for_load_state('load')
        lazy = pg.evaluate("!window.__sgVm")
        pg.evaluate("location.hash='sanger'"); pg.wait_for_function("window.__sgVm")
        r = pg.evaluate(SG_DROP, b64)
        b.close()
    issues = []
    if worker:
        if not lazy: issues.append('chromatogram: al opgezet bij het opstarten (hoort pas bij het openen)')
        if r['mode'] != 'worker': issues.append(f"chromatogram: worker draait niet vanaf file:// (mode {r['mode']})")
        if r['gap'] > SG_GAP_MS: issues.append(f"chromatogram: 20 bestanden zetten de pagina {r['gap']:.0f} ms vast > {SG_GAP_MS:.0f} ms")
    if r['ok'] != 20: issues.append(f"chromatogram: {r['ok']} van de 20 bestanden uitgelijnd")
    issues += ['scriptfout: ' + e for e in errs]
    print(f"[sanger] 20 .ab1 in de batch ({r['mode']}): klaar in {r['ms']:.0f} ms, langste blokkade {r['gap']:.0f} ms" + ('' if issues else ', in orde'))
    if worker: ROWS.append(('Chromatogram 20 bestanden, langste blokkade', f"{r['gap']:.0f} ms", f'{SG_GAP_MS:.0f} ms'))
    return issues

def main():
    issues = size()
    issues += startup()
    for lang in ('nl', 'en'):
        issues += [f'[{lang}] {i}' for i in run(lang)]
    issues += aln()
    issues += heap()
    issues += gel_inp()
    issues += gel_big()
    issues += sanger()
    out = os.environ.get('GITHUB_STEP_SUMMARY')
    if out:
        with open(out, 'a', encoding='utf8') as fh:
            fh.write('## Prestaties\n\n| Meting | Waarde | Budget |\n|---|---|---|\n')
            fh.writelines(f'| {m} | {w} | {b} |\n' for m, w, b in ROWS)
            fh.write('\n' + ('**Problemen:**\n\n' + ''.join(f'- {i}\n' for i in issues) if issues else 'Alles binnen het budget.\n'))
    for i in issues: print('  ' + i)
    sys.exit(1 if issues else 0)

if __name__ == '__main__':
    if '--sanger' in sys.argv: sanger(True); sanger(False); sys.exit(0)
    if '--gelbig' in sys.argv: [print(i) for i in gel_big()]; sys.exit(0)
    if '--start' in sys.argv: [print(i) for i in startup()]; sys.exit(0)
    main()
