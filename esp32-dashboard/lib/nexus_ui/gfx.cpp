#include "gfx.h"
#include <math.h>
#include <string.h>

static inline float fmin2(float a, float b) { return a < b ? a : b; }
static inline float fmax2(float a, float b) { return a > b ? a : b; }

float clamp01(float t) { return t < 0 ? 0 : (t > 1 ? 1 : t); }
float easeOutCubic(float t) { t = clamp01(t) - 1; return t * t * t + 1; }
float easeInOutCubic(float t) {
  t = clamp01(t);
  return t < 0.5f ? 4 * t * t * t : 1 - powf(-2 * t + 2, 3) / 2;
}
float easeOutBack(float t) {
  t = clamp01(t);
  const float c1 = 1.70158f, c3 = c1 + 1;
  return 1 + c3 * powf(t - 1, 3) + c1 * powf(t - 1, 2);
}
float easeOutElastic(float t) {
  t = clamp01(t);
  if (t == 0 || t == 1) return t;
  return powf(2, -10 * t) * sinf((t * 10 - 0.75f) * (2 * 3.14159265f / 3)) + 1;
}

uint32_t mixColor(uint32_t a, uint32_t b, float t) {
  t = clamp01(t);
  int ar = (a >> 16) & 255, ag = (a >> 8) & 255, ab = a & 255;
  int br = (b >> 16) & 255, bg = (b >> 8) & 255, bb = b & 255;
  return rgb(ar + (br - ar) * t, ag + (bg - ag) * t, ab + (bb - ab) * t);
}

static inline uint16_t to565(uint32_t c) {
  return ((c >> 8) & 0xF800) | ((c >> 5) & 0x07E0) | ((c >> 3) & 0x001F);
}
static inline uint16_t sw16(uint16_t v) {
#if GFX_SWAP_BYTES
  return (uint16_t)((v << 8) | (v >> 8));
#else
  return v;
#endif
}

Canvas::Canvas(uint16_t* buf, int16_t screenW, int16_t screenH, int16_t stripH)
    : buf_(buf), sw_(screenW), sh_(screenH), h_(stripH) {
  beginStrip(0);
}

void Canvas::beginStrip(int16_t y0) {
  y0_ = y0;
  ox_ = oy_ = 0;
  opacity_ = master_ = 255;
  eff_ = 255;
  resetClip();
}

void Canvas::resetClip() {
  cx0_ = 0; cx1_ = sw_;
  cy0_ = y0_; cy1_ = y0_ + h_;
  if (cy1_ > sh_) cy1_ = sh_;
}

void Canvas::setClip(int16_t x, int16_t y, int16_t w, int16_t h) {
  resetClip();
  int16_t x0 = x + ox_, y0 = y + oy_, x1 = x0 + w, y1 = y0 + h;
  if (x0 > cx0_) cx0_ = x0;
  if (y0 > cy0_) cy0_ = y0;
  if (x1 < cx1_) cx1_ = x1;
  if (y1 < cy1_) cy1_ = y1;
}

bool Canvas::rowsVisible(int16_t y, int16_t h) const {
  int16_t s0 = y + oy_, s1 = s0 + h;
  return s1 > cy0_ && s0 < cy1_;
}

inline void Canvas::blend(int16_t sx, int16_t sy, uint32_t c, uint16_t a) {
  uint16_t* p = buf_ + (sy - y0_) * sw_ + sx;
  if (a >= 255) { *p = sw16(to565(c)); return; }
  uint16_t d = sw16(*p);
  int dr = d >> 11, dg = (d >> 5) & 63, db = d & 31;
  int sr = (c >> 19) & 31, sg = (c >> 10) & 63, sb = (c >> 3) & 31;
  dr += ((sr - dr) * a) >> 8;
  dg += ((sg - dg) * a) >> 8;
  db += ((sb - db) * a) >> 8;
  *p = sw16((uint16_t)((dr << 11) | (dg << 5) | db));
}

uint16_t Canvas::cov(float c, uint8_t a) const {
  if (c <= 0) return 0;
  if (c > 1) c = 1;
  return (uint16_t)(c * a * eff_ / 255.0f + 0.5f);
}

