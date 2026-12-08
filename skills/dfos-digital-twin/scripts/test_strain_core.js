// node:test gate of assets/strain_core.js on synthetic segments, no project data needed.
//   node --test scripts/test_strain_core.js
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const SC = require(path.join(__dirname, '..', 'assets', 'strain_core.js'));

// one cable S1, bottom leg along a row at X 1.0 from Y 0.5 to 9.5, a turn, the top leg back, and a workbook cable W1
const seg = (v, c, src, seq, a, b, s0, s1, X0, Y0, Z0, X1, Y1, Z1, run) => ({ v, c, src, seq, a, b, s0, s1, X0, Y0, Z0, X1, Y1, Z1, run });
const SCOORDS = [
  seg('design', 'S1', 'odisi', 1, 'A1B', 'A9B', 1.0, 10.0, 1.0, 0.5, 0, 1.0, 9.5, 0, 'along row'),
  seg('design', 'S1', 'odisi', 2, 'A9B', 'A9T', 10.0, 10.2, 1.0, 9.5, 0, 1.0, 9.5, 0.125, 'turn'),
  seg('design', 'S1', 'odisi', 3, 'A9T', 'A1T', 10.2, 19.2, 1.0, 9.5, 0.125, 1.0, 0.5, 0.125, 'along row'),
  seg('adjusted', 'S1', 'odisi', 1, 'A1B', 'A9B', 1.0, 10.0, 1.0, 0.5, 0, 1.0, 9.5, 0, 'along row'),
  seg('adjusted', 'S1', 'odisi', 2, 'A9B', 'A9T', 10.0, 10.2, 1.0, 9.5, 0, 1.0, 9.54, 0.125, 'turn'),
  seg('adjusted', 'S1', 'odisi', 3, 'A9T', 'A1T', 10.2, 19.2, 1.0, 9.54, 0.125, 1.0, 0.54, 0.125, 'along row'),
  seg('design', 'W1', 'workbook', 1, 'B1B', 'B9B', 1.0, 10.0, 2.0, 0.5, 0, 2.0, 9.5, 0, 'along row'),
];
const near = (a, b, tol) => Math.abs(a - b) <= tol;

test('mapPath places a sensor length linearly on its segment, turns included, first segment wins at a shared end', () => {
  const m = SC.mapPath(SC.pathSegments(SCOORDS, 'S1', 'design'), Float64Array.from([5.5, 10.0, 10.1, 14.7, 25]));
  assert.ok(near(m.Y[0], 5.0, 1e-9) && near(m.Z[0], 0, 1e-12));
  assert.equal(m.seg[1], 0);
  assert.ok(near(m.Z[2], 0.0625, 1e-9));
  assert.ok(near(m.Y[3], 5.0, 1e-9) && near(m.Z[3], 0.125, 1e-12));
  assert.ok(Number.isNaN(m.X[4]) && m.seg[4] === -1);
});

test('the adjusted version moves only the top leg, a point load and a no-load gage at one sensor length agree', () => {
  const d = SC.mapPath(SC.pathSegments(SCOORDS, 'S1', 'design'), Float64Array.from([5.5, 14.7]));
  const a = SC.mapPath(SC.pathSegments(SCOORDS, 'S1', 'adjusted'), Float64Array.from([5.5, 14.7]));
  assert.ok(near(a.Y[0], d.Y[0], 1e-6) && near(a.Y[1] - d.Y[1], 0.04, 1e-5));   // positions are float32
  const pl = SC.gageX({ x0: 0.08, dx: 0.0026, n: 8000 }), nl = SC.gageX({ x0: 0.08, dx: 0.0026, n: 8000 });
  const m1 = SC.mapPath(SC.pathSegments(SCOORDS, 'S1', 'adjusted'), Float64Array.from([pl[4000]]));
  const m2 = SC.mapPath(SC.pathSegments(SCOORDS, 'S1', 'adjusted'), Float64Array.from([nl[4000]]));
  assert.deepEqual([m1.X[0], m1.Y[0], m1.Z[0]], [m2.X[0], m2.Y[0], m2.Z[0]]);
});

test('workbook routes stay unplaced unless the cable is lifted', () => {
  assert.equal(SC.pathSegments(SCOORDS, 'W1', 'design').length, 0);
  assert.equal(SC.pathSegments(SCOORDS, 'W1', 'design', ['W1']).length, 1);
});

test('crossings find the passes under a plate on the design path', () => {
  const c = SC.crossings(SC.pathSegments(SCOORDS, 'S1', 'design'), 1.0, 4.0, 0.3);
  assert.equal(c.length, 2);
  assert.deepEqual(c.map(k => k.layer).sort(), ['B', 'T']);
  assert.ok(near(c.find(k => k.layer === 'B').s, 4.5, 1e-9) && near(c.find(k => k.layer === 'T').s, 15.7, 1e-9));
});

test('burstArrays, flagNames, peakIn and momentColor', () => {
  const n = 4, ns = 2, buf = new ArrayBuffer(8 * n + 4 * n * ns + n);
  new Float32Array(buf, 0, n).set([1, 2, 3, 4]); new Float32Array(buf, 4 * n, n).set([1.5, NaN, 3.5, 4.5]);
  new Float32Array(buf, 8 * n, n * ns).set([9, 9, 9, 9, 7, 7, 7, 7]); new Uint8Array(buf, 8 * n + 4 * n * ns, n).set([0, 8, 1, 2]);
  const A = SC.burstArrays(buf, n, ns);
  assert.equal(A.raw[3], 4); assert.ok(Number.isNaN(A.clean[1])); assert.equal(A.scan(1)[2], 7); assert.equal(A.flags[3], 2);
  assert.deepEqual(SC.flagNames(1 | 2 | 16), ['filled', 'replaced', 'unplaced']);
  assert.equal(SC.peakIn(Float64Array.from([0, 1, 2]), Float32Array.from([3, NaN, 5]), 0, 2, 1).value, 5);
  assert.deepEqual(SC.momentColor(13, 12.12, 12.12), [0.42, 0.05, 0.55]);
  assert.deepEqual(SC.momentColor(NaN, 1, 1), [0.09, 0.09, 0.1]);
});
