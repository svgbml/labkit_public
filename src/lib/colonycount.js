/* Kolonies tellen op een foto van een petrischaal (S59, telling vervangen voor #182).
   Van RADIUS tot en met countPlate() is dit count.js van https://github.com/svgbml/colony-counter: verander het daar en
   neem het over. De beslisbomen in colonymodel.js zijn geleerd van 369 foto's (Makrai e.a. 2023, CC BY 4.0,
   doi 10.6084/m9.figshare.22022540); op 256 platen met 15-300 kolonies was de mediane afwijking daar 9%.
   Hier staat alleen countColonies(): die brengt de schaal op de vaste maat en zet de posities terug op de foto. */
const RADIUS = 750; // every dish is brought to this radius (px) first, so that sizes mean the same in every photo
const median = (a) => { if (!a.length) return 0; const s = Float32Array.from(a).sort(); return s[s.length >> 1]; };

// ---------- images ----------
function blur(src, w, h, sigma) { // Gaussian, one direction after the other
  const n = Math.ceil(3 * sigma), k = new Float32Array(n + 1);
  let sum = 0;
  for (let i = 0; i <= n; i++) { k[i] = Math.exp(-i * i / (2 * sigma * sigma)); sum += i ? 2 * k[i] : k[i]; }
  for (let i = 0; i <= n; i++) k[i] /= sum;
  const tmp = new Float32Array(w * h), out = new Float32Array(w * h), line = new Float32Array(w + 2 * n);
  for (let y = 0; y < h; y++) {
    const o = y * w;
    line.fill(src[o], 0, n); line.set(src.subarray(o, o + w), n); line.fill(src[o + w - 1], n + w);
    for (let x = 0; x < w; x++) {
      let v = k[0] * line[x + n];
      for (let i = 1; i <= n; i++) v += k[i] * (line[x + n - i] + line[x + n + i]);
      tmp[o + x] = v;
    }
  }
  for (let y = 0; y < h; y++) {
    const o = y * w;
    for (let x = 0; x < w; x++) out[o + x] = k[0] * tmp[o + x];
    for (let i = 1; i <= n; i++) {
      const a = Math.max(0, y - i) * w, b = Math.min(h - 1, y + i) * w, f = k[i];
      for (let x = 0; x < w; x++) out[o + x] += f * (tmp[a + x] + tmp[b + x]);
    }
  }
  return out;
}
function half(src, w, h) {
  const W = w >> 1, H = h >> 1, out = new Float32Array(W * H);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) out[y * W + x] = src[2 * y * w + 2 * x];
  return { d: out, w: W, h: H };
}

