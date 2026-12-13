#include "dashboard.h"
#include "fonts.h"
#include <math.h>
#include <stdio.h>
#include <string.h>

// ---------------------------------------------------------------- palette
namespace {
const uint32_t BG_TOP = 0x060A14, BG_BOT = 0x0B1428;
const uint32_t CARD_T = 0x131D33, CARD_B = 0x0C1324, CARD_S = 0x22304D;
const uint32_t TXT = 0xEAF0FA, TXT2 = 0x8D9AB8, TXT3 = 0x56627F;
const uint32_t CYAN = 0x22D3EE, VIOLET = 0x8B5CF6, UP = 0x22E39B, DOWN = 0xFF4D6D;
const uint32_t BAR_BG = 0x050811;

const int16_t W = 320, H = 240;
const int16_t TOP_H = 22, TICK_Y = 221;
const int16_t CONTENT_Y = 24, CONTENT_H = TICK_Y - 1 - CONTENT_Y;
const uint32_t TRANS_MS = 650;

const char* SCENE_NAMES[] = {"BITCOIN", "MARKETS", "SENTIMENT", "SYSTEM", "BLOOM"};
const uint32_t SCENE_ACCENT[] = {0xF7931A, CYAN, VIOLET, UP, 0xEC4899};

inline uint32_t trendColor(float v) { return v >= 0 ? UP : DOWN; }

// top of a text box so the cap height is centred on cy
inline int16_t vcenter(const GfxFont& f, float cy) { return (int16_t)(cy - f.ascent * 0.625f + 0.5f); }

void card(Canvas& c, float x, float y, float w, float h, uint32_t stroke = CARD_S, uint8_t sa = 255) {
  c.roundRect(x, y, w, h, 9, CARD_T, CARD_B, 235, stroke, sa);
  // top highlight
  c.fillRect((int16_t)x + 10, (int16_t)y + 1, (int16_t)w - 20, 1, 0xFFFFFF, 14);
}

void arrow(Canvas& c, float x, float cy, float s, bool up, uint32_t col, uint8_t a = 255) {
  if (up) c.triangle(x, cy + s * 0.5f, x + s, cy + s * 0.5f, x + s * 0.5f, cy - s * 0.5f, col, a);
  else c.triangle(x, cy - s * 0.5f, x + s, cy - s * 0.5f, x + s * 0.5f, cy + s * 0.5f, col, a);
}

void pctText(char* out, float v) { snprintf(out, 16, "%s%.2f%%", v >= 0 ? "+" : "", v); }

void sparkRange(const Coin& k, float& lo, float& hi) {
  lo = 1e30f; hi = -1e30f;
  for (int i = 0; i < k.nspark; i++) {
    if (k.spark[i] < lo) lo = k.spark[i];
    if (k.spark[i] > hi) hi = k.spark[i];
  }
  if (hi <= lo) { hi = lo + 1; }
}

void axisLabel(char* out, float v) {
  if (v >= 10000) snprintf(out, 16, "%.1fk", v / 1000);
  else if (v >= 1000) snprintf(out, 16, "%.0f", v);
  else if (v >= 10) snprintf(out, 16, "%.1f", v);
  else if (v >= 1) snprintf(out, 16, "%.2f", v);
  else snprintf(out, 16, "%.3f", v);
}
}  // namespace

// ---------------------------------------------------------------- formatting
void fmtPrice(char* out, float v, bool cents) {
  if (v >= 1000) {
    long whole = (long)v;
    int c = (int)lroundf((v - whole) * 100);
    if (c >= 100) { whole++; c -= 100; }
    char tmp[24];
    snprintf(tmp, sizeof tmp, "%ld", whole);
    int len = strlen(tmp), o = 0;
    for (int i = 0; i < len; i++) {
      out[o++] = tmp[i];
      int rem = len - 1 - i;
      if (rem > 0 && rem % 3 == 0) out[o++] = ',';
    }
    if (cents) o += sprintf(out + o, ".%02d", c);
    out[o] = 0;
  } else if (v >= 1) {
    sprintf(out, "%.2f", v);
  } else if (v >= 0.01f) {
    sprintf(out, "%.4f", v);
  } else {
    sprintf(out, "%.6f", v);
  }
}

void fmtCompact(char* out, float v) {
  if (v >= 1e12f) sprintf(out, "%.2fT", v / 1e12f);
  else if (v >= 1e9f) sprintf(out, "%.1fB", v / 1e9f);
  else if (v >= 1e6f) sprintf(out, "%.1fM", v / 1e6f);
  else if (v >= 1e3f) sprintf(out, "%.1fK", v / 1e3f);
  else sprintf(out, "%.0f", v);
}

// ---------------------------------------------------------------- core
Dashboard::Dashboard() {
  strcpy(status_, "BOOTING");
  for (int y = 0; y < H; y++) {
    uint32_t c = mixColor(BG_TOP, BG_BOT, (float)y / (H - 1));
    bgRows_[y] = ((c >> 8) & 0xF800) | ((c >> 5) & 0x07E0) | ((c >> 3) & 0x1F);
  }
  for (int i = 0; i < NX_MAX_COINS; i++) { shownPrice_[i] = 0; flash_[i] = 0; flashAt_[i] = 0; }
  for (int i = 0; i < NX_HIST; i++) { rssiHist_[i] = -70; cpuHist_[i] = 0; }
}

