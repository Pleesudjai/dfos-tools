/* strain_core.js, the pure browser core of a DFOS strain viewer (dfos-digital-twin skill, from a field slab
 * project, 2026-09-17).
 *
 * Draw strain along the traveling path of each fiber, gage by gage, never interpolated over the slab. Records arrive as
 * base64 Float32 arrays (JSON) or as burst binaries (raw median f32 n, clean f32 n, scans f32 ns x n, flags u8 n), fetched
 * over http, never inlined. Each gage is placed through the segment table rows of its cable and position version, the
 * same linear map as the DuckDB macro sensor_point, so a point load and a no-load reading of one cable at one sensor
 * length land on one X, Y, Z. No DOM and no three.js here, node:test runs it (scripts/test_strain_core.js).
 *
 * Inline it into the page, or load it with a script tag. Syntax check it with node --check after every edit.
 */
(function (root) {
  'use strict';

  function decodeF32(b64) {
    const bin = typeof atob === 'function' ? atob(b64) : Buffer.from(b64, 'base64').toString('binary');
    const u8 = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
    return new Float32Array(u8.buffer);
  }

  // Sensor length of every gage. The uniform axis x0 + i dx, unless the file kept its own x-axis because
  // it departs from uniform by more than one gage pitch.
  function gageX(f) {
    if (f.x) return Float64Array.from(decodeF32(f.x));
    const x = new Float64Array(f.n);
    for (let i = 0; i < f.n; i++) x[i] = f.x0 + i * f.dx;
    return x;
  }

  // The placed segments of one cable in one version, in seq order. Workbook routes are left out, their
  // sensor lengths are typed in the workbook and serve the route review only (OI-33). The one exception is a
  // cable in `lifted`, the 55 m cable of P after the E1 turn check of F13 (specs/dfos-raw-and-clean.md).
  function pathSegments(scoords, cable, version, lifted) {
    const lift = Array.isArray(lifted) && lifted.includes(cable);
    return scoords.filter(r => r.c === cable && r.v === version && (r.src !== 'workbook' || lift))
      .sort((a, b) => a.seq - b.seq);
  }

  function decodeU8(b64) {
    const bin = typeof atob === 'function' ? atob(b64) : Buffer.from(b64, 'base64').toString('binary');
    const u8 = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
    return u8;
  }

  // One burst file of 04_Tools/build_noload_paths.py, little endian, raw median f32 n, clean median f32 n,
  // scans f32 (ns x n), flags u8 n. Returns views, nothing is copied.
  function burstArrays(buffer, n, ns) {
    const need = 8 * n + 4 * n * ns + n;
    if (buffer.byteLength !== need) throw new Error('burst file holds ' + buffer.byteLength + ' bytes, ' + need + ' expected');
    return {
      raw: new Float32Array(buffer, 0, n),
      clean: new Float32Array(buffer, 4 * n, n),
      scan: k => new Float32Array(buffer, 8 * n + 4 * n * k, n),
      flags: new Uint8Array(buffer, 8 * n + 4 * n * ns, n),
    };
  }

  // The flag bits of 04_Tools/dfos_clean.py
  const FLAG_BITS = [[1, 'filled'], [2, 'replaced'], [4, 'edge'], [8, 'no clean value'], [16, 'unplaced']];
  function flagNames(bits) { return FLAG_BITS.filter(([b]) => bits & b).map(([, n]) => n); }

  // The largest (sign +1) or smallest (sign -1) finite value with lo <= x <= hi, its index, or null
  function peakIn(xs, v, lo, hi, sign) {
    let best = -1;
    for (let i = lowerBound(xs, lo); i < xs.length && xs[i] <= hi; i++) {
      if (!Number.isFinite(v[i])) continue;
      if (best < 0 || sign * v[i] > sign * v[best]) best = i;
    }
    return best < 0 ? null : { i: best, x: xs[best], value: v[best] };
  }

  // Moment color. Below the cracking moment the diverging strain scale at +-Mcr, at or beyond it a break to a
  // solid purple for sagging and a solid teal for hogging, so the cracked zone reads at a glance. NaN, beyond
  // the stored moment-curvature curve, is black.
  function momentColor(M, McrPos, McrNeg) {
    if (!Number.isFinite(M)) return [0.09, 0.09, 0.1];
    if (M >= McrPos) return [0.42, 0.05, 0.55];
    if (M <= -McrNeg) return [0.0, 0.42, 0.4];
    return strainColor(M, M >= 0 ? McrPos : McrNeg);
  }

  function lowerBound(xs, v) {
    let lo = 0, hi = xs.length;
    while (lo < hi) { const m = (lo + hi) >> 1; if (xs[m] < v) lo = m + 1; else hi = m; }
    return lo;
  }

  // Each gage whose sensor length lies on a segment takes the linear position on it, the rule of the
  // macro sensor_point, and the first segment in seq order wins at a shared end. Gages off every segment
  // keep NaN and seg = -1. Turn segments are placed too, the caller decides whether to draw them.
  function mapPath(segs, xs) {
    const n = xs.length;
    const X = new Float32Array(n).fill(NaN), Y = new Float32Array(n).fill(NaN), Z = new Float32Array(n).fill(NaN);
    const seg = new Int16Array(n).fill(-1);
    segs.forEach((r, k) => {
      const lo = Math.min(r.s0, r.s1), hi = Math.max(r.s0, r.s1);
      for (let i = lowerBound(xs, lo); i < n && xs[i] <= hi; i++) {
        if (seg[i] !== -1) continue;
        const t = r.s1 > r.s0 ? (xs[i] - r.s0) / (r.s1 - r.s0) : 0;
        X[i] = r.X0 + (r.X1 - r.X0) * t;
        Y[i] = r.Y0 + (r.Y1 - r.Y0) * t;
        Z[i] = r.Z0 + (r.Z1 - r.Z0) * t;
        seg[i] = k;
      }
    });
    return { X, Y, Z, seg };
  }

  // The foot of the perpendicular from a plan point onto the line of one segment. t runs 0 to 1 along the
  // segment and is NOT clamped, so a caller can tell a point beyond the segment end. null for a turn.
  function footOnSegment(r, X, Y) {
    const dx = r.X1 - r.X0, dy = r.Y1 - r.Y0, L2 = dx * dx + dy * dy;
    if (L2 < 1e-12) return null;
    const t = ((X - r.X0) * dx + (Y - r.Y0) * dy) / L2;
    const d = Math.hypot(X - (r.X0 + dx * t), Y - (r.Y0 + dy * t));
    return { t, d, s: r.s0 + (r.s1 - r.s0) * t };
  }

  // The passes of one version that run within `near` m of a point in plan, one per segment, with the
  // sensor length at the foot of the perpendicular. Turns are left out, they have no plan length.
  function crossings(segs, X, Y, near) {
    const out = [];
    segs.forEach((r, k) => {
      if (r.run === 'turn') return;
      const f = footOnSegment(r, X, Y);
      if (!f || f.t < -1e-9 || f.t > 1 + 1e-9 || f.d > near) return;
      out.push({ k, seq: r.seq, a: r.a, b: r.b, run: r.run, layer: r.Z0 < 0.01 && r.Z1 < 0.01 ? 'B' : 'T',
                 s: f.s, d: f.d, assumed: !!r.as });
    });
    return out;
  }

  // Diverging color, compression blue and tension red, clamped at +-clamp. The middle is a mid grey, so
  // a gage near zero stays visible on the white page.
  const STOPS = [[-1, [33, 102, 172]], [-0.5, [103, 169, 207]], [0, [190, 190, 190]], [0.5, [239, 138, 98]], [1, [178, 24, 43]]];
  function strainColor(v, clamp) {
    const u = Math.max(-1, Math.min(1, v / clamp));
    for (let i = 1; i < STOPS.length; i++) {
      if (u <= STOPS[i][0]) {
        const [u0, c0] = STOPS[i - 1], [u1, c1] = STOPS[i], w = (u - u0) / (u1 - u0);
        return [0, 1, 2].map(j => (c0[j] + (c1[j] - c0[j]) * w) / 255);
      }
    }
    return STOPS[STOPS.length - 1][1].map(c => c / 255);
  }

  const StrainCore = { decodeF32, decodeU8, gageX, pathSegments, mapPath, footOnSegment, crossings, strainColor,
                       burstArrays, flagNames, peakIn, momentColor };
  if (typeof module !== 'undefined' && module.exports) module.exports = StrainCore;
  else root.StrainCore = StrainCore;
})(typeof window !== 'undefined' ? window : this);