// ---------- the dish ----------
// Returns {x, y, r}, or null when no circle stands out. Votes for circles on a small copy of the photo.
function findDish(rgba, w, h) {
  const f = Math.max(1, Math.max(w, h) / 240), W = Math.floor(w / f), H = Math.floor(h / f);
  const ch = [0, 1, 2].map(() => new Float32Array(W * H));
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const x0 = Math.floor(x * f), x1 = Math.max(x0 + 1, Math.floor((x + 1) * f)), y0 = Math.floor(y * f), y1 = Math.max(y0 + 1, Math.floor((y + 1) * f));
    const step = Math.max(1, Math.floor(f / 4));
    let n = 0; const s = [0, 0, 0];
    for (let Y = y0; Y < y1; Y += step) for (let X = x0; X < x1; X += step) { const i = 4 * (Y * w + X); s[0] += rgba[i]; s[1] += rgba[i + 1]; s[2] += rgba[i + 2]; n++; }
    for (let c = 0; c < 3; c++) ch[c][y * W + x] = s[c] / n;
  }
  // edge strength and direction: the colour channel with the strongest edge counts
  const gx = new Float32Array(W * H), gy = new Float32Array(W * H);
  for (const c of ch.map((d) => blur(d, W, H, 1.2))) for (let y = 1; y < H - 1; y++) for (let x = 1; x < W - 1; x++) {
    const i = y * W + x, a = c[i + 1] - c[i - 1], b = c[i + W] - c[i - W];
    if (a * a + b * b > gx[i] * gx[i] + gy[i] * gy[i]) { gx[i] = a; gy[i] = b; }
  }
  const N = 72, cos = [], sin = [];
  for (let k = 0; k < N; k++) { cos.push(Math.cos(2 * Math.PI * k / N)); sin.push(Math.sin(2 * Math.PI * k / N)); }
  const S = Math.min(W, H);
  // the part of the circle that lies on an edge pointing to or from the centre; the edge of the photo itself says nothing
  const score = (cx, cy, r) => {
    let sum = 0, seen = 0;
    for (let k = 0; k < N; k++) {
      const x = Math.round(cx + r * cos[k]), y = Math.round(cy + r * sin[k]);
      if (x < 1 || y < 1 || x >= W - 1 || y >= H - 1) continue;
      seen++;
      const i = y * W + x;
      sum += Math.min(1, Math.abs(gx[i] * cos[k] + gy[i] * sin[k]) / 24);
    }
    return seen < N * 0.4 ? 0 : (sum / seen) * (0.5 + 0.5 * seen / N) * (0.75 + 0.25 * r / (S / 2));
  };
  let best = [0, 0, 0, 0];
  for (let r = S * 0.25; r <= S * 0.53; r += 2) for (let cy = Math.max(r * 0.92, H * 0.25); cy <= Math.min(H - r * 0.92, H * 0.75); cy += 3) for (let cx = Math.max(r * 0.92, W * 0.25); cx <= Math.min(W - r * 0.92, W * 0.75); cx += 3) {
    const s = score(cx, cy, r); if (s > best[0]) best = [s, cx, cy, r];
  }
  if (!best[0]) return null;
  for (const d of [1, 0.5, 0.25]) for (let again = true, n = 0; again && n < 20; n++) {
    again = false;
    for (const [a, b, c] of [[d, 0, 0], [-d, 0, 0], [0, d, 0], [0, -d, 0], [0, 0, d], [0, 0, -d]]) {
      const s = score(best[1] + a, best[2] + b, best[3] + c);
      if (s > best[0]) { best = [s, best[1] + a, best[2] + b, best[3] + c]; again = true; }
    }
  }
  if (best[0] < 0.3) return null;
  return { x: (best[1] + 0.5) * f, y: (best[2] + 0.5) * f, r: best[3] * f, score: best[0] };
}

// ---------- spots ----------
const LEVELS = 3, SIGMA = 1.1; // three sizes per doubling
// g: brightness, colonies lighter than the agar. Returns spots {x, y, r, d}: d is the strength relative to the noise at that size.
function candidates(g, w, h, dish) {
  const out = [], q = 2 ** (1 / LEVELS);
  const strength = []; // per level, for the neighbouring sizes in describe()
  let img = { d: blur(g, w, h, Math.sqrt(SIGMA ** 2 - 0.25)), w, h };
  for (let o = 0, zoom = 1; o < 6; o++, zoom *= 2) {
    const G = [img.d];
    for (let i = 1; i < LEVELS + 3; i++) G.push(blur(G[i - 1], img.w, img.h, SIGMA * q ** (i - 1) * Math.sqrt(q * q - 1)));
    const D = [];
    for (let i = 0; i < LEVELS + 2; i++) { const a = new Float32Array(G[i].length); for (let j = 0; j < a.length; j++) a[j] = G[i][j] - G[i + 1][j]; D.push(a); }
    const W = img.w, H = img.h, limit = (dish.r * 0.985 / zoom) ** 2, inside = (x, y) => (x - dish.x / zoom) ** 2 + (y - dish.y / zoom) ** 2 < limit;
    const noise = D.map((a) => {
      const s = [], step = Math.max(1, Math.floor(a.length / 20000));
      for (let j = 0; j < a.length; j += step) if (inside(j % W, (j / W) | 0)) s.push(Math.abs(a[j]));
      return Math.max(0.05, 1.4826 * median(s));
    });
    strength.push({ D, noise, W, H, zoom });
    for (let i = 1; i <= LEVELS; i++) {
      const a = D[i], below = D[i - 1], above = D[i + 1], cut = Math.max(0.35, 2.5 * noise[i]);
      for (let y = 1; y < H - 1; y++) for (let x = 1; x < W - 1; x++) {
        const j = y * W + x, v = a[j];
        if (v < cut || v <= a[j - 1] || v < a[j + 1] || v <= a[j - W] || v < a[j + W] || v <= a[j - W - 1] || v < a[j + W + 1] || v <= a[j - W + 1] || v < a[j + W - 1] || !inside(x, y)) continue;
        let top = true;
        for (let k = -1; top && k <= 1; k++) for (let m = -1; m <= 1; m++) { const p = j + k * W + m; if (v < below[p] || v < above[p]) { top = false; break; } }
        if (!top) continue;
        const xx = a[j - 1] + a[j + 1] - 2 * v, yy = a[j - W] + a[j + W] - 2 * v, xy = (a[j + W + 1] + a[j - W - 1] - a[j + W - 1] - a[j - W + 1]) / 4;
        const fine = (l, m, n) => { const e = l + n - 2 * m; return e < 0 ? Math.max(-0.5, Math.min(0.5, (l - n) / (2 * e))) : 0; };
        out.push({ x: (x + fine(a[j - 1], v, a[j + 1])) * zoom, y: (y + fine(a[j - W], v, a[j + W])) * zoom,
          r: Math.SQRT2 * SIGMA * q ** (i + 0.5 + fine(below[j], v, above[j])) * zoom, v, d: v / noise[i],
          round: (xx * yy - xy * xy) / ((xx + yy) ** 2 + 1e-6) * 4, o, i });
      }
    }
    if (o < 5) img = half(G[LEVELS], W, H);
    if (img.w < 16 || img.h < 16) break;
  }
  return { spots: out, strength };
}

