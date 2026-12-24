// Rechenkern: Silhouetten, Volumenschnitt, Konturen, Export. Kein DOM. Einheit: Millimeter.
const Core = (() => {
  const med = a => { a = Float64Array.from(a).sort(); return a.length ? a[a.length >> 1] : 0; };
  const tick = () => new Promise(r => setTimeout(r));

  // --- Masken -------------------------------------------------------------
  // Unterschied zwischen Foto und leerem Hintergrund, 0..441 je Pixel
  function diff(img, bg, w, h, noShadow) {
    // Helligkeitsschwankung der Automatik am Bildrand ausgleichen
    const g = [1, 1, 1], m = Math.max(2, Math.round(w * .06));
    for (let c = 0; c < 3; c++) {
      const r = [];
      for (let y = 0; y < h * .6; y += 3) for (let k = 0; k < m; k += 2) for (const x of [k, w - 1 - k]) {
        const i = (y * w + x) * 4 + c; if (bg[i] > 12 && bg[i] < 245) r.push(img[i] / bg[i]);
      }
      if (r.length > 20) g[c] = Math.min(1.6, Math.max(.6, med(r)));
    }
    const d = new Float32Array(w * h);
    for (let i = 0, p = 0; i < d.length; i++, p += 4) {
      const a = img[p] / g[0], b = img[p + 1] / g[1], c = img[p + 2] / g[2], A = bg[p], B = bg[p + 1], C = bg[p + 2];
      let v = Math.hypot(a - A, b - B, c - C);
      if (noShadow) { // gleiche Farbe, nur etwas dunkler = Schatten
        const k = (a * A + b * B + c * C) / (A * A + B * B + C * C + 1);
        if (k > .55 && k < 1.02) v = Math.min(v, 2.2 * Math.hypot(a - k * A, b - k * B, c - k * C));
      }
      d[i] = v;
    }
    return blur(d, w, h);
  }
  function blur(s, w, h) { // 3x3
    const t = new Float32Array(s.length), o = new Float32Array(s.length);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const i = y * w + x; t[i] = (s[i - (x > 0)] + 2 * s[i] + s[i + (x < w - 1)]) / 4;
    }
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const i = y * w + x; o[i] = (t[y > 0 ? i - w : i] + 2 * t[i] + t[y < h - 1 ? i + w : i]) / 4;
    }
    return o;
  }
  function label(m, w, h, val) {
    const L = new Int32Array(w * h), size = [0], edge = [false], st = new Int32Array(w * h); let n = 0;
    for (let s = 0; s < m.length; s++) if (m[s] === val && !L[s]) {
      let k = 0, c = 0, e = false; st[k++] = s; L[s] = ++n;
      while (k) {
        const i = st[--k], x = i % w, y = (i / w) | 0; c++;
        if (!x || !y || x === w - 1 || y === h - 1) e = true;
        if (x && m[i - 1] === val && !L[i - 1]) L[st[k++] = i - 1] = n;
        if (x < w - 1 && m[i + 1] === val && !L[i + 1]) L[st[k++] = i + 1] = n;
        if (y && m[i - w] === val && !L[i - w]) L[st[k++] = i - w] = n;
        if (y < h - 1 && m[i + w] === val && !L[i + w]) L[st[k++] = i + w] = n;
      }
      size.push(c); edge.push(e);
    }
    return { L, size, edge, n };
  }
  // Schwelle, größtes Teil behalten, kleine Löcher schließen
  function mask(d, w, h, thr, floor = h, holeMin = .004) {
    const m = new Uint8Array(w * h), H = Math.min(h, Math.round(floor));
    for (let i = 0; i < H * w; i++) m[i] = d[i] > thr ? 1 : 0;
    const a = label(m, w, h, 1); let best = 0;
    for (let k = 1; k <= a.n; k++) if (!best || a.size[k] > a.size[best]) best = k;
    if (!best || a.size[best] < w * h * .001) return null;
    for (let i = 0; i < m.length; i++) m[i] = a.L[i] === best ? 1 : 0;
    const b = label(m, w, h, 0), lim = Math.max(12, a.size[best] * holeMin);
    for (let i = 0; i < m.length; i++) if (!m[i] && !b.edge[b.L[i]] && b.size[b.L[i]] < lim) m[i] = 1;
    return m;
  }
  function bbox(m, w, h) {
    let x0 = w, x1 = -1, y0 = h, y1 = -1;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (m[y * w + x]) {
      if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; y1 = y;
    }
    return { x0, x1: x1 + 1, y0, y1: y1 + 1 };
  }
  // vorzeichenbehafteter Abstand zur Silhouette (innen positiv), 3-4-Chamfer
  function sdf(m, w, h) {
    const run = v => {
      const d = new Float32Array(w * h).fill(1e4), a = 1, b = 1.3507;
      for (let i = 0; i < d.length; i++) if (m[i] === v) d[i] = 0;
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
        const i = y * w + x; let q = d[i];
        if (x) q = Math.min(q, d[i - 1] + a);
        if (y) { q = Math.min(q, d[i - w] + a); if (x) q = Math.min(q, d[i - w - 1] + b); if (x < w - 1) q = Math.min(q, d[i - w + 1] + b); }
        d[i] = q;
      }
      for (let y = h - 1; y >= 0; y--) for (let x = w - 1; x >= 0; x--) {
        const i = y * w + x; let q = d[i];
        if (x < w - 1) q = Math.min(q, d[i + 1] + a);
        if (y < h - 1) { q = Math.min(q, d[i + w] + a); if (x < w - 1) q = Math.min(q, d[i + w + 1] + b); if (x) q = Math.min(q, d[i + w - 1] + b); }
        d[i] = q;
      }
      return d;
    };
    const i0 = run(0), o0 = run(1), s = new Float32Array(w * h);
    for (let i = 0; i < s.length; i++) s[i] = m[i] ? i0[i] - .5 : .5 - o0[i];
    return blur(s, w, h);
  }

  // --- Drehscan -----------------------------------------------------------
  // Drehachse: Über eine volle Drehung liegt die Hüllkurve symmetrisch zur Achse
  function axis(masks, w, h) {
    let a = w, b = 0; for (const m of masks) { const q = bbox(m, w, h); a = Math.min(a, q.x0); b = Math.max(b, q.x1); }
    return { u: (a + b) / 2, half: (b - a) / 2 };
  }
  // views: [{s: sdf, a: Winkel}] Kamera waagerecht, Abstand D zur Achse, Höhe c über dem Tisch
  async function carve(o, N, onProg) {
    const { views, w, h, u0, half, D, H, f, vb, vh } = o;
    const phi = Math.atan(half / f), R = D * Math.sin(phi) * 1.06, c = (vb - vh) * o.Db / f;
    const st = Math.max(2 * R, H) / N, nx = Math.ceil(2 * R / st) + 5, ny = Math.ceil(H / st) + 5, nz = nx;
    const F = new Float32Array(nx * ny * nz), ox = -(nx - 1) / 2 * st, oy = -2 * st;
    const cs = views.map(v => [Math.cos(v.a), Math.sin(v.a), v.s]);
    for (let k = 0; k < nz; k++) {
      const z = ox + k * st;
      for (let i = 0; i < nx; i++) {
        const x = ox + i * st, bx = i < 1 || k < 1 || i > nx - 2 || k > nz - 2;
        const wall = o.box ? Math.min(o.box[1] - Math.abs(x - o.box[0]), o.box[3] - Math.abs(z - o.box[2])) : 1e9;
        const pre = cs.map(([C, S, s]) => { const q = D - (z * C - x * S); return [u0 + f * (x * C + z * S) / q, f / q, s, q / f]; });
        for (let j = 0; j < ny; j++) {
          const y = oy + j * st; let v = Math.min(y, H - y, wall); // Tisch und gemessene Höhe begrenzen exakt
          if (bx) v = Math.min(v, -st);
          else for (const [u, q, s, mm] of pre) {
            const V = vh - (y - c) * q;
            const xx = Math.min(w - 1.001, Math.max(0, u - .5)), yy = Math.min(h - 1.001, Math.max(0, Math.min(V, vb) - .5));
            const X = xx | 0, Y = yy | 0, p = Y * w + X, a = xx - X, b = yy - Y;
            // Unterkante nicht über die Maske beschneiden: dafür ist y >= 0 zuständig
            const e = ((s[p] * (1 - a) + s[p + 1] * a) * (1 - b) + (s[p + w] * (1 - a) + s[p + w + 1] * a) * b) * mm;
            if (e < v) { v = e; if (v < -3 * st) break; }
          }
          F[(k * ny + j) * nx + i] = v;
        }
      }
      if (onProg && k % 6 === 5) { onProg(k / nz); await tick(); }
    }
    return { F, nx, ny, nz, st, ox, oy };
  }
  // Ausdehnung des Volumens in mm (Schnittkante linear interpoliert)
  function extent(g) {
    const { F, nx, ny, nz, st, ox, oy } = g, lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9], step = [1, nx, nx * ny], org = [ox, oy, ox];
    for (let k = 1; k < nz - 1; k++) for (let j = 1; j < ny - 1; j++) for (let i = 1; i < nx - 1; i++) {
      const p = (k * ny + j) * nx + i, v = F[p]; if (v <= 0) continue; const q = [i, j, k];
      for (let a = 0; a < 3; a++) {
        const m = F[p - step[a]], n = F[p + step[a]], P = org[a] + q[a] * st;
        if (m <= 0) lo[a] = Math.min(lo[a], P - st * v / (v - m));
        if (n <= 0) hi[a] = Math.max(hi[a], P + st * v / (v - n));
      }
    }
    const e = hi.map((v, i) => v - lo[i]); e.mid = hi.map((v, i) => (v + lo[i]) / 2); return e;
  }
  // Komplettes Modell. dims: H, B (Breite Foto 1), T (Tiefe bei 90°), D (Abstand)
  async function spin(o, onProg) {
    const { masks, w, h, H, B, T, D, N = 110, mirror } = o;
    const n = masks.length, ax = axis(masks, w, h), views = masks.map((m, i) => ({ s: sdf(m, w, h), a: 2 * Math.PI * i / n }));
    const bbs = masks.map(m => bbox(m, w, h)), vb = Math.max(...bbs.map(b => b.y1)), vt = Math.min(...bbs.map(b => b.y0));
    // Halbbreite am Fuß für die Tiefe der vorderen Standkante
    let foot = 0; const fy = Math.round(vb - Math.max(2, (vb - vt) * .04));
    masks.forEach(m => { for (let x = 0; x < w; x++) if (m[fy * w + x]) foot = Math.max(foot, Math.abs(x - ax.u)); });
    let f = (vb - vt) * D / H, g; const base = { views, w, h, u0: ax.u, half: ax.half, D, H, vb, vh: h / 2 };
    const par = f => ({ ...base, f, Db: D * (1 - Math.min(.6, Math.sin(Math.atan(foot / f)))) });
    for (let it = 0; it < 5; it++) { // Brennweite so bestimmen, dass Breite+Tiefe zu den Messwerten passen
      const e = extent(await carve(par(f), 44)); if (!(e[0] > 0)) throw Error('leer');
      const k = (e[0] + e[2]) / (B + T); f *= Math.min(1.5, Math.max(.67, k)); if (Math.abs(k - 1) < .004) break;
      if (onProg) onProg(.03 * it); await tick();
    }
    // Zu lange Brennweite lässt ebene Deckel absacken: dann etwas zurücknehmen
    const top = f; let e0;
    for (let it = 0; it < 8; it++) { e0 = extent(await carve(par(f), 44)); if (e0[1] > .985 * H || f < top * .92) break; f *= .99; await tick(); }
    const box = [e0.mid[0], B / 2, e0.mid[2], T / 2];
    g = await carve({ ...par(f), box }, N, p => onProg && onProg(.15 + .75 * p));
    const e = extent(g); if (!(e[0] > 0)) throw Error('leer');
    const mesh = nets(g), P = mesh.pos, s = [B / e[0], H / e[1], T / e[2]];
    for (let i = 0; i < P.length; i += 3) { P[i] *= s[0] * (mirror ? -1 : 1); P[i + 1] *= s[1]; P[i + 2] *= s[2]; }
    if (mirror) flip(mesh.idx);
    return { ...mesh, raw: { B: e[0], H: e[1], T: e[2] }, f, dims: [B, H, T] };
  }
  const flip = t => { for (let i = 0; i < t.length; i += 3) { const a = t[i]; t[i] = t[i + 1]; t[i + 1] = a; } };

  // Naive Surface Nets, innen > 0
  function nets({ F, nx, ny, nz, st, ox, oy }) {
    const id = new Int32Array(nx * ny * nz).fill(-1), pos = [], idx = [], sy = nx, sz = nx * ny;
    const co = []; for (let c = 0; c < 8; c++) co.push([c & 1, c >> 1 & 1, c >> 2 & 1]);
    const E = []; for (let a = 0; a < 8; a++) for (const b of [1, 2, 4]) if (!(a & b)) E.push([a, a | b]);
    const off = co.map(([a, b, c]) => a + b * sy + c * sz);
    for (let k = 0; k < nz - 1; k++) for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) {
      const p = i + j * sy + k * sz; let bits = 0; for (let c = 0; c < 8; c++) if (F[p + off[c]] > 0) bits |= 1 << c;
      if (!bits || bits === 255) continue;
      let x = 0, y = 0, z = 0, n = 0;
      for (const [a, b] of E) if ((bits >> a & 1) !== (bits >> b & 1)) {
        const u = F[p + off[a]], v = F[p + off[b]], t = u / (u - v), A = co[a], C = co[b];
        x += A[0] + t * (C[0] - A[0]); y += A[1] + t * (C[1] - A[1]); z += A[2] + t * (C[2] - A[2]); n++;
      }
      id[p] = pos.length / 3; pos.push(ox + (i + x / n) * st, oy + (j + y / n) * st, ox + (k + z / n) * st);
    }
    const quad = (a, b, c, d, r) => r ? idx.push(a, c, b, a, d, c) : idx.push(a, b, c, a, c, d);
    for (let k = 1; k < nz - 1; k++) for (let j = 1; j < ny - 1; j++) for (let i = 1; i < nx - 1; i++) {
      const p = i + j * sy + k * sz, a = F[p] > 0;
      if (a !== F[p + 1] > 0) quad(id[p - sy - sz], id[p - sz], id[p], id[p - sy], !a);
      if (a !== F[p + sy] > 0) quad(id[p - 1 - sz], id[p - 1], id[p], id[p - sz], !a);
      if (a !== F[p + sz] > 0) quad(id[p - 1 - sy], id[p - sy], id[p], id[p - 1], !a);
    }
    return { pos: Float32Array.from(pos), idx: Uint32Array.from(idx) };
  }
  function volume({ pos: p, idx: t }) { // mm³, positiv bei korrekt orientierter, geschlossener Fläche
    let v = 0; for (let i = 0; i < t.length; i += 3) {
      const a = t[i] * 3, b = t[i + 1] * 3, c = t[i + 2] * 3;
      v += p[a] * (p[b + 1] * p[c + 2] - p[b + 2] * p[c + 1]) - p[a + 1] * (p[b] * p[c + 2] - p[b + 2] * p[c]) + p[a + 2] * (p[b] * p[c + 1] - p[b + 1] * p[c]);
    } return v / 6;
  }

  // --- Flachteil ----------------------------------------------------------
  function homography(src, dst) { // 4 Punktpaare
    const A = []; src.forEach(([x, y], i) => { const [u, v] = dst[i]; A.push([x, y, 1, 0, 0, 0, -u * x, -u * y, u], [0, 0, 0, x, y, 1, -v * x, -v * y, v]); });
    for (let c = 0; c < 8; c++) {
      let p = c; for (let r = c; r < 8; r++) if (Math.abs(A[r][c]) > Math.abs(A[p][c])) p = r;
      if (Math.abs(A[p][c]) < 1e-9) return null; [A[c], A[p]] = [A[p], A[c]];
      for (let r = 0; r < 8; r++) if (r !== c) { const k = A[r][c] / A[c][c]; for (let q = c; q < 9; q++) A[r][q] -= k * A[c][q]; }
    }
    return [...A.map((r, i) => r[8] / r[i]), 1];
  }
  function rectify(img, w, h, quad, W, H) {
    const M = homography([[0, 0], [W, 0], [W, H], [0, H]], quad); if (!M) return null; const o = new Uint8ClampedArray(W * H * 4);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const X = x + .5, Y = y + .5, d = M[6] * X + M[7] * Y + 1, u = Math.min(w - 1.01, Math.max(0, (M[0] * X + M[1] * Y + M[2]) / d - .5)), v = Math.min(h - 1.01, Math.max(0, (M[3] * X + M[4] * Y + M[5]) / d - .5));
      const i = u | 0, j = v | 0, a = u - i, b = v - j, p = (j * w + i) * 4, q = (y * W + x) * 4;
      for (let c = 0; c < 3; c++) o[q + c] = (img[p + c] * (1 - a) + img[p + 4 + c] * a) * (1 - b) + (img[p + w * 4 + c] * (1 - a) + img[p + w * 4 + 4 + c] * a) * b;
      o[q + 3] = 255;
    } return o;
  }
  // Untergrund als Ebene (Lichtabfall) aus dem Randstreifen schätzen, robust in zwei Runden
  function flatDiff(img, w, h) {
    const m = Math.round(Math.min(w, h) * .035), pts = [];
    for (let y = m; y < h - m; y += 3) for (let x = m; x < w - m; x += 3) if (x < 2 * m || y < 2 * m || x >= w - 2 * m || y >= h - 2 * m) pts.push([x / w - .5, y / h - .5, (y * w + x) * 4]);
    const pl = [0, 1, 2].map(c => {
      let P = [med(pts.map(p => img[p[2] + c])), 0, 0];
      for (let it = 0; it < 3; it++) {
        const e = pts.map(p => Math.abs(img[p[2] + c] - P[0] - P[1] * p[0] - P[2] * p[1])), lim = Math.max(6, 2.5 * med(e));
        const S = [[0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]];
        pts.forEach((p, i) => { if (e[i] > lim) return; const r = [1, p[0], p[1], img[p[2] + c]]; for (let a = 0; a < 3; a++) for (let b = 0; b < 4; b++) S[a][b] += r[a] * r[b]; });
        let ok = true; for (let a = 0; a < 3 && ok; a++) { if (Math.abs(S[a][a]) < 1e-6) { ok = false; break; } for (let r = 0; r < 3; r++) if (r !== a) { const k = S[r][a] / S[a][a]; for (let b = 0; b < 4; b++) S[r][b] -= k * S[a][b]; } }
        if (ok) P = S.map((r, a) => r[3] / r[a]);
      } return P;
    });
    const d = new Float32Array(w * h), e = Math.round(m * .5);
    for (let y = e; y < h - e; y++) for (let x = e; x < w - e; x++) {
      const i = y * w + x; let s = 0; for (let c = 0; c < 3; c++) { const q = img[i * 4 + c] - pl[c][0] - pl[c][1] * (x / w - .5) - pl[c][2] * (y / h - .5); s += q * q; } d[i] = Math.sqrt(s);
    } return blur(d, w, h);
  }
  function otsu(d) {
    const H = new Float64Array(256); let n = 0, sum = 0; for (const v of d) { const b = Math.min(255, v | 0); H[b]++; n++; sum += b; }
    let c = 0, s = 0, best = 0, t = 30; for (let i = 0; i < 255; i++) { c += H[i]; s += i * H[i]; if (!c || c === n) continue; const k = c * (n - c) * (s / c - (sum - s) / (n - c)) ** 2; if (k > best) { best = k; t = i; } }
    return Math.min(140, Math.max(14, t));
  }
  // Marching Squares auf der geglätteten Maske, geschlossene Linien in Pixeln
  function contours(m, w, h) {
    const W = w + 2, Hh = h + 2, f = new Float32Array(W * Hh);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) f[(y + 1) * W + x + 1] = m[y * w + x];
    const g = blur(f, W, Hh), nx = new Map(), P = new Map(), K = (x, y, v) => (y * W + x) * 2 + v;
    const pt = (x, y, v) => { const k = K(x, y, v); if (!P.has(k)) { const a = g[y * W + x], b = v ? g[(y + 1) * W + x] : g[y * W + x + 1], t = (.5 - a) / (b - a); P.set(k, v ? [x - .5, y + t - .5] : [x + t - .5, y - .5]); } return k; };
    for (let y = 0; y < Hh - 1; y++) for (let x = 0; x < W - 1; x++) {
      const i = y * W + x, c = (g[i] > .5) | (g[i + 1] > .5) << 1 | (g[i + W + 1] > .5) << 2 | (g[i + W] > .5) << 3; if (!c || c === 15) continue;
      const T = () => pt(x, y, 0), R = () => pt(x + 1, y, 1), B = () => pt(x, y + 1, 0), L = () => pt(x, y, 1);
      const S = { 1: [L, T], 2: [T, R], 3: [L, R], 4: [R, B], 5: [L, T, R, B], 6: [T, B], 7: [L, B], 8: [B, L], 9: [B, T], 10: [T, R, B, L], 11: [B, R], 12: [R, L], 13: [R, T], 14: [T, L] }[c];
      for (let q = 0; q < S.length; q += 2) nx.set(S[q](), S[q + 1]());
    }
    const out = []; while (nx.size) { const s = nx.keys().next().value; let k = s; const l = []; while (nx.has(k)) { l.push(P.get(k)); const n = nx.get(k); nx.delete(k); k = n; } if (l.length > 8) out.push(l); }
    return out.sort((a, b) => Math.abs(area(b)) - Math.abs(area(a)));
  }
  const area = l => { let s = 0; for (let i = 0, j = l.length - 1; i < l.length; j = i++) s += l[j][0] * l[i][1] - l[i][0] * l[j][1]; return s / 2; };
  function simplify(l, tol) { // Douglas-Peucker für geschlossene Linien
    let a = 0, b = 0, m = -1; const far = q => { let k = 0, e = -1; l.forEach((p, i) => { const d = Math.hypot(p[0] - l[q][0], p[1] - l[q][1]); if (d > e) { e = d; k = i; } }); return k; };
    a = far(0); b = far(a); if (a > b) [a, b] = [b, a];
    const run = L => { const keep = new Uint8Array(L.length); keep[0] = keep[L.length - 1] = 1; const st = [[0, L.length - 1]];
      while (st.length) { const [i, j] = st.pop(), A = L[i], B = L[j], n = Math.hypot(B[0] - A[0], B[1] - A[1]) || 1e-9; m = -1; let k = 0;
        for (let q = i + 1; q < j; q++) { const d = Math.abs((B[0] - A[0]) * (A[1] - L[q][1]) - (A[0] - L[q][0]) * (B[1] - A[1])) / n; if (d > m) { m = d; k = q; } }
        if (m > tol) { keep[k] = 1; st.push([i, k], [k, j]); } } return L.filter((_, i) => keep[i]); };
    return [...run(l.slice(a, b + 1)).slice(0, -1), ...run([...l.slice(b), ...l.slice(0, a + 1)]).slice(0, -1)];
  }
  function circle(l) { // Kreis, wenn der Radius kaum schwankt
    const A = area(l); let x = 0, y = 0; for (let i = 0, j = l.length - 1; i < l.length; j = i++) { const k = l[j][0] * l[i][1] - l[i][0] * l[j][1]; x += (l[j][0] + l[i][0]) * k; y += (l[j][1] + l[i][1]) * k; }
    x /= 6 * A; y /= 6 * A; const r = Math.sqrt(Math.abs(A) / Math.PI); let e = 0; for (const p of l) e = Math.max(e, Math.abs(Math.hypot(p[0] - x, p[1] - y) - r));
    return e < Math.max(.035 * r, .5) ? { x, y, r } : null;
  }
  // Konturen in mm, längste Seite waagerecht, Ursprung unten links
  function part(raw, mm, tol, sx = 1, sy = 1) {
    const L = raw.map(l => l.map(p => [p[0] * mm, -p[1] * mm])); let best = null;
    for (let a = 0; a < 180; a += .5) { const c = Math.cos(a * Math.PI / 180), s = Math.sin(a * Math.PI / 180); let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
      for (const p of L[0]) { const x = p[0] * c + p[1] * s, y = p[1] * c - p[0] * s; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
      const W = x1 - x0, H = y1 - y0; if (W >= H - 1e-6 && (!best || W * H < best.A * .9995)) best = { A: W * H, c, s, x0, y0, W, H }; }
    const { c, s, x0, y0, W, H } = best, inv = (x, y) => { const X = x + x0, Y = y + y0; return [(X * c - Y * s) / mm, -(X * s + Y * c) / mm]; };
    const loops = L.map(l => { const q = l.map(p => [(p[0] * c + p[1] * s - x0) * sx, (p[1] * c - p[0] * s - y0) * sy]), k = circle(q); return { circle: k, pts: k ? Array.from({ length: 72 }, (_, i) => [k.x + k.r * Math.cos(i * Math.PI / 36), k.y + k.r * Math.sin(i * Math.PI / 36)]) : simplify(q, tol) }; });
    return { loops, W: W * sx, H: H * sy, rawW: W, rawH: H, inv };
  }
  function extrude(loops, t, tri) { // tri: Triangulierung (three.js ShapeUtils), Ergebnis y oben
    const o = loops.map(l => l.pts.slice()); o.forEach((l, i) => { if (area(l) > 0 !== (i === 0)) l.reverse(); });
    const all = o.flat(), n = all.length, V = o.map(l => l.map(p => ({ x: p[0], y: p[1] }))), F = tri(V[0], V.slice(1)), pos = [], idx = [];
    for (const y of [0, t]) for (const p of all) pos.push(p[0], y, -p[1]);
    for (let [a, b, c] of F) { if (area([all[a], all[b], all[c]]) < 0) [a, b] = [b, a]; idx.push(a + n, b + n, c + n, b, a, c); }
    let s = 0; for (const l of o) { for (let i = 0; i < l.length; i++) { const a = s + i, b = s + (i + 1) % l.length; idx.push(a, b, b + n, a, b + n, a + n); } s += l.length; }
    return { pos: Float32Array.from(pos), idx: Uint32Array.from(idx) };
  }

  // --- Export -------------------------------------------------------------
  function stl({ pos: p, idx: t }) { // binär, Z oben
    const n = t.length / 3, b = new ArrayBuffer(84 + 50 * n), v = new DataView(b); v.setUint32(80, n, true);
    for (let i = 0, o = 84; i < n; i++, o += 50) { const q = [0, 1, 2].map(k => { const a = t[i * 3 + k] * 3; return [p[a], -p[a + 2], p[a + 1]]; });
      const u = q[1].map((x, k) => x - q[0][k]), w = q[2].map((x, k) => x - q[0][k]), N = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]], l = Math.hypot(...N) || 1;
      [N.map(x => x / l), ...q].flat().forEach((x, k) => v.setFloat32(o + k * 4, x, true)); } return b;
  }
  function obj({ pos: p, idx: t }) { const o = ['# Einheit: mm']; for (let i = 0; i < p.length; i += 3) o.push(`v ${p[i].toFixed(3)} ${(-p[i + 2]).toFixed(3)} ${p[i + 1].toFixed(3)}`); for (let i = 0; i < t.length; i += 3) o.push(`f ${t[i] + 1} ${t[i + 1] + 1} ${t[i + 2] + 1}`); return o.join('\n') + '\n'; }
  function dxf({ loops }) { // AC1009 (R12), Millimeter, liest praktisch jedes CAD
    const o = [0, 'SECTION', 2, 'HEADER', 9, '$ACADVER', 1, 'AC1009', 9, '$INSUNITS', 70, 4, 0, 'ENDSEC', 0, 'SECTION', 2, 'ENTITIES'];
    loops.forEach((l, i) => { const y = i ? 'INNEN' : 'AUSSEN'; if (l.circle) return o.push(0, 'CIRCLE', 8, y, 10, l.circle.x.toFixed(4), 20, l.circle.y.toFixed(4), 30, 0, 40, l.circle.r.toFixed(4));
      o.push(0, 'POLYLINE', 8, y, 66, 1, 70, 1, 10, 0, 20, 0, 30, 0); for (const p of l.pts) o.push(0, 'VERTEX', 8, y, 10, p[0].toFixed(4), 20, p[1].toFixed(4), 30, 0); o.push(0, 'SEQEND', 8, y); });
    return [...o, 0, 'ENDSEC', 0, 'EOF'].join('\n') + '\n';
  }
  function svg({ loops, W, H }) { const y = v => (H - v).toFixed(3); return `<svg xmlns="http://www.w3.org/2000/svg" width="${W.toFixed(3)}mm" height="${H.toFixed(3)}mm" viewBox="0 0 ${W.toFixed(3)} ${H.toFixed(3)}" fill="none" stroke="#f00" stroke-width="0.1">` + loops.map(l => l.circle ? `<circle cx="${l.circle.x.toFixed(3)}" cy="${y(l.circle.y)}" r="${l.circle.r.toFixed(3)}"/>` : `<path d="M${l.pts.map(p => p[0].toFixed(3) + ' ' + y(p[1])).join('L')}Z"/>`).join('') + '</svg>'; }

  return { diff, mask, bbox, axis, spin, volume, rectify, flatDiff, otsu, contours, part, extrude, area, stl, obj, dxf, svg };
})();