bool Canvas::bbox(float x0, float y0, float x1, float y1, int16_t& ix0, int16_t& iy0, int16_t& ix1,
                  int16_t& iy1) const {
  float fx0 = floorf(x0) + ox_, fy0 = floorf(y0) + oy_;
  float fx1 = ceilf(x1) + ox_ + 1, fy1 = ceilf(y1) + oy_ + 1;
  ix0 = fx0 < cx0_ ? cx0_ : (int16_t)fx0;
  iy0 = fy0 < cy0_ ? cy0_ : (int16_t)fy0;
  ix1 = fx1 > cx1_ ? cx1_ : (int16_t)fx1;
  iy1 = fy1 > cy1_ ? cy1_ : (int16_t)fy1;
  return ix0 < ix1 && iy0 < iy1;
}

void Canvas::fillScreenRows(const uint16_t* rows) {
  for (int16_t y = cy0_; y < cy1_; y++) {
    uint16_t v = sw16(rows[y]);
    uint16_t* p = buf_ + (y - y0_) * sw_;
    for (int16_t x = cx0_; x < cx1_; x++) p[x] = v;
  }
}

void Canvas::fillRect(int16_t x, int16_t y, int16_t w, int16_t h, uint32_t c, uint8_t a) {
  int16_t x0, y0, x1, y1;
  if (!bbox(x, y, x + w - 1, y + h - 1, x0, y0, x1, y1)) return;
  uint16_t al = cov(1, a);
  if (!al) return;
  for (int16_t yy = y0; yy < y1; yy++)
    for (int16_t xx = x0; xx < x1; xx++) blend(xx, yy, c, al);
}

void Canvas::hGradientRect(int16_t x, int16_t y, int16_t w, int16_t h, uint32_t c0, uint32_t c1, uint8_t a) {
  int16_t x0, y0, x1, y1;
  if (!bbox(x, y, x + w - 1, y + h - 1, x0, y0, x1, y1)) return;
  for (int16_t xx = x0; xx < x1; xx++) {
    float t = w > 1 ? (float)(xx - ox_ - x) / (w - 1) : 0;
    uint32_t c = mixColor(c0, c1, t);
    uint16_t al = cov(1, a);
    for (int16_t yy = y0; yy < y1; yy++) blend(xx, yy, c, al);
  }
}

void Canvas::roundRect(float x, float y, float w, float h, float r, uint32_t fillTop, uint32_t fillBot,
                       uint8_t fillA, uint32_t stroke, uint8_t strokeA, float sw) {
  int16_t x0, y0, x1, y1;
  if (!bbox(x, y, x + w, y + h, x0, y0, x1, y1)) return;
  float cx = x + w * 0.5f, cy = y + h * 0.5f;
  float hx = w * 0.5f - r, hy = h * 0.5f - r;
  for (int16_t sy = y0; sy < y1; sy++) {
    float py = sy - oy_ + 0.5f;
    float qy = fabsf(py - cy) - hy;
    uint32_t fc = mixColor(fillTop, fillBot, (py - y) / h);
    for (int16_t sx = x0; sx < x1; sx++) {
      float px = sx - ox_ + 0.5f;
      float qx = fabsf(px - cx) - hx;
      float d;
      if (qx > 0 && qy > 0) d = sqrtf(qx * qx + qy * qy) - r;
      else d = fmax2(qx, qy) - r;
      if (d > 0.5f) continue;
      if (fillA) {
        uint16_t al = cov(0.5f - d, fillA);
        if (al) blend(sx, sy, fc, al);
      }
      if (strokeA) {
        float sd = fabsf(d + sw * 0.5f) - sw * 0.5f;
        uint16_t al = cov(0.5f - sd, strokeA);
        if (al) blend(sx, sy, stroke, al);
      }
    }
  }
}

void Canvas::fillCircle(float cx, float cy, float r, uint32_t c, uint8_t a) {
  int16_t x0, y0, x1, y1;
  if (!bbox(cx - r - 1, cy - r - 1, cx + r + 1, cy + r + 1, x0, y0, x1, y1)) return;
  for (int16_t sy = y0; sy < y1; sy++) {
    float dy = sy - oy_ + 0.5f - cy;
    for (int16_t sx = x0; sx < x1; sx++) {
      float dx = sx - ox_ + 0.5f - cx;
      float d = sqrtf(dx * dx + dy * dy) - r;
      uint16_t al = cov(0.5f - d, a);
      if (al) blend(sx, sy, c, al);
    }
  }
}

