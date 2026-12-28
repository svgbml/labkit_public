<!-- ================= VERDUNNINGSREEKS: KOLONIES TELLEN UIT EEN FOTO (S59) =================
     Een foto van een petrischaal: countColonies() (src/lib/colonycount.js) zoekt de schaal en de
     kolonies erbinnen, in een worker. Tik op een kolonie om hem weg te halen, op lege agar om er een toe te voegen.
     "Zet in de verdunningsreeks" zet het totaal bij de gekozen buis en plaat van de tabel (event
     `fill(buis, plaat, aantal)`, Reeks.vue roept er edit() mee aan). Id's: r-photo, r-thr, r-pkind, r-pcv,
     r-pbuis, r-pplaat, r-pfill. -->
<template>
  <details style="margin-top:12px" @toggle="open = $event.target.open">
    <summary>{{ t('Kolonies tellen uit een foto') }}</summary>
    <template v-if="open">
    <div class="fields" style="margin-top:8px">
      <div class="f">
        <label for="r-photo">{{ t('Foto van de plaat (van boven)') }}</label>
        <input id="r-photo" type="file" accept="image/*" @change="load">
      </div>
      <div class="f">
        <label for="r-thr">{{ t('Drempel (hoger = alleen duidelijke kolonies)') }}</label>
        <input id="r-thr" type="range" min="3" max="12" step="1" v-model="thr">
      </div>
      <div class="f">
        <label for="r-pkind">{{ t('Kolonies zijn') }}</label>
        <select id="r-pkind" v-model="kind" @change="detect">
          <option value="auto">{{ t('lichter of donkerder dan de agar (automatisch)') }}</option>
          <option value="light">{{ t('lichter dan de agar') }}</option>
          <option value="dark">{{ t('donkerder dan de agar') }}</option>
          <option value="both">{{ t('allebei') }}</option>
        </select>
      </div>
    </div>
    <lk-note v-if="msg" :kind="msg[0]">{{ msg[1] }}</lk-note>
    <template v-if="res">
      <canvas id="r-pcv" style="width:100%;margin-top:8px;cursor:crosshair;touch-action:manipulation" @pointerup="tap"></canvas>
      <lk-kv :rows="[[t('Kolonies'), total]]"/>
      <div class="fields" style="margin-top:8px">
        <div class="f">
          <label for="r-pbuis">{{ t('Buis') }}</label>
          <select id="r-pbuis" v-model="tube">
            <option v-for="i in tubes" :key="i" :value="i">{{ t('Buis ' + i) }}</option>
          </select>
        </div>
        <div class="f">
          <label for="r-pplaat">{{ t('Plaat') }}</label>
          <select id="r-pplaat" v-model="plate">
            <option :value="0">{{ t('Plaat 1') }}</option>
            <option :value="1">{{ t('Plaat 2') }}</option>
          </select>
        </div>
      </div>
      <div class="row" style="margin-top:8px">
        <button type="button" id="r-pfill" @click="$emit('fill', +tube, +plate, String(total))">{{ t('Zet in de verdunningsreeks') }}</button>
      </div>
    </template>
    <p style="font-size:13px;color:var(--muted);margin:8px 0 0">{{ t('Elke gevonden kolonie krijgt een groene cirkel. De blauwe stippellijn is de gevonden schaal: alles daarbuiten telt niet mee. Tik op een kolonie om hem weg te halen, tik op lege agar om er een toe te voegen.') }}
      {{ t('Controleer de telling: op 256 testfoto’s met 15 tot 300 kolonies, bijna allemaal bloedagar, zat de helft er meer dan 9% naast.') }}
      <a href="https://doi.org/10.1038/s41597-023-02404-8" target="_blank" rel="noopener">{{ t('Testfoto’s') }}: Makrai et al. 2023</a></p>
    </template>
  </details>
</template>

<script>
import {countColonies} from '../lib/colonycount.js';
import {MODEL} from '../lib/colonymodel.js';
import {inWorker} from '../lib/inworker.js';
import ColonyWorker from '../workers/colony.worker.js?worker&inline';

let W = null;
const worker = () => W || (W = inWorker(() => new ColonyWorker(), {countColonies}));

