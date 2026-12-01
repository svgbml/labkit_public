/* Kleine progressieve meervoudige uitlijning (S185, #358 #360), voor een handvol korte reeksen.
   Zoals Clustal W in grote lijnen (Thompson, Higgins & Gibson 1994, Nucleic Acids Res 22:4673):
   1. afstanden: elk paar globaal uitgelijnd met pairAlign() (Needleman-Wunsch met affiene gaten, S184),
      afstand = 1 − identiteit over de uitgelijnde posities;
   2. gidsboom: UPGMA (Sokal & Michener 1958) op die afstanden; Clustal W gebruikt NJ, maar voor de volgorde van
      samenvoegen maakt dat bij een handvol reeksen zelden verschil en UPGMA geeft meteen een wortel;
   3. langs de boom profiel tegen profiel uitlijnen (Gotoh, affiene gaten zoals in pairwise.js): de score van twee
      kolommen is het gemiddelde van de substitutiescore over alle paren letters, een paar met een gat telt 0.
   Geen vervanging voor Clustal Omega (HMM-profielen, iteratie, duizenden reeksen); daarom de grenzen hieronder.
   Zuivere code, zonder pagina. */
import {pairAlign, pwScorer} from './pairwise.js';

/* MSA_MAX_CELLS: de som over alle paren van lengte × lengte (de paarsgewijze afstanden zijn het meeste werk);
   3e7 is ~1,5 s in de worker. Gemeten: 10 reeksen van 500 letters 0,7 s, 20 van 2000 letters 40 s. */
export const MSA_MAX_SEQS = 20, MSA_MAX_LEN = 2000, MSA_MAX_CELLS = 3e7;
const clean = s => String(s || '').toUpperCase().replace(/[^A-Z*]/g, '');

/* zoals bij de paarsgewijze uitlijning: DNA als ≥ 90% A/C/G/T/U/N, anders BLOSUM62 */
export function msaMatrix(seqs) {
  const s = seqs.join(''), nt = (s.match(/[ACGTUN]/g) || []).length;
  return s && nt >= 0.9 * s.length ? 'DNA' : 'BLOSUM62';
}

/* UPGMA op een afstandsmatrix; knopen {i} (een reeks) of {l, r, h}, h = hoogte; geeft de wortel */
function upgma(D) {
  let cl = D.map((_, i) => ({id: i, size: 1, node: {i, h: 0}}));
  const d = new Map(), key = (a, b) => (a < b ? a + ',' + b : b + ',' + a);
  D.forEach((r, i) => r.forEach((v, j) => { if (i < j) d.set(key(i, j), v); }));
  let next = D.length;
  while (cl.length > 1) {
    let best = null;
    for (let x = 0; x < cl.length; x++) for (let y = x + 1; y < cl.length; y++) {
      const v = d.get(key(cl[x].id, cl[y].id));
      if (!best || v < best.v) best = {x, y, v};
    }
    const A = cl[best.x], B = cl[best.y], id = next++;
    const node = {l: A.node, r: B.node, h: best.v / 2};
    for (const C of cl) if (C !== A && C !== B)
      d.set(key(id, C.id), (d.get(key(A.id, C.id)) * A.size + d.get(key(B.id, C.id)) * B.size) / (A.size + B.size));
    cl = cl.filter(C => C !== A && C !== B).concat({id, size: A.size + B.size, node});
  }
  return cl[0].node;
}
const nwName = s => s.replace(/[\s(),:;]/g, '_');
const newick = (n, names, up) => (n.i != null ? nwName(names[n.i]) : '(' + newick(n.l, names, n.h) + ',' + newick(n.r, names, n.h) + ')')
  + (up != null ? ':' + Math.max(0, up - n.h).toFixed(4) : '');