void Dashboard::setStatus(const char* s) {
  strncpy(status_, s, sizeof status_ - 1);
  status_[sizeof status_ - 1] = 0;
}

void Dashboard::setSys(const SysInfo& s) { s_ = s; }

void Dashboard::setMarket(const MarketData& m, uint32_t now) {
  bool first = !m_.valid;
  for (int i = 0; i < m.ncoins; i++) {
    if (first || shownPrice_[i] == 0) {
      shownPrice_[i] = m.coins[i].price;
    } else if (m.coins[i].price != m_.coins[i].price) {
      flash_[i] = m.coins[i].price > m_.coins[i].price ? 1 : -1;
      flashAt_[i] = now;
    }
  }
  m_ = m;
  lastMarketMs_ = now;
  if (first && m.valid && scene_ < 0) gotoScene(0, now);
}

void Dashboard::gotoScene(int idx, uint32_t now) {
  prevScene_ = scene_;
  scene_ = idx % sceneCount();
  transStart_ = now;
  sceneStart_ = now;
  trans_ = 0;
  if (scene_ == 2) { needle_ = 0; needleVel_ = 0; }
}

uint32_t Dashboard::sceneT() const { return now_ - sceneStart_; }

void Dashboard::update(uint32_t now) {
  uint32_t dt = lastUpdate_ ? now - lastUpdate_ : 16;
  if (dt > 200) dt = 200;
  lastUpdate_ = now;
  now_ = now;

  if (scene_ >= 0 && now - sceneStart_ > sceneDur_) gotoScene(scene_ + 1, now);
  trans_ = easeInOutCubic((float)(now - transStart_) / TRANS_MS);

  float k = 1 - expf(-(float)dt / 220.0f);
  for (int i = 0; i < m_.ncoins; i++) shownPrice_[i] += (m_.coins[i].price - shownPrice_[i]) * k;

  // spring-driven gauge needle
  float target = (float)m_.fng;
  for (uint32_t step = 0; step < dt; step += 4) {
    float h = 0.004f;
    float acc = 60.0f * (target - needle_) - 7.5f * needleVel_;
    needleVel_ += acc * h;
    needle_ += needleVel_ * h;
  }

  if (now - lastHist_ >= 400 || histN_ == 0) {
    if (histN_ == 0)
      for (int i = 0; i < NX_HIST; i++) { rssiHist_[i] = (float)s_.rssi; cpuHist_[i] = s_.cpu[1]; }
    lastHist_ = now;
    memmove(rssiHist_, rssiHist_ + 1, sizeof(float) * (NX_HIST - 1));
    memmove(cpuHist_, cpuHist_ + 1, sizeof(float) * (NX_HIST - 1));
    rssiHist_[NX_HIST - 1] = (float)s_.rssi;
    cpuHist_[NX_HIST - 1] = s_.cpu[1];
    if (histN_ < NX_HIST) histN_++;
  }
}

void Dashboard::render(Canvas& c) {
  drawBackground(c);
  if (scene_ < 0 || (prevScene_ < 0 && trans_ < 1)) {
    // boot screen (fades out when the first data arrives)
    c.setMasterOpacity(scene_ < 0 ? 255 : (uint8_t)(255 * (1 - trans_)));
    sceneBoot(c, now_);
    c.setMasterOpacity(255);
    if (scene_ < 0) return;
  }

  bool booting = prevScene_ < 0 && trans_ < 1;
  uint8_t chromeA = booting ? (uint8_t)(255 * trans_) : 255;

  c.setMasterOpacity(chromeA);
  drawTopBar(c);
  drawTicker(c);

  int16_t slide = (int16_t)(W * trans_);
  if (trans_ < 1 && prevScene_ >= 0) {
    drawScene(c, prevScene_, now_ - transStart_ + sceneDur_, -slide);
    drawScene(c, scene_, sceneT(), W - slide);
  } else {
    drawScene(c, scene_, sceneT(), 0);
  }
  c.setMasterOpacity(255);
}

void Dashboard::drawScene(Canvas& c, int idx, uint32_t t, int16_t dx) {
  c.setOrigin(0, 0);
  c.setClip(0, CONTENT_Y, W, CONTENT_H);
  if (!c.rowsVisible(CONTENT_Y, CONTENT_H)) { c.resetClip(); return; }
  c.setOrigin(dx, 0);
  switch (idx) {
    case 0: sceneFocus(c, t); break;
    case 1: sceneMarkets(c, t); break;
    case 2: sceneSentiment(c, t); break;
    case 3: sceneSystem(c, t); break;
    case 4: sceneBloom(c, t); break;
  }
  c.setOrigin(0, 0);
  c.resetClip();
}

// ---------------------------------------------------------------- chrome
void Dashboard::drawBackground(Canvas& c) {
  c.fillScreenRows(bgRows_);
  for (int16_t y = 8; y < H; y += 20) c.fillRect(0, y, W, 1, 0x3A5A9A, 10);
  for (int16_t x = 0; x < W; x += 20) c.fillRect(x, 0, 1, H, 0x3A5A9A, 10);
  float t = now_ * 0.001f;
  uint32_t acc = scene_ < 0 ? CYAN : SCENE_ACCENT[scene_];
  if (scene_ >= 0 && prevScene_ >= 0 && trans_ < 1)
    acc = mixColor(SCENE_ACCENT[prevScene_], SCENE_ACCENT[scene_], trans_);
  c.glow(160 + 120 * sinf(t * 0.31f), 130 + 60 * cosf(t * 0.23f), 170, acc, 34);
  c.glow(160 - 110 * sinf(t * 0.19f + 1), 120 - 50 * sinf(t * 0.27f), 130, VIOLET, 22);
}