void Canvas::ring(float cx, float cy, float r, float t, uint32_t c, uint8_t a) {
  int16_t x0, y0, x1, y1;
  float R = r + t;
  if (!bbox(cx - R, cy - R, cx + R, cy + R, x0, y0, x1, y1)) return;
  for (int16_t sy = y0; sy < y1; sy++) {
    float dy = sy - oy_ + 0.5f - cy;
    for (int16_t sx = x0; sx < x1; sx++) {
      float dx = sx - ox_ + 0.5f - cx;
      float d = fabsf(sqrtf(dx * dx + dy * dy) - r) - t * 0.5f;
      uint16_t al = cov(0.5f - d, a);
      if (al) blend(sx, sy, c, al);
    }
  }
}

void Canvas::arc(float cx, float cy, float r, float t, float d0, float d1, uint32_t c, uint8_t a) {
  if (d1 - d0 < 0.01f) return;
  const float DEG = 3.14159265f / 180.0f;
  int16_t x0, y0, x1, y1;
  float R = r + t;
  if (!bbox(cx - R, cy - R, cx + R, cy + R, x0, y0, x1, y1)) return;
  float e0x = cx + sinf(d0 * DEG) * r, e0y = cy - cosf(d0 * DEG) * r;
  float e1x = cx + sinf(d1 * DEG) * r, e1y = cy - cosf(d1 * DEG) * r;
  float ht = t * 0.5f;
  for (int16_t sy = y0; sy < y1; sy++) {
    float py = sy - oy_ + 0.5f, dy = py - cy;
    for (int16_t sx = x0; sx < x1; sx++) {
      float px = sx - ox_ + 0.5f, dx = px - cx;
      float dist = sqrtf(dx * dx + dy * dy);
      if (dist > r + ht + 1 || dist < r - ht - 1) continue;
      float ang = atan2f(dx, -dy) / DEG;  // 0 = up, clockwise
      if (ang < d0) ang += 360;
      if (ang > d1 && ang - 360 >= d0 - 0.0001f) ang -= 360;
      float d;
      if (ang >= d0 && ang <= d1) {
        d = fabsf(dist - r) - ht;
      } else {
        float a0 = sqrtf((px - e0x) * (px - e0x) + (py - e0y) * (py - e0y));
        float a1 = sqrtf((px - e1x) * (px - e1x) + (py - e1y) * (py - e1y));
        d = fmin2(a0, a1) - ht;
      }
      uint16_t al = cov(0.5f - d, a);
      if (al) blend(sx, sy, c, al);
    }
  }
}

void Canvas::glow(float cx, float cy, float r, uint32_t c, uint8_t a) {
  int16_t x0, y0, x1, y1;
  if (!bbox(cx - r, cy - r, cx + r, cy + r, x0, y0, x1, y1)) return;
  float ir2 = 1.0f / (r * r);
  for (int16_t sy = y0; sy < y1; sy++) {
    float dy = sy - oy_ + 0.5f - cy;
    for (int16_t sx = x0; sx < x1; sx++) {
      float dx = sx - ox_ + 0.5f - cx;
      float q = 1.0f - (dx * dx + dy * dy) * ir2;
      if (q <= 0) continue;
      uint16_t al = cov(q * q, a);
      if (al) blend(sx, sy, c, al);
    }
  }
}