/* twee profielen (lijsten even lange rijen met -) globaal uitlijnen; geeft de samengevoegde rijen (eerst A, dan B) */
function alignProfiles(A, B, sub, go, ge) {
  const n = A[0].length, m = B[0].length, NEG = -Infinity, W = m + 1;
  const counts = P => {
    const out = [];
    for (let c = 0; c < P[0].length; c++) { const k = {}; for (const r of P) if (r[c] !== '-') k[r[c]] = (k[r[c]] || 0) + 1; out.push(Object.entries(k)); }
    return out;
  };
  const cA = counts(A), cB = counts(B), np = A.length * B.length;
  const col = (i, j) => { let s = 0; for (const [x, p] of cA[i]) for (const [y, q] of cB[j]) s += p * q * sub(x, y); return s / np; };
  /* wijzers: 1 = M (kolom tegen kolom), 2 = X (kolom van A tegen gaten), 3 = Y (gaten tegen kolom van B) */
  const pM = new Uint8Array((n + 1) * W), pX = new Uint8Array((n + 1) * W), pY = new Uint8Array((n + 1) * W);
  let M0 = new Float64Array(W).fill(NEG), X0 = new Float64Array(W).fill(NEG), Y0 = new Float64Array(W).fill(NEG);
  M0[0] = 0;
  for (let j = 1; j <= m; j++) { Y0[j] = -(go + (j - 1) * ge); pY[j] = j > 1 ? 3 : 1; }
  const pick = (v1, v2, v3) => (v1 >= v2 && v1 >= v3 ? 1 : v2 >= v3 ? 2 : 3);
  for (let i = 1; i <= n; i++) {
    const M1 = new Float64Array(W).fill(NEG), X1 = new Float64Array(W).fill(NEG), Y1 = new Float64Array(W).fill(NEG), r = i * W;
    X1[0] = -(go + (i - 1) * ge); pX[r] = i > 1 ? 2 : 1;
    for (let j = 1; j <= m; j++) {
      const t = pick(M0[j - 1], X0[j - 1], Y0[j - 1]), pv = t === 1 ? M0[j - 1] : t === 2 ? X0[j - 1] : Y0[j - 1];
      M1[j] = pv + col(i - 1, j - 1); pM[r + j] = t;
      const xo = Math.max(M0[j], Y0[j]) - go, xe = X0[j] - ge;
      if (xe >= xo) { X1[j] = xe; pX[r + j] = 2; } else { X1[j] = xo; pX[r + j] = M0[j] >= Y0[j] ? 1 : 3; }
      const yo = Math.max(M1[j - 1], X1[j - 1]) - go, ye = Y1[j - 1] - ge;
      if (ye >= yo) { Y1[j] = ye; pY[r + j] = 3; } else { Y1[j] = yo; pY[r + j] = M1[j - 1] >= X1[j - 1] ? 1 : 2; }
    }
    M0 = M1; X0 = X1; Y0 = Y1;
  }
  let st = pick(M0[m], X0[m], Y0[m]), i = n, j = m;
  const ops = [];
  while (i > 0 || j > 0) {
    const c = i * W + j;
    if (st === 1) { ops.push(1); st = pM[c]; i--; j--; }
    else if (st === 2) { ops.push(2); st = pX[c]; i--; }
    else { ops.push(3); st = pY[c]; j--; }
  }
  ops.reverse();
  const outA = A.map(() => []), outB = B.map(() => []);
  let a = 0, b = 0;
  for (const o of ops) {
    A.forEach((row, k) => outA[k].push(o === 3 ? '-' : row[a]));
    B.forEach((row, k) => outB[k].push(o === 2 ? '-' : row[b]));
    if (o !== 3) a++;
    if (o !== 2) b++;
  }
  return outA.concat(outB).map(r => r.join(''));
}

/* items: [{name, seq}]; o: {matrix: 'auto' | 'DNA' | 'BLOSUM62' | …, open, ext}
   → {names, seqs (in de volgorde van de invoer), tree (Newick), matrix} of {err} */
export function progressiveAlign(items, o = {}) {
  const L = (items || []).map(x => ({name: String(x.name || ''), seq: clean(x.seq)}));
  if (!L.length) return {err: 'Geef minstens één reeks.'};
  if (L.length > MSA_MAX_SEQS) return {err: 'Te veel reeksen voor de eigen motor: gebruik Clustal Omega bij EBI.'};
  if (L.some(x => !x.seq)) return {err: 'Een reeks heeft geen letters.'};
  if (L.some(x => x.seq.length > MSA_MAX_LEN)) return {err: 'Een reeks is te lang voor de eigen motor: gebruik Clustal Omega bij EBI.'};
  let cells = 0;
  for (let i = 0; i < L.length; i++) for (let j = i + 1; j < L.length; j++) cells += L[i].seq.length * L[j].seq.length;
  if (cells > MSA_MAX_CELLS) return {err: 'Te veel of te lange reeksen samen voor de eigen motor: gebruik Clustal Omega bij EBI.'};
  const names = L.map(x => x.name), S = L.map(x => x.seq);
  const matrix = !o.matrix || o.matrix === 'auto' ? msaMatrix(S) : o.matrix;
  const go = o.open != null ? +o.open : 10, ge = o.ext != null ? +o.ext : 0.5, opt = {mode: 'global', matrix, open: go, ext: ge};
  if (S.length === 1) return {names, seqs: S.slice(), tree: nwName(names[0]) + ';', matrix};
  /* 1. afstanden */
  const D = S.map(() => new Array(S.length).fill(0));
  for (let i = 0; i < S.length; i++) for (let j = i + 1; j < S.length; j++) {
    const p = pairAlign(S[i], S[j], opt), al = p.len - p.gaps;
    D[i][j] = D[j][i] = al > 0 ? 1 - p.same / al : 1;
  }
  /* 2. gidsboom, 3. langs de boom samenvoegen; twee losse reeksen = precies de paarsgewijze uitlijning */
  const root = upgma(D), sub = pwScorer(matrix);
  const walk = n => {
    if (n.i != null) return {idx: [n.i], rows: [S[n.i]]};
    const a = walk(n.l), b = walk(n.r);
    const rows = a.rows.length === 1 && b.rows.length === 1
      ? (p => [p.a, p.b])(pairAlign(a.rows[0], b.rows[0], opt))
      : alignProfiles(a.rows, b.rows, sub, go, ge);
    return {idx: a.idx.concat(b.idx), rows};
  };
  const w = walk(root), seqs = new Array(S.length);
  w.idx.forEach((k, r) => { seqs[k] = w.rows[r]; });
  return {names, seqs, tree: newick(root, names) + ';', matrix};
}