void Dashboard::drawTopBar(Canvas& c) {
  if (!c.rowsVisible(0, TOP_H + 1)) return;
  c.fillRect(0, 0, W, TOP_H, BAR_BG, 170);
  c.hGradientRect(0, TOP_H, W, 1, CYAN, VIOLET, 110);
  // travelling highlight on the divider
  float hx = fmodf(now_ * 0.09f, W + 120) - 60;
  for (int i = -50; i <= 50; i++)
    c.fillRect((int16_t)hx + i, TOP_H, 1, 1, 0xFFFFFF, (uint8_t)(200 * (1 - fabsf(i / 50.0f))));
  c.glow(hx, TOP_H, 9, CYAN, 90);

  // logo
  float cx = 13, cy = 11;
  c.triangle(cx - 6, cy, cx, cy - 6, cx + 6, cy, CYAN);
  c.triangle(cx - 6, cy, cx, cy + 6, cx + 6, cy, VIOLET);
  c.fillCircle(cx, cy, 1.8f, BAR_BG);
  int16_t x = 24 + c.text(F_SMALL, 24, vcenter(F_SMALL, 11), "NEXUS", TXT, 255, LEFT, 2);
  if (scene_ >= 0) {
    c.text(F_SMALL, x + 6, vcenter(F_SMALL, 11), "/", TXT3);
    c.text(F_SMALL, x + 14, vcenter(F_SMALL, 11), SCENE_NAMES[scene_], TXT2, 255, LEFT, 1);
  }

  // page indicator
  float base = 214 - (sceneCount() - 1) * 6.0f;
  for (int i = 0; i < sceneCount(); i++) {
    float on = 0;
    if (i == scene_) on = trans_;
    else if (i == prevScene_ && trans_ < 1) on = 1 - trans_;
    float w = 4 + 10 * on;
    float px = base + i * 12;
    c.roundRect(px - w / 2 + 2, 9, w, 4, 2, mixColor(TXT3, CYAN, on), mixColor(TXT3, CYAN, on), 255, 0, 0);
  }

  // clock + wifi
  int16_t cw = c.text(F_MONOB, 312, vcenter(F_MONOB, 11), s_.clock, TXT, 255, RIGHT);
  int bars = !s_.wifi ? 0 : s_.rssi > -55 ? 4 : s_.rssi > -65 ? 3 : s_.rssi > -75 ? 2 : 1;
  float wx = 312 - cw - 22;
  for (int i = 0; i < 4; i++) {
    float bh = 3 + i * 2.2f;
    c.roundRect(wx + i * 4, 16 - bh, 2.6f, bh, 1, i < bars ? CYAN : TXT3, i < bars ? CYAN : TXT3, 255, 0, 0);
  }
}

void Dashboard::drawTicker(Canvas& c) {
  if (!c.rowsVisible(TICK_Y, H - TICK_Y)) return;
  c.fillRect(0, TICK_Y, W, H - TICK_Y, BAR_BG, 200);
  c.hGradientRect(0, TICK_Y, W, 1, VIOLET, CYAN, 70);
  if (!m_.valid) return;

  // measure one run
  auto run = [&](int16_t x, bool draw) -> int16_t {
    int16_t p = x;
    char buf[24];
    int16_t ty = vcenter(F_MONO, TICK_Y + 10);
    for (int i = 0; i < m_.ncoins; i++) {
      const Coin& k = m_.coins[i];
      if (draw) c.fillCircle(p + 3, TICK_Y + 10, 2.5f, k.color);
      p += 10;
      p += (draw ? c.text(F_MONO, p, ty, k.sym, TXT) : Canvas::textWidth(F_MONO, k.sym)) + 6;
      fmtPrice(buf, shownPrice_[i], k.price < 1000);
      p += (draw ? c.text(F_MONO, p, ty, buf, TXT2) : Canvas::textWidth(F_MONO, buf)) + 6;
      if (draw) arrow(c, p, TICK_Y + 10, 6, k.change24 >= 0, trendColor(k.change24));
      p += 9;
      snprintf(buf, sizeof buf, "%.2f%%", fabsf(k.change24));
      p += (draw ? c.text(F_MONO, p, ty, buf, trendColor(k.change24)) : Canvas::textWidth(F_MONO, buf)) + 22;
    }
    return p - x;
  };
  int16_t rw = run(0, false);
  int16_t off = (int16_t)((uint32_t)(now_ * 0.035f) % (uint32_t)rw);
  for (int16_t x = -off; x < W; x += rw) run(x, true);
  // edge fades
  for (int i = 0; i < 16; i++) {
    uint8_t a = (uint8_t)(200 * (1 - i / 16.0f));
    c.fillRect(i, TICK_Y + 1, 1, H - TICK_Y - 1, BAR_BG, a);
    c.fillRect(W - 1 - i, TICK_Y + 1, 1, H - TICK_Y - 1, BAR_BG, a);
  }
}

