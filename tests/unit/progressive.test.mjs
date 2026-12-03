import test from 'node:test';
import assert from 'node:assert/strict';
import {progressiveAlign, MSA_MAX_SEQS, MSA_MAX_LEN} from '../../src/lib/progressive.js';
import {pairAlign} from '../../src/lib/pairwise.js';

/* S185: een kleine progressieve meervoudige uitlijning (afstanden uit paarsgewijze NW, UPGMA-gidsboom,
   profiel tegen profiel met affiene gaten). Verwachtingen met de hand opgesteld uit een gemeenschappelijke voorouder. */
const BASE = 'MKTAYIAKQRQISFVKSHFSRQLEERLGLIEVQ';
const FIVE = [
  {name: 'orig', seq: BASE},
  {name: 'subst', seq: BASE.replace('AYIAK', 'AYLAK')},
  {name: 'del3', seq: BASE.slice(0, 12) + BASE.slice(15)},          /* 'SFV' -> drie letters weg (ISFVK -> IK) */
  {name: 'ins3', seq: BASE.slice(0, 20) + 'GGG' + BASE.slice(20)},  /* GGG na SFVKSHFSRQ… */
  {name: 'kort', seq: BASE.slice(0, 28)}
];
const ungap = s => s.replace(/-/g, '');
/* de kolommen zonder de insertie van rij k (daar hebben alle andere rijen vanzelf een gat) */
const without = (rows, k, s) => s.split('').filter((c, i) => !(rows[k][i] !== '-' && rows.every((r, q) => q === k || r[i] === '-'))).join('');

test('vijf korte eiwitten: elke rij is zijn invoer met gaten, allemaal even lang, in de volgorde van de invoer', () => {
  const r = progressiveAlign(FIVE);
  assert.deepEqual(r.names, FIVE.map(x => x.name));
  r.seqs.forEach((s, i) => assert.equal(ungap(s), FIVE[i].seq));
  assert.equal(new Set(r.seqs.map(s => s.length)).size, 1);
});

test('vijf korte eiwitten: geconserveerde stukken staan in dezelfde kolommen, gaten als één blok', () => {
  const r = progressiveAlign(FIVE);
  /* 'MKTAY' begint in alle vijf in kolom 0 */
  r.seqs.forEach(s => assert.equal(s.slice(0, 5), 'MKTAY'));
  /* 'LEERLG' zit in alle rijen behalve 'kort' en staat overal in dezelfde kolom */
  const col = r.seqs[0].indexOf('LEERLG');
  r.seqs.filter((s, i) => FIVE[i].name !== 'kort').forEach(s => assert.equal(s.indexOf('LEERLG'), col));
  /* de deletie is één gat van drie, de insertie geeft drie kolommen met een gat in de andere rijen */
  assert.equal(without(r.seqs, 3, r.seqs[2]), 'MKTAYIAKQRQI---KSHFSRQLEERLGLIEVQ');
  const ins = r.seqs[3].indexOf('GGG');
  r.seqs.forEach((s, i) => { if (i !== 3) assert.equal(s.slice(ins, ins + 3), '---'); });
  /* 'kort' houdt zijn ontbrekende staart als gaten aan het eind */
  assert.equal(without(r.seqs, 3, r.seqs[4]), BASE.slice(0, 28) + '-----');
});

test('DNA: vijf korte reeksen met een SNP, een deletie en een insertie', () => {
  const b = 'ATGGCTAGCTAGGATCCGATCGATCGTAGCTAGCTAACG';
  const S = [b, b.replace('GGATCC', 'GGTTCC'), b.slice(0, 18) + b.slice(22), b.slice(0, 25) + 'TTT' + b.slice(25), b];
  const r = progressiveAlign(S.map((seq, i) => ({name: 's' + i, seq})));
  r.seqs.forEach((s, i) => assert.equal(ungap(s), S[i]));
  assert.equal(r.matrix, 'DNA');
  assert.equal(r.seqs[0], r.seqs[4]);   /* twee gelijke reeksen krijgen dezelfde rij */
  assert.match(without(r.seqs, 3, r.seqs[2]), /^[^-]+----[^-]+$/);
});

test('twee reeksen: hetzelfde als de paarsgewijze globale uitlijning', () => {
  const a = 'HEAGAWGHEE', b = 'PAWHEAE', o = {matrix: 'BLOSUM50', open: 8, ext: 8};
  const r = progressiveAlign([{name: 'a', seq: a}, {name: 'b', seq: b}], o), p = pairAlign(a, b, {mode: 'global', ...o});
  assert.deepEqual(r.seqs, [p.a, p.b]);
});

test('de gidsboom noemt elke reeks; één reeks blijft zichzelf', () => {
  const r = progressiveAlign(FIVE);
  FIVE.forEach(x => assert.ok(r.tree.includes(x.name), x.name));
  assert.ok(r.tree.endsWith(';'));
  assert.deepEqual(progressiveAlign([{name: 'x', seq: 'ACGT'}]).seqs, ['ACGT']);
});

test('grenzen: te veel of te lange reeksen geven een melding in plaats van een uitlijning', () => {
  const many = Array.from({length: MSA_MAX_SEQS + 1}, (_, i) => ({name: 'n' + i, seq: 'ACGT'}));
  assert.ok(progressiveAlign(many).err);
  assert.ok(progressiveAlign([{name: 'a', seq: 'A'.repeat(MSA_MAX_LEN + 1)}, {name: 'b', seq: 'ACGT'}]).err);
  assert.ok(progressiveAlign([]).err);
  assert.ok(progressiveAlign([{name: 'a', seq: ''}, {name: 'b', seq: 'ACGT'}]).err);
  /* de som over alle paren van lengte × lengte telt ook: twintig reeksen van 1500 letters zijn te veel werk (tientallen seconden) */
  assert.ok(progressiveAlign(Array.from({length: 20}, (_, i) => ({name: 'n' + i, seq: 'ACDEFGHIKL'.repeat(150)}))).err);
  assert.ok(!progressiveAlign(Array.from({length: 10}, (_, i) => ({name: 'n' + i, seq: 'ACDEFGHIKL'.repeat(50)}))).err);
});
