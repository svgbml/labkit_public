import test from 'node:test';
import assert from 'node:assert/strict';
import {countColonies} from '../../src/lib/colonycount.js';
import {MODEL} from '../../src/lib/colonymodel.js';

/* een schaal van 240 × 240: donkere tafel, lichte wand, agar (r 100) met een verloop, 25 lichte
   kolonies (r 4) op een raster, één paar dat elkaar raakt, en een helder spikkeltje dat niet telt */
function dish() {
  const w = 240, h = 240, cx = 122, cy = 118, R = 100, d = new Uint8ClampedArray(w * h * 4);
  const dots = [];
  for (let i = -2; i <= 2; i++) for (let j = -2; j <= 2; j++) dots.push([cx + 28 * i, cy + 28 * j]);
  dots.push([cx + 14 + 4, cy + 14], [cx + 14 - 4, cy + 14]);   // twee kolonies die elkaar raken
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const r = Math.hypot(x - cx, y - cy);
    let v = r > R + 6 ? 40 : r > R ? 180 : 90 + 0.1 * (x - cx);
    if (r < R && dots.some(([a, b]) => Math.hypot(x - a, y - b) <= 4)) v = 200;
    if (x === cx - 14 && y === cy - 14) v = 220;                // spikkel van één pixel
    d.set([v, v, v, 255], 4 * (y * w + x));
  }
  return {d, w, h, cx, cy, R};
}

test('kolonies tellen: schaal gevonden, kolonies en een raakpaar geteld, spikkel en rand genegeerd', () => {
  const {d, w, h, cx, cy, R} = dish(), out = countColonies(d, w, h, 'auto', MODEL);
  assert.ok(out.found && Math.hypot(out.dish.x - cx, out.dish.y - cy) < 3, JSON.stringify(out.dish));
  assert.ok(out.dish.r > R - 4 && out.dish.r < R + 10, JSON.stringify(out.dish));   // binnen- of buitenkant van de wand
  const seen = out.spots.filter(c => c.p >= 0.35);
  assert.equal(seen.length, 27);
  assert.ok(seen.some(c => Math.hypot(c.x - cx, c.y - cy) < 1.5 && Math.abs(c.r - 4) < 2), 'posities staan op de schaal van de foto');
  assert.equal(countColonies(d, w, h, 'dark', MODEL).spots.filter(c => c.p >= 0.35).length, 0);
});

test('kolonies tellen: geen schaal op de foto geeft found: false', () => {
  const out = countColonies(new Uint8ClampedArray(4 * 200 * 100).fill(120), 200, 100, 'auto', MODEL);
  assert.equal(out.found, false);
  assert.equal(out.spots.length, 0);
});