void Canvas::ellipse(float cx, float cy, float rx, float ry, float rot, uint32_t c0, uint32_t c1, uint8_t a) {
  if (rx < 0.5f || ry < 0.5f) return;
  float R = fmax2(rx, ry) + 1;
  int16_t x0, y0, x1, y1;
  if (!bbox(cx - R, cy - R, cx + R, cy + R, x0, y0, x1, y1)) return;
  float cs = cosf(rot), sn = sinf(rot), mr = fmin2(rx, ry);
  float irx = 1.0f / rx, iry = 1.0f / ry;
  for (int16_t sy = y0; sy < y1; sy++) {
    float dy = sy - oy_ + 0.5f - cy;
    for (int16_t sx = x0; sx < x1; sx++) {
      float dx = sx - ox_ + 0.5f - cx;
      float u = dx * cs + dy * sn, v = -dx * sn + dy * cs;
      float nu = u * irx, nv = v * iry;
      float k2 = nu * nu + nv * nv;
      if (k2 > 1.6f) continue;
      float d = (sqrtf(k2) - 1) * mr;
      uint16_t al = cov(0.5f - d, a);
      if (al) blend(sx, sy, c0 == c1 ? c0 : mixColor(c0, c1, (nu + 1) * 0.5f), al);
    }
  }
}

void Canvas::line(float ax, float ay, float bx, float by, float w, uint32_t c, uint8_t a) {
  int16_t x0, y0, x1, y1;
  float hw = w * 0.5f;
  if (!bbox(fmin2(ax, bx) - hw - 1, fmin2(ay, by) - hw - 1, fmax2(ax, bx) + hw + 1, fmax2(ay, by) + hw + 1,
            x0, y0, x1, y1))
    return;
  float vx = bx - ax, vy = by - ay;
  float l2 = vx * vx + vy * vy;
  for (int16_t sy = y0; sy < y1; sy++) {
    float py = sy - oy_ + 0.5f;
    for (int16_t sx = x0; sx < x1; sx++) {
      float px = sx - ox_ + 0.5f;
      float t = l2 > 0 ? ((px - ax) * vx + (py - ay) * vy) / l2 : 0;
      t = clamp01(t);
      float qx = ax + vx * t - px, qy = ay + vy * t - py;
      float d = sqrtf(qx * qx + qy * qy) - hw;
      uint16_t al = cov(0.5f - d, a);
      if (al) blend(sx, sy, c, al);
    }
  }
}

void Canvas::triangle(float ax, float ay, float bx, float by, float cx, float cy, uint32_t c, uint8_t a) {
  // ensure counter-clockwise for consistent edge normals
  float area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
  if (area < 0) { float tx = bx, ty = by; bx = cx; by = cy; cx = tx; cy = ty; }
  float ex[3][3];
  float P[3][2] = {{ax, ay}, {bx, by}, {cx, cy}};
  for (int i = 0; i < 3; i++) {
    float x0 = P[i][0], y0 = P[i][1], x1 = P[(i + 1) % 3][0], y1 = P[(i + 1) % 3][1];
    float nx = -(y1 - y0), ny = x1 - x0, l = sqrtf(nx * nx + ny * ny);
    if (l == 0) return;
    ex[i][0] = nx / l; ex[i][1] = ny / l; ex[i][2] = -(ex[i][0] * x0 + ex[i][1] * y0);
  }
  int16_t x0, y0, x1, y1;
  if (!bbox(fmin2(ax, fmin2(bx, cx)) - 1, fmin2(ay, fmin2(by, cy)) - 1, fmax2(ax, fmax2(bx, cx)) + 1,
            fmax2(ay, fmax2(by, cy)) + 1, x0, y0, x1, y1))
    return;
  for (int16_t sy = y0; sy < y1; sy++) {
    float py = sy - oy_ + 0.5f;
    for (int16_t sx = x0; sx < x1; sx++) {
      float px = sx - ox_ + 0.5f;
      float m = 1e9f;
      for (int i = 0; i < 3; i++) m = fmin2(m, ex[i][0] * px + ex[i][1] * py + ex[i][2]);
      uint16_t al = cov(m + 0.5f, a);
      if (al) blend(sx, sy, c, al);
    }
  }
}

void Canvas::dashedHLine(int16_t x, int16_t y, int16_t w, int16_t dash, int16_t gap, uint32_t c, uint8_t a) {
  for (int16_t i = 0; i < w; i += dash + gap) fillRect(x + i, y, (i + dash > w) ? w - i : dash, 1, c, a);
}