// ---------------------------------------------------------------- scenes
void Dashboard::sceneBoot(Canvas& c, uint32_t t) {
  float ts = t * 0.001f;
  float cx = 160, cy = 100;
  c.glow(cx, cy, 90, CYAN, 50);
  c.ring(cx, cy, 44, 1, 0x2A3A5E, 255);
  float a0 = fmodf(ts * 220, 360);
  c.arc(cx, cy, 44, 4, a0, a0 + 90, CYAN);
  float a1 = fmodf(-ts * 140, 360) + 360;
  c.arc(cx, cy, 34, 3, a1, a1 + 60, VIOLET);
  c.arc(cx, cy, 34, 3, a1 + 180, a1 + 240, VIOLET);
  float s = 14 + 2 * sinf(ts * 4);
  c.triangle(cx - s, cy, cx, cy - s, cx + s, cy, CYAN);
  c.triangle(cx - s, cy, cx, cy + s, cx + s, cy, VIOLET);
  c.fillCircle(cx, cy, 4, BG_TOP);
  c.text(F_TITLE, 160, 158, "NEXUS", TXT, 255, CENTER, 6);
  c.text(F_SMALL, 160, 184, "CRYPTO  /  TECH  TERMINAL", TXT3, 255, CENTER, 1);
  c.text(F_MONO, 160, 206, status_, CYAN, 255, CENTER);
  for (int i = 0; i < 3; i++) {
    float p = 0.5f + 0.5f * sinf(ts * 6 - i * 0.9f);
    c.fillCircle(160 - 10 + i * 10, 226, 2.2f, CYAN, (uint8_t)(60 + 195 * p));
  }
}

void Dashboard::sceneFocus(Canvas& c, uint32_t t) {
  if (m_.ncoins < 1) return;
  const Coin& k = m_.coins[0];
  float ts = t * 0.001f;
  float in = easeOutCubic(t / 700.0f);
  char buf[32];

  // header
  c.glow(24, 44, 28, k.color, (uint8_t)(70 * in));
  c.fillCircle(24, 44, 13, k.color);
  c.fillRect(22, 34, 1, 3, 0xFFFFFF);
  c.fillRect(25, 34, 1, 3, 0xFFFFFF);
  c.fillRect(22, 51, 1, 3, 0xFFFFFF);
  c.fillRect(25, 51, 1, 3, 0xFFFFFF);
  c.text(F_H2, 24, vcenter(F_H2, 44), "B", 0xFFFFFF, 255, CENTER);
  c.text(F_H2, 44, 28, k.name, TXT);
  snprintf(buf, sizeof buf, "%s / USD", k.sym);
  c.text(F_SMALL, 44, 46, buf, TXT3, 255, LEFT, 1);

  // change pill
  pctText(buf, k.change24);
  uint32_t tc = trendColor(k.change24);
  int16_t tw = Canvas::textWidth(F_H2, buf);
  float pw = tw + 30, px = 312 - pw;
  float pulse = 0.5f + 0.5f * sinf(ts * 3);
  c.glow(px + pw / 2, 44, pw * 0.7f, tc, (uint8_t)(25 + 25 * pulse));
  c.roundRect(px, 33, pw, 22, 11, tc, tc, 38, tc, (uint8_t)(90 + 80 * pulse));
  arrow(c, px + 9, 44, 7, k.change24 >= 0, tc);
  c.text(F_H2, px + 20, vcenter(F_H2, 44), buf, tc);

  // big rolling price with flash
  float fl = flash_[0] * fmaxf(0, 1 - (now_ - flashAt_[0]) / 1200.0f);
  uint32_t pc = fl > 0 ? mixColor(TXT, UP, fl) : mixColor(TXT, DOWN, -fl);
  fmtPrice(buf, shownPrice_[0], true);
  char* dot = strrchr(buf, '.');
  char cents[8] = "";
  if (dot) { strcpy(cents, dot); *dot = 0; }
  int16_t py = 60 + (int16_t)((1 - in) * 10);
  c.setOpacity((uint8_t)(255 * in));
  int16_t x = 12 + c.text(F_HUGE, 12, py, "$", TXT2);
  x += 1 + c.text(F_HUGE, x + 1, py, buf, pc);
  c.text(F_TITLE, x + 2, py + F_HUGE.ascent - F_TITLE.ascent, cents, TXT3);
  c.setOpacity(255);

  // chips: LIVE + 7D
  bool blink = fmodf(ts, 1.2f) < 0.8f;
  c.roundRect(240, 70, 34, 16, 8, CARD_T, CARD_T, 220, CARD_S, 255);
  c.fillCircle(249, 78, 2.6f, DOWN, blink ? 255 : 70);
  if (blink) c.glow(249, 78, 7, DOWN, 90);
  c.text(F_SMALL, 255, vcenter(F_SMALL, 78), "LIVE", TXT2);
  c.roundRect(278, 70, 34, 16, 8, CYAN, CYAN, 40, CYAN, 140);
  c.text(F_SMALL, 295, vcenter(F_SMALL, 78), "7D", CYAN, 255, CENTER, 1);

  // chart
  float lo, hi;
  sparkRange(k, lo, hi);
  float pad = (hi - lo) * 0.12f;
  float vmin = lo - pad, vmax = hi + pad * 0.6f;
  const float gx = 10, gy = 98, gw = 262, gh = 84;
  for (int i = 0; i < 4; i++) {
    int16_t ly = (int16_t)(gy + gh * i / 3.0f);
    c.dashedHLine((int16_t)gx, ly, (int16_t)gw, 3, 4, 0x6A7FAE, 40);
    char lb[16];
    axisLabel(lb, vmax - (vmax - vmin) * i / 3.0f);
    c.text(F_MONO, 312, ly - 7, lb, TXT3, 255, RIGHT);
  }
  float reveal = easeOutCubic((t - 150) / 1500.0f);
  float ex = 0, ey = 0;
  c.areaChart(k.spark, k.nspark, gx, gy, gw, gh, vmin, vmax, reveal, tc, 90, 2.0f, &ex, &ey);
  if (reveal > 0) {
    float ph = fmodf(ts, 1.6f) / 1.6f;
    c.ring(ex, ey, 3 + 11 * ph, 1.4f, tc, (uint8_t)(200 * (1 - ph)));
    c.glow(ex, ey, 14, tc, 120);
    c.fillCircle(ex, ey, 3.6f, 0xFFFFFF);
    c.fillCircle(ex, ey, 2.0f, tc);
  }

  // stats
  const char* labels[] = {"24H HIGH", "24H LOW", "VOLUME"};
  for (int i = 0; i < 3; i++) {
    float sx = 12 + i * 102;
    float sa = clamp01((t - 500 - i * 120) / 400.0f);
    c.setOpacity((uint8_t)(255 * sa));
    c.text(F_SMALL, sx, 188, labels[i], TXT3, 255, LEFT, 1);
    if (i == 0) fmtPrice(buf, k.high24, false);
    else if (i == 1) fmtPrice(buf, k.low24, false);
    else { buf[0] = '$'; fmtCompact(buf + 1, k.volume); }
    c.text(F_MONOB, sx, 200, buf, i == 0 ? UP : (i == 1 ? DOWN : TXT));
  }
  c.setOpacity(255);
}