// ---------- numbers per spot ----------
const RAYS = 16, RC = [], RS = [];
for (let k = 0; k < RAYS; k++) { RC.push(Math.cos(2 * Math.PI * k / RAYS)); RS.push(Math.sin(2 * Math.PI * k / RAYS)); }
function describe(spots, planes, g, w, h, dish) {
  const at = (p, x, y) => p[Math.max(0, Math.min(h - 1, Math.round(y))) * w + Math.max(0, Math.min(w - 1, Math.round(x)))];
  // brightness of the agar over the whole plate
  const s = [];
  for (let i = 0; i < 4000; i++) { const a = i * 2.39996, r = dish.r * 0.9 * Math.sqrt(i / 4000); s.push(at(g, dish.x + r * Math.cos(a), dish.y + r * Math.sin(a))); }
  const agar = median(s), spread = Math.max(1, 1.4826 * median(s.map((v) => Math.abs(v - agar))));
  for (const c of spots) {
    const { x, y, r } = c, mid = [0, 0, 0], ring = [[], [], []];
    for (let p = 0; p < 3; p++) {
      let m = at(planes[p], x, y);
      for (let k = 0; k < RAYS; k += 2) m += at(planes[p], x + 0.4 * r * RC[k], y + 0.4 * r * RS[k]);
      mid[p] = m / 9;
      for (let k = 0; k < RAYS; k++) ring[p].push(at(planes[p], x + 1.7 * r * RC[k], y + 1.7 * r * RS[k]));
    }
    const base = ring.map(median), step = mid.map((v, p) => v - base[p]);
    const centre = (mid[0] + mid[1] + mid[2]) / 3, around = (base[0] + base[1] + base[2]) / 3, contrast = centre - around;
    const drops = [], edges = [], where = [];
    let deepest = 0;
    for (let k = 0; k < RAYS; k++) {
      let low = Infinity, steep = 0, pos = 1, prev = at(g, x + 0.3 * r * RC[k], y + 0.3 * r * RS[k]);
      for (let q = 0.5; q <= 1.91; q += 0.2) {
        const v = at(g, x + q * r * RC[k], y + q * r * RS[k]);
        if (prev - v > steep) { steep = prev - v; pos = q - 0.1; }
        if (v < low) low = v;
        prev = v;
      }
      drops.push(centre - low); edges.push(steep); where.push(pos);
      if (centre - low > deepest) deepest = centre - low;
    }
    drops.sort((a, b) => a - b); edges.sort((a, b) => a - b);
    const meanPos = where.reduce((a, b) => a + b) / RAYS, k = 1 / Math.max(2, contrast);
    const ringG = ring[0].map((v, i) => (v + ring[1][i] + ring[2][i]) / 3).sort((a, b) => a - b);
    const col = (v) => Math.max(...v) - Math.min(...v);
    c.contrast = contrast; c.step = step;
    c.f = [Math.log(r), c.d, c.v, contrast, contrast / spread, c.round,
      drops[0] * k, drops[3] * k, drops[8] * k, deepest * k, edges[0] * k, edges[3] * k, edges[8] * k, edges[8],
      meanPos, Math.sqrt(where.reduce((a, b) => a + (b - meanPos) ** 2, 0) / RAYS),
      (ringG[13] - ringG[2]) * k, (around - agar) / spread, around - agar, (centre - agar) / spread,
      1 - Math.hypot(x - dish.x, y - dish.y) / dish.r, col(mid) - col(base), (at(g, x, y) - centre) * k,
      Math.max(...mid), Math.max(...base), step[0] * k, step[1] * k, step[2] * k];
  }
}