void Canvas::areaChart(const float* v, int n, float x, float y, float w, float h, float vmin, float vmax,
                       float reveal, uint32_t lineC, uint8_t fillA, float lw, float* endX, float* endY) {
  if (n < 2 || reveal <= 0) return;
  float range = vmax - vmin;
  if (range <= 0) range = 1;
  auto sample = [&](float px) -> float {  // px in [0,w] -> y pixel
    float f = clamp01(px / w) * (n - 1);
    int i = (int)f;
    if (i >= n - 1) i = n - 2;
    float t = f - i;
    float val = v[i] + (v[i + 1] - v[i]) * t;
    return y + h - (val - vmin) / range * h;
  };
  float wr = w * clamp01(reveal);
  if (endX) *endX = x + wr;
  if (endY) *endY = sample(wr);
  int16_t ix0, iy0, ix1, iy1;
  if (!bbox(x, y - lw - 6, x + wr, y + h, ix0, iy0, ix1, iy1)) return;
  float hl = lw * 0.5f;
  for (int16_t sx = ix0; sx < ix1; sx++) {
    float px = sx - ox_ + 0.5f - x;
    if (px > wr) break;
    float ya = sample(px - 0.75f), yb = sample(px), yc = sample(px + 0.75f);
    float lo = fmin2(ya, fmin2(yb, yc)), hi = fmax2(ya, fmax2(yb, yc));
    for (int16_t sy = iy0; sy < iy1; sy++) {
      float py = sy - oy_ + 0.5f;
      // gradient fill below the line
      if (py > yb && fillA) {
        float t = (py - yb) / (y + h - yb + 1);
        float fa = (1 - t) * (1 - t);
        uint16_t al = cov(fa * clamp01(py - yb), fillA);
        if (al) blend(sx, sy, lineC, al);
      }
      // soft glow around the line
      float dd = py < lo ? lo - py : (py > hi ? py - hi : 0);
      if (dd < 6) {
        float g = 1 - dd / 6;
        uint16_t al = cov(g * g, 50);
        if (al) blend(sx, sy, lineC, al);
      }
      // the line itself
      float d = (py < lo - hl) ? (lo - hl - py) : (py > hi + hl ? py - hi - hl : 0);
      uint16_t al = cov(1.0f - d, 255);
      if (al) blend(sx, sy, mixColor(lineC, 0xFFFFFF, 0.15f), al);
    }
  }
}

static const GfxGlyph* glyphOf(const GfxFont& f, char ch) {
  uint8_t c = (uint8_t)ch;
  if (c < f.first || c > f.last) c = '?';
  return &f.glyphs[c - f.first];
}

int16_t Canvas::textWidth(const GfxFont& f, const char* s, int8_t tracking) {
  int16_t w = 0;
  for (; *s; s++) w += glyphOf(f, *s)->adv + tracking;
  return w ? w - tracking : 0;
}

int16_t Canvas::text(const GfxFont& f, int16_t x, int16_t y, const char* s, uint32_t c, uint8_t a, Align al,
                     int8_t tracking) {
  int16_t tw = textWidth(f, s, tracking);
  if (al == CENTER) x -= tw / 2;
  else if (al == RIGHT) x -= tw;
  if (!rowsVisible(y, f.ascent + f.descent)) return tw;
  int16_t base = y + f.ascent;
  int16_t pen = x;
  for (; *s; s++) {
    const GfxGlyph* g = glyphOf(f, *s);
    int16_t gx = pen + g->xo + ox_, gy = base + g->yo + oy_;
    pen += g->adv + tracking;
    if (!g->w || !g->h) continue;
    if (gx >= cx1_ || gx + g->w <= cx0_ || gy >= cy1_ || gy + g->h <= cy0_) continue;
    const uint8_t* bits = f.bits + g->offset;
    for (int yy = 0; yy < g->h; yy++) {
      int16_t sy = gy + yy;
      if (sy < cy0_ || sy >= cy1_) continue;
      for (int xx = 0; xx < g->w; xx++) {
        int16_t sx = gx + xx;
        if (sx < cx0_ || sx >= cx1_) continue;
        int idx = yy * g->w + xx;
        uint8_t nib = (bits[idx >> 1] >> ((idx & 1) ? 0 : 4)) & 15;
        if (!nib) continue;
        uint16_t alpha = (uint16_t)(nib * 17 * a / 255 * eff_ / 255);
        if (alpha) blend(sx, sy, c, alpha);
      }
    }
  }
  return tw;
}