void Dashboard::sceneMarkets(Canvas& c, uint32_t t) {
  char buf[32];
  int16_t ox = c.originX();
  for (int i = 0; i < m_.ncoins && i < 6; i++) {
    const Coin& k = m_.coins[i];
    float lt = (float)t - i * 85.0f;
    float p = easeOutBack(lt / 550.0f);
    float op = clamp01(lt / 300.0f);
    if (op <= 0) continue;
    float x = 8 + (i % 2) * 156, y = 28 + (i / 2) * 64;
    c.setOrigin(ox, (int16_t)((1 - p) * 26));
    c.setOpacity((uint8_t)(255 * op));
    uint32_t tc = trendColor(k.change24);

    float fl = flash_[i] * fmaxf(0, 1 - (now_ - flashAt_[i]) / 1200.0f);
    uint32_t stroke = fl > 0 ? mixColor(CARD_S, UP, fl) : mixColor(CARD_S, DOWN, -fl);
    card(c, x, y, 148, 58, stroke);
    if (fl != 0) c.glow(x + 74, y + 29, 70, fl > 0 ? UP : DOWN, (uint8_t)(40 * fabsf(fl)));

    c.glow(x + 17, y + 17, 16, k.color, 60);
    c.fillCircle(x + 17, y + 17, 9, k.color);
    char l[2] = {k.sym[0], 0};
    c.text(F_SMALL, x + 17, vcenter(F_SMALL, y + 17), l, 0xFFFFFF, 255, CENTER);
    c.text(F_H2, x + 31, vcenter(F_H2, y + 17), k.sym, TXT);

    snprintf(buf, sizeof buf, "%.2f%%", fabsf(k.change24));
    int16_t w = c.text(F_SMALL, x + 139, vcenter(F_SMALL, y + 17), buf, tc, 255, RIGHT);
    arrow(c, x + 139 - w - 9, y + 17, 6, k.change24 >= 0, tc);

    fmtPrice(buf, shownPrice_[i], k.price < 1000);
    uint32_t pc = fl > 0 ? mixColor(TXT, UP, fl) : mixColor(TXT, DOWN, -fl);
    c.text(F_SMALL, x + 10, y + 32, "$", TXT3);
    c.text(F_MONOB, x + 17, y + 31, buf, pc);

    float lo, hi;
    sparkRange(k, lo, hi);
    float rv = easeOutCubic((lt - 200) / 900.0f);
    float ex, ey;
    c.areaChart(k.spark, k.nspark, x + 90, y + 32, 50, 18, lo, hi, rv, tc, 70, 1.5f, &ex, &ey);
    if (rv >= 1) c.fillCircle(ex, ey, 2, 0xFFFFFF);
  }
  c.setOrigin(ox, 0);
  c.setOpacity(255);
}