// ---------- judgement ----------
// A tree is [feature, limit, left, right], where left and right are trees again; a leaf is a number.
function judge(forest, f) {
  let s = forest.start;
  for (const tree of forest.trees) {
    let n = tree;
    while (typeof n !== 'number') n = f[n[0]] <= n[1] ? n[2] : n[3];
    s += n;
  }
  return 1 / (1 + Math.exp(-s));
}
// The strongest spot wins; a weaker one with its centre inside it is dropped.
function thin(spots) {
  const kept = [], cell = 40, grid = new Map(), key = (x, y) => x * 1000 + y;
  let big = 0;
  for (const c of [...spots].sort((a, b) => b.p - a.p)) {
    const reach = Math.max(c.r, big), X = Math.floor(c.x / cell), Y = Math.floor(c.y / cell), n = Math.ceil(reach / cell);
    let hit = null;
    for (let i = X - n; !hit && i <= X + n; i++) for (let j = Y - n; j <= Y + n; j++) if ((hit = grid.get(key(i, j))?.find((k) => Math.hypot(k.x - c.x, k.y - c.y) < 0.85 * Math.max(k.r, c.r)))) break;
    if (hit) { hit.rivals++; continue; }
    c.rivals = 0;
    kept.push(c); big = Math.max(big, c.r);
    if (!grid.has(key(X, Y))) grid.set(key(X, Y), []);
    grid.get(key(X, Y)).push(c);
  }
  return kept;
}
// The same spots next to the rest of the plate: how usual are this size, contrast and colour?
function compare(spots) {
  const wm = (get) => { // median, weighted by how much each spot looks like a colony
    const s = spots.map((c) => [get(c), c.p ** 2]).sort((a, b) => a[0] - b[0]);
    let left = s.reduce((a, b) => a + b[1], 0) / 2;
    for (const [v, k] of s) if ((left -= k) <= 0) return v;
    return 0;
  };
  const size = wm((c) => Math.log(c.r)), contrast = wm((c) => Math.log(Math.max(1, c.contrast)));
  const sizeSpread = wm((c) => Math.abs(Math.log(c.r) - size));
  const unit = (v) => { const n = Math.hypot(...v) || 1; return v.map((x) => x / n); };
  const colour = unit([0, 1, 2].map((i) => wm((c) => unit(c.step)[i])));
  const total = spots.reduce((a, c) => a + c.p, 0), sure = spots.filter((c) => c.p > 0.5);
  for (const c of spots) {
    let near = Infinity, next = 0;
    for (const o of sure) if (o !== c) { const d = Math.hypot(o.x - c.x, o.y - c.y) / (o.r + c.r); if (d < near) { near = d; next = o.p; } }
    c.f2 = [Math.log(c.p / (1 - c.p + 1e-9) + 1e-9), Math.log(c.r) - size, Math.log(Math.max(1, c.contrast)) - contrast,
      unit(c.step).reduce((a, v, i) => a + v * colour[i], 0), Math.log(1 + total), total / spots.length, Math.min(20, near), next,
      Math.min(20, c.rivals), sizeSpread, size, contrast, ...c.f];
  }
}