export default {
  name: 'KolonieFoto',
  props: {tubes: {type: Array, default: () => []}},
  emits: ['fill'],
  data() { return {thr: '6', kind: 'auto', res: null, msg: null, open: false, tube: 1, plate: 0}; },
  computed: {
    /* de drempel 3–12 is een kans van 5–95%; wat je zelf aantikte (hand) gaat voor */
    colonies() { const cut = 0.05 + (num(this.thr) - 3) * 0.1; return this.res.spots.filter(c => c.hand ?? c.p >= cut); },
    total() { return this.colonies.length; }
  },
  updated() { this.draw(); },
  methods: {
    /* de foto verkleind tot hoogstens 1600 px; de pixels blijven buiten Vue (zoals in TelFoto.vue) */
    load(e) {
      const f = e.target.files && e.target.files[0]; if (!f) return;
      this.res = null; this._img = null;   /* de telling van de vorige foto weg tot deze geteld is */
      const run = this._run = (this._run || 0) + 1, img = new Image(), url = URL.createObjectURL(f);
      img.onload = () => {
        if (run !== this._run) { URL.revokeObjectURL(url); return; }   /* intussen een andere foto gekozen */
        const k = Math.min(1, 1600 / Math.max(img.width, img.height)), c = document.createElement('canvas');
        c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
        const g = c.getContext('2d'); g.imageSmoothingQuality = 'high'; g.drawImage(img, 0, 0, c.width, c.height); URL.revokeObjectURL(url);
        this._img = c; this.detect();
      };
      img.onerror = () => { URL.revokeObjectURL(url); if (run === this._run) this.msg = ['bad', this.t('Deze foto kan niet worden geopend. Gebruik een JPG of PNG.')]; };
      img.src = url;
    },
    async detect() {
      const c = this._img; if (!c) return;
      const run = this._run = (this._run || 0) + 1, px = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
      this.res = null; this.msg = ['info', this.t('Bezig met tellen…')];
      const res = await worker().call('countColonies', [px, c.width, c.height, this.kind, MODEL], [px.buffer]);
      if (run !== this._run) return;   /* intussen een andere foto of keuze */
      this.res = res;
      this.msg = !res.found ? ['warn', this.t('Geen schaal gevonden. Maak de foto recht van boven, met de hele schaal in beeld.')]
        : res.other ? ['info', this.t(res.which === 'light' ? 'Er zijn ook ' + res.other + ' donkere plekken. Zijn dat kolonies, kies dan “allebei”.' : 'Er zijn ook ' + res.other + ' lichte plekken. Zijn dat kolonies, kies dan “allebei”.')] : null;
    },
    draw() {
      const cv = document.getElementById('r-pcv'), c = this._img; if (!cv || !c || !this.res) return;
      cv.width = c.width; cv.height = c.height;
      const x = cv.getContext('2d'), lw = Math.max(2, c.width / 400), D = this.res.dish;
      x.drawImage(c, 0, 0); x.lineWidth = lw;
      x.setLineDash([4 * lw, 3 * lw]); x.strokeStyle = '#2f80ed'; x.beginPath(); x.arc(D.x, D.y, D.r, 0, 2 * Math.PI); x.stroke(); x.setLineDash([]);
      x.strokeStyle = '#18a957';
      this.colonies.forEach(p => { x.beginPath(); x.arc(p.x, p.y, p.r + lw, 0, 2 * Math.PI); x.stroke(); });
    },
    /* tik op een kolonie: weg; op lege agar binnen de schaal: een kolonie erbij */
    tap(e) {
      const cv = e.currentTarget, b = cv.getBoundingClientRect(), s = cv.width / b.width, X = (e.clientX - b.left) * s, Y = (e.clientY - b.top) * s;
      const {dish, spots} = this.res, on = this.colonies, far = p => Math.hypot(p.x - X, p.y - Y);
      const hit = on.filter(p => far(p) <= Math.max(p.r, 8 * s)).sort((p, q) => far(p) - far(q))[0];
      if (hit) hit.hand = false;
      else if (Math.hypot(X - dish.x, Y - dish.y) < dish.r) spots.push({x: X, y: Y, r: on.length ? on.reduce((a, p) => a + p.r, 0) / on.length : dish.r / 80, p: 1, hand: true});
    }
  }
};
</script>