void Dashboard::sceneSentiment(Canvas& c, uint32_t t) {
  char buf[32];
  float in = easeOutCubic(t / 600.0f);
  // ---- fear & greed
  card(c, 8, 28, 148, 186);
  c.text(F_SMALL, 18, 36, "FEAR & GREED", TXT2, 255, LEFT, 1);
  c.text(F_SMALL, 146, 36, "INDEX", TXT3, 255, RIGHT, 1);
  const float gx = 82, gy = 128, gr = 52, th = 10;
  const uint32_t segC[5] = {0xFF4D6D, 0xFF8A3D, 0xFFD23F, 0xA3E635, 0x22E39B};
  float val = needle_ < 0 ? 0 : (needle_ > 100 ? 100 : needle_);
  float ang = -110 + 220 * val / 100;
  for (int i = 0; i < 5; i++) {
    float a0 = -110 + i * 44 + 2.5f, a1 = a0 + 39;
    c.arc(gx, gy, gr, th, a0, a1, segC[i], 55);
    float b1 = a1 < ang ? a1 : ang;
    if (b1 > a0) c.arc(gx, gy, gr, th, a0, b1, segC[i], 255);
  }
  int seg = (int)(val / 20.0001f);
  uint32_t vc = segC[seg];
  // needle
  const float D = 3.14159265f / 180;
  float nx = sinf(ang * D), ny = -cosf(ang * D);
  float tipx = gx + nx * (gr - 14), tipy = gy + ny * (gr - 14);
  c.glow(tipx, tipy, 16, vc, 90);
  c.triangle(gx - ny * 4, gy + nx * 4, gx + ny * 4, gy - nx * 4, tipx, tipy, TXT);
  c.fillCircle(gx, gy, 7, TXT);
  c.fillCircle(gx, gy, 3.5f, vc);
  c.text(F_SMALL, gx - gr * 0.94f - 2, gy + 20, "0", TXT3, 255, CENTER);
  c.text(F_SMALL, gx + gr * 0.94f + 2, gy + 20, "100", TXT3, 255, CENTER);

  snprintf(buf, sizeof buf, "%d", (int)lroundf(val));
  c.text(F_HUGE, gx, 140, buf, TXT, 255, CENTER);
  c.roundRect(gx - 40, 184, 80, 18, 9, vc, vc, 40, vc, 150);
  c.text(F_SMALL, gx, vcenter(F_SMALL, 193), m_.fngLabel, vc, 255, CENTER, 1);

  // ---- global market
  card(c, 164, 28, 148, 186);
  c.text(F_SMALL, 174, 36, "MARKET CAP", TXT2, 255, LEFT, 1);
  buf[0] = '$';
  fmtCompact(buf + 1, m_.totalCap);
  c.text(F_TITLE, 174, 50, buf, TXT);
  uint32_t tc = trendColor(m_.capChange);
  pctText(buf, m_.capChange);
  int16_t w = Canvas::textWidth(F_SMALL, buf);
  c.roundRect(302 - w - 16, 54, w + 16, 16, 8, tc, tc, 38, tc, 120);
  c.text(F_SMALL, 302 - 8, vcenter(F_SMALL, 62), buf, tc, 255, RIGHT);
  c.dashedHLine(174, 80, 128, 2, 3, CARD_S, 255);

  c.text(F_SMALL, 174, 88, "DOMINANCE", TXT2, 255, LEFT, 1);
  struct { const char* n; float v; uint32_t col; } rows[3] = {
      {"BTC", m_.btcDom, 0xF7931A}, {"ETH", m_.ethDom, 0x7C83FD}, {"ALT", 100 - m_.btcDom - m_.ethDom, CYAN}};
  for (int i = 0; i < 3; i++) {
    float ry = 104 + i * 26;
    float p = easeOutCubic((t - 200 - i * 140) / 900.0f);
    c.text(F_SMALL, 174, (int16_t)ry, rows[i].n, TXT);
    snprintf(buf, sizeof buf, "%.1f%%", rows[i].v * p);
    c.text(F_MONO, 302, (int16_t)ry - 1, buf, TXT2, 255, RIGHT);
    c.roundRect(174, ry + 14, 128, 5, 2.5f, 0x1C2741, 0x1C2741, 255, 0, 0);
    float bw = 128 * rows[i].v / 100 * p;
    if (bw > 5) {
      c.roundRect(174, ry + 14, bw, 5, 2.5f, rows[i].col, rows[i].col, 255, 0, 0);
      c.glow(174 + bw, ry + 16.5f, 10, rows[i].col, 110);
    }
  }
  c.text(F_SMALL, 174, 182, "24H VOLUME", TXT2, 255, LEFT, 1);
  buf[0] = '$';
  fmtCompact(buf + 1, m_.totalVol * in);
  c.text(F_MONOB, 174, 195, buf, TXT);
}