// rgba: photo with a dish of radius RADIUS. Returns every possible colony with p, the chance that it is one.
function count(rgba, w, h, dish, { dark = false, model } = {}) {
  const planes = [0, 1, 2].map(() => new Float32Array(w * h)), g = new Float32Array(w * h);
  for (let i = 0; i < w * h; i++) {
    let s = 0;
    for (let p = 0; p < 3; p++) { const v = dark ? 255 - rgba[4 * i + p] : rgba[4 * i + p]; planes[p][i] = v; s += v; }
    g[i] = s / 3;
  }
  const soft = blur(g, w, h, 0.8);
  let { spots } = candidates(g, w, h, dish);
  describe(spots, planes, soft, w, h, dish);
  for (const c of spots) c.p = judge(model.first, c.f);
  spots = thin(spots.filter((c) => c.p > 0.02));
  if (!spots.length) return [];
  compare(spots);
  return spots.map((c) => ({ x: c.x, y: c.y, r: c.r, p: judge(model.second, c.f2) })).filter((c) => c.p > 0.05).sort((a, b) => b.p - a.p);
}
// which: 'light' or 'dark' colonies compared with the agar, 'both', or 'auto' (light or dark).
function countPlate(rgba, w, h, dish, which, model) {
  const light = which === 'dark' ? [] : count(rgba, w, h, dish, { model }), dark = which === 'light' ? [] : count(rgba, w, h, dish, { dark: true, model });
  // a glint on a dark colony looks like a small light one, a shadow beside a light colony like a small dark one: the larger wins
  const own = (list, other) => list.filter((c) => !other.some((o) => o.p > 0.5 && o.r > 1.3 * c.r && Math.hypot(o.x - c.x, o.y - c.y) < 1.2 * o.r));
  const mine = own(light, dark), theirs = own(dark, light);
  // Choosing both by itself would count bubbles and pen marks as well, so that is left to the person; other says how many there are.
  let other = 0;
  if (which === 'auto') {
    const sure = (list) => list.filter((c) => c.p > 0.7).length, a = sure(mine), b = sure(theirs);
    which = b >= 10 && b > 2 * a ? 'dark' : 'light';
    const [here, there] = which === 'dark' ? [b, a] : [a, b];
    if (there >= Math.max(6, 0.2 * here)) other = there;
  }
  return { which, other, spots: which === 'both' ? thin([...mine, ...theirs]) : which === 'dark' ? dark : light };
}

/* rgba: de foto. Geeft {dish: {x, y, r}, found, which, other, spots: [{x, y, r, p}]}; p is de kans dat een plek een kolonie is.
   Geen schaal gevonden (found: false): de grootste cirkel in het midden. */
function countColonies(rgba, w, h, which, model) {
  const seen = findDish(rgba, w, h), dish = seen || {x: w / 2, y: h / 2, r: Math.min(w, h) / 2.05};
  const W = Math.round(2.1 * RADIUS), k = RADIUS / dish.r, x0 = dish.x - W / 2 / k, y0 = dish.y - W / 2 / k, out = new Uint8ClampedArray(4 * W * W);
  for (let y = 0; y < W; y++) for (let x = 0; x < W; x++) {   // bilineair; buiten de foto zwart
    const X = x0 + (x + 0.5) / k - 0.5, Y = y0 + (y + 0.5) / k - 0.5, i = Math.floor(X), j = Math.floor(Y), a = X - i, b = Y - j;
    if (i < 0 || j < 0 || i >= w - 1 || j >= h - 1) continue;
    const p = 4 * (j * w + i), q = p + 4 * w;
    for (let c = 0; c < 3; c++) out[4 * (y * W + x) + c] = (1 - b) * ((1 - a) * rgba[p + c] + a * rgba[p + 4 + c]) + b * ((1 - a) * rgba[q + c] + a * rgba[q + 4 + c]);
  }
  const res = countPlate(out, W, W, {x: W / 2, y: W / 2, r: RADIUS}, which, model);
  return {dish, found: !!seen, which: res.which, other: res.other, spots: res.spots.map(c => ({x: x0 + c.x / k, y: y0 + c.y / k, r: 1.25 * c.r / k, p: c.p}))};
}

export {countColonies};