void Dashboard::sceneSystem(Canvas& c, uint32_t t) {
  char buf[32];
  card(c, 8, 28, 304, 84);
  struct { const char* n; float v; uint32_t col; } g[3] = {
      {"CPU 0", s_.cpu[0], CYAN},
      {"CPU 1", s_.cpu[1], VIOLET},
      {"HEAP", 1.0f - (float)s_.heapFree / (float)(s_.heapTotal ? s_.heapTotal : 1), UP}};
  for (int i = 0; i < 3; i++) {
    float cx = 60 + i * 100, cy = 62;
    float p = easeOutCubic((t - i * 120) / 1000.0f);
    float v = clamp01(g[i].v) * p;
    c.ring(cx, cy, 23, 6, 0x1C2741);
    c.glow(cx, cy, 40, g[i].col, (uint8_t)(30 * p));
    if (v > 0.005f) {
      c.arc(cx, cy, 23, 6, 0, 360 * v, g[i].col);
      const float D = 3.14159265f / 180;
      c.glow(cx + sinf(360 * v * D) * 23, cy - cosf(360 * v * D) * 23, 9, 0xFFFFFF, 120);
    }
    snprintf(buf, sizeof buf, "%d%%", (int)lroundf(v * 100));
    c.text(F_H2, cx, vcenter(F_H2, cy), buf, TXT, 255, CENTER);
    c.text(F_SMALL, cx, 93, g[i].n, TXT2, 255, CENTER, 1);
  }

  // rssi graph
  card(c, 8, 118, 170, 96);
  c.text(F_SMALL, 18, 126, "WIFI SIGNAL", TXT2, 255, LEFT, 1);
  snprintf(buf, sizeof buf, "%d dBm", s_.rssi);
  c.text(F_MONO, 168, 125, buf, CYAN, 255, RIGHT);
  for (int i = 0; i < 4; i++) c.dashedHLine(16, 146 + i * 18, 154, 2, 3, 0x6A7FAE, 30);
  float rv = easeOutCubic(t / 1200.0f);
  float ex, ey;
  c.areaChart(rssiHist_, NX_HIST, 16, 146, 154, 56, -95, -25, rv, CYAN, 80, 1.6f, &ex, &ey);
  if (rv >= 1) {
    float ph = fmodf(t * 0.001f, 1.2f) / 1.2f;
    c.ring(ex - 1, ey, 2 + 7 * ph, 1.2f, CYAN, (uint8_t)(200 * (1 - ph)));
    c.fillCircle(ex - 1, ey, 2.4f, 0xFFFFFF);
  }

  // info list
  card(c, 184, 118, 128, 96);
  uint32_t u = s_.uptimeS;
  char up[16], fps[16];
  snprintf(up, sizeof up, "%02u:%02u:%02u", (unsigned)(u / 3600 % 100), (unsigned)(u / 60 % 60), (unsigned)(u % 60));
  snprintf(fps, sizeof fps, "%.0f FPS", s_.fps);
  const char* lab[4] = {"UPTIME", "CHIP TEMP", "RENDER", "IP"};
  const char* val[4] = {up, "", fps, s_.ip};
  for (int i = 0; i < 4; i++) {
    float op = clamp01((t - 300 - i * 110) / 350.0f);
    c.setOpacity((uint8_t)(255 * op));
    int16_t cy = 130 + i * 23;
    if (i) c.dashedHLine(194, cy - 11, 108, 2, 3, CARD_S, 255);
    c.text(F_SMALL, 194, vcenter(F_SMALL, cy), lab[i], TXT3, 255, LEFT, 1);
    int16_t vy = vcenter(F_MONO, cy);
    if (i == 1) {
      int16_t w = c.text(F_MONO, 302, vy, "C", TXT, 255, RIGHT);
      c.ring(302 - w - 3, cy - 3, 1.5f, 1.1f, TXT);
      snprintf(buf, sizeof buf, "%.1f", s_.tempC);
      c.text(F_MONO, 302 - w - 6, vy, buf, TXT, 255, RIGHT);
    } else {
      c.text(F_MONO, 302, vy, val[i], i == 2 ? UP : TXT, 255, RIGHT);
    }
  }
  c.setOpacity(255);
}

// ---------------------------------------------------------------- bloom
namespace {
inline float hash1(int i) {
  uint32_t x = (uint32_t)i * 2654435761u;
  x ^= x >> 13; x *= 0x5bd1e995; x ^= x >> 15;
  return (x & 0xFFFF) / 65535.0f;
}
struct P2 { float x, y; };
inline P2 bez(P2 a, P2 b, P2 c, float t) {
  float u = 1 - t;
  return {u * u * a.x + 2 * u * t * b.x + t * t * c.x, u * u * a.y + 2 * u * t * b.y + t * t * c.y};
}
}  // namespace

void Dashboard::sceneBloom(Canvas& c, uint32_t t) {
  const float PI = 3.14159265f;
  float ts = t * 0.001f;
  float sway = sinf(ts * 1.1f);

  // grass
  for (int i = 0; i < 22; i++) {
    float bx = 6 + i * 14.6f + hash1(i) * 8;
    float bh = 14 + hash1(i + 50) * 22;
    float g = easeOutCubic((t - hash1(i + 9) * 400) / 700.0f);
    float tip = sinf(ts * 1.6f + i * 0.7f) * 5;
    c.triangle(bx - 3, 221, bx + 3, 221, bx + tip, 221 - bh * g, mixColor(0x0E5E3A, 0x2BD67B, hash1(i + 3)), 200);
  }

  // stem (quadratic bezier, grows on entry)
  float grow = easeOutCubic(t / 800.0f);
  P2 p0 = {160, 224}, p1 = {160 + 16 * sway, 168}, p2 = {160 + 22 * sinf(ts * 1.1f - 0.5f), 104};
  const int SEG = 18;
  P2 prev = p0;
  for (int i = 1; i <= SEG; i++) {
    float u = grow * i / SEG;
    P2 q = bez(p0, p1, p2, u);
    c.line(prev.x, prev.y, q.x, q.y, 4.2f - 1.8f * u, mixColor(0x12804A, 0x5EE08A, u));
    prev = q;
  }
  P2 head = bez(p0, p1, p2, grow);

  // leaves
  for (int s = 0; s < 2; s++) {
    float at = s ? 0.42f : 0.62f;
    if (grow < at) continue;
    float lg = easeOutBack((t - 350 - s * 200) / 700.0f);
    P2 b = bez(p0, p1, p2, at);
    float dir = s ? -1.0f : 1.0f;
    float ang = (s ? PI + 0.45f : -0.45f) + dir * 0.12f * sinf(ts * 1.3f + s);
    float L = 26 * lg;
    float cx = b.x + cosf(ang) * L * 0.9f, cy = b.y + sinf(ang) * L * 0.9f;
    c.ellipse(cx, cy, L, 8 * lg, ang, 0x0F6B3E, 0x7CF29A);
    c.line(b.x, b.y, b.x + cosf(ang) * L * 1.6f, b.y + sinf(ang) * L * 1.6f, 0.8f, 0xB8FFD0, 90);
  }
  if (grow < 0.98f) return;

  // flower head
  float bt = (float)t - 650;
  c.glow(head.x, head.y, 95, 0xEC4899, (uint8_t)(70 * clamp01(bt / 800.0f)));
  struct Layer { int n; float len, wid, rotSpeed, phase; uint32_t base, tip; int delay; };
  const Layer layers[3] = {
      {10, 54, 15, 0.12f, 0.0f, 0x5B21B6, 0xD946EF, 0},
      {10, 42, 13, -0.18f, PI / 10, 0xDB2777, 0xFDA4AF, 220},
      {7, 24, 9, 0.30f, 0.2f, 0xF97316, 0xFDE68A, 440},
  };
  for (int l = 0; l < 3; l++) {
    const Layer& L = layers[l];
    for (int i = 0; i < L.n; i++) {
      float p = easeOutBack((bt - L.delay - i * 45) / 900.0f);
      if (p <= 0) continue;
      float th = L.phase + ts * L.rotSpeed + i * 2 * PI / L.n;
      float breath = 1 + 0.05f * sinf(ts * 2.2f + i * 0.9f + l);
      float len = L.len * p * breath, wid = L.wid * p;
      float cx = head.x + cosf(th) * len * 0.5f, cy = head.y + sinf(th) * len * 0.5f;
      c.ellipse(cx, cy, len * 0.5f, wid * 0.5f, th, L.base, L.tip, 235);
      // highlight vein
      c.line(head.x + cosf(th) * len * 0.15f, head.y + sinf(th) * len * 0.15f,
             head.x + cosf(th) * len * 0.8f, head.y + sinf(th) * len * 0.8f, 0.8f, 0xFFFFFF, 40);
    }
  }

  // centre: phyllotaxis seeds
  float cp = easeOutBack((bt - 600) / 700.0f);
  if (cp > 0) {
    c.glow(head.x, head.y, 26 * cp, 0xFDE047, 140);
    c.fillCircle(head.x, head.y, 11 * cp, 0x7C2D12);
    const float GOLD = 137.508f * PI / 180;
    for (int k = 1; k < 44; k++) {
      float r = 1.55f * sqrtf((float)k) * cp;
      float a = k * GOLD + ts * 0.6f;
      float pulse = 0.5f + 0.5f * sinf(ts * 4 - k * 0.35f);
      c.fillCircle(head.x + cosf(a) * r, head.y + sinf(a) * r, 0.9f + 0.4f * pulse,
                   mixColor(0xF59E0B, 0xFFF7AE, pulse));
    }
  }

  // pollen / fireflies
  for (int i = 0; i < 22; i++) {
    float speed = 0.10f + hash1(i + 100) * 0.12f;
    float life = fmodf(ts * speed + hash1(i + 200), 1.0f);
    float px = head.x + (hash1(i + 300) - 0.5f) * 150 + sinf(ts * (0.8f + hash1(i)) + i) * 10;
    float py = head.y + 30 - life * 140;
    float fade = sinf(life * PI) * clamp01(bt / 1200.0f);
    uint32_t col = hash1(i + 400) < 0.5f ? 0xFDE047 : 0xF9A8D4;
    c.glow(px, py, 7, col, (uint8_t)(110 * fade));
    c.fillCircle(px, py, 1.1f, 0xFFFFFF, (uint8_t)(230 * fade));
  }

  // caption: flower mood follows the market
  if (m_.ncoins > 0) {
    float op = clamp01((bt - 900) / 500.0f);
    c.setOpacity((uint8_t)(255 * op));
    char buf[24];
    c.text(F_SMALL, 12, 30, "GROWING WITH", TXT3, 255, LEFT, 1);
    snprintf(buf, sizeof buf, "%s %s%.2f%%", m_.coins[0].sym, m_.coins[0].change24 >= 0 ? "+" : "",
             m_.coins[0].change24);
    c.text(F_MONOB, 12, 42, buf, trendColor(m_.coins[0].change24));
    c.text(F_SMALL, 308, 30, "FEAR & GREED", TXT3, 255, RIGHT, 1);
    snprintf(buf, sizeof buf, "%d", m_.fng);
    c.text(F_MONOB, 308, 42, buf, TXT, 255, RIGHT);
    c.setOpacity(255);
  }
}
