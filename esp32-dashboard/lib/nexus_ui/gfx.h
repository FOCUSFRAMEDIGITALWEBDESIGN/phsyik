// NEXUS UI - tiny anti-aliased RGB565 renderer.
//
// Everything is drawn into a horizontal *strip* of the screen (e.g. 320x48).
// The scene is rendered once per strip, so a full 320x240 frame never has to
// fit in RAM at once (ESP32 without PSRAM). The same code renders the desktop
// simulator used for the screenshots, with a single full-height strip.
#pragma once
#include <stdint.h>
#include <stddef.h>

#ifndef GFX_SWAP_BYTES
#define GFX_SWAP_BYTES 0   // 1 = store big-endian RGB565 (ready for SPI DMA)
#endif

struct GfxGlyph {
  uint32_t offset;
  uint8_t w, h;
  int8_t xo, yo;  // offset of bitmap from pen position / baseline
  uint8_t adv;
};

struct GfxFont {
  const uint8_t* bits;  // 4bpp, two pixels per byte, high nibble first
  const GfxGlyph* glyphs;
  uint8_t first, last;
  uint8_t ascent, descent;
};

enum Align : uint8_t { LEFT = 0, CENTER = 1, RIGHT = 2 };

static inline uint32_t rgb(uint8_t r, uint8_t g, uint8_t b) {
  return ((uint32_t)r << 16) | ((uint32_t)g << 8) | b;
}
uint32_t mixColor(uint32_t a, uint32_t b, float t);

class Canvas {
 public:
  Canvas(uint16_t* buf, int16_t screenW, int16_t screenH, int16_t stripH);

  // Start rendering the strip that begins at screen row y0.
  void beginStrip(int16_t y0);
  int16_t width() const { return sw_; }
  int16_t height() const { return sh_; }
  int16_t stripY() const { return y0_; }
  int16_t stripH() const { return h_; }
  uint16_t* buffer() { return buf_; }

  // Translation & clipping (clip rect given in current local coords).
  void setOrigin(int16_t ox, int16_t oy) { ox_ = ox; oy_ = oy; }
  int16_t originX() const { return ox_; }
  int16_t originY() const { return oy_; }
  void setClip(int16_t x, int16_t y, int16_t w, int16_t h);
  void resetClip();
  // Fast reject: does the local-coord row range touch this strip?
  bool rowsVisible(int16_t y, int16_t h) const;

  // Global opacity multiplier (0..255) for fades.
  void setOpacity(uint8_t a) { opacity_ = a; eff_ = (uint16_t)a * master_ / 255; }
  uint8_t opacity() const { return opacity_; }
  // Master opacity, multiplied on top of setOpacity() (used for scene fades).
  void setMasterOpacity(uint8_t a) { master_ = a; setOpacity(opacity_); }

  // ---- primitives (local coords, colours 0xRRGGBB, alpha 0..255) ----
  void fillScreenRows(const uint16_t* rowColors565);  // per-row background
  void fillRect(int16_t x, int16_t y, int16_t w, int16_t h, uint32_t c, uint8_t a = 255);
  void hGradientRect(int16_t x, int16_t y, int16_t w, int16_t h, uint32_t c0, uint32_t c1, uint8_t a = 255);
  void roundRect(float x, float y, float w, float h, float r,
                 uint32_t fillTop, uint32_t fillBot, uint8_t fillA,
                 uint32_t stroke, uint8_t strokeA, float strokeW = 1.0f);
  void fillCircle(float cx, float cy, float r, uint32_t c, uint8_t a = 255);
  void ring(float cx, float cy, float r, float thick, uint32_t c, uint8_t a = 255);
  // Arc, degrees: 0 = 12 o'clock, clockwise. Round caps.
  void arc(float cx, float cy, float r, float thick, float deg0, float deg1, uint32_t c, uint8_t a = 255);
  void glow(float cx, float cy, float r, uint32_t c, uint8_t a);
  // Rotated ellipse (rad), colour fades from cBase (at -rx end) to cTip (at +rx end).
  void ellipse(float cx, float cy, float rx, float ry, float rot, uint32_t cBase, uint32_t cTip, uint8_t a = 255);
  void line(float x0, float y0, float x1, float y1, float w, uint32_t c, uint8_t a = 255);
  void triangle(float x0, float y0, float x1, float y1, float x2, float y2, uint32_t c, uint8_t a = 255);
  void dashedHLine(int16_t x, int16_t y, int16_t w, int16_t dash, int16_t gap, uint32_t c, uint8_t a);

  // Area chart with gradient fill, glow and progressive reveal (0..1).
  void areaChart(const float* v, int n, float x, float y, float w, float h, float vmin, float vmax,
                 float reveal, uint32_t lineC, uint8_t fillA, float lineW = 2.0f,
                 float* endX = nullptr, float* endY = nullptr);

  // Text: y is the TOP of the line box. Returns advance width.
  int16_t text(const GfxFont& f, int16_t x, int16_t y, const char* s, uint32_t c, uint8_t a = 255,
               Align al = LEFT, int8_t tracking = 0);
  static int16_t textWidth(const GfxFont& f, const char* s, int8_t tracking = 0);

  inline void blend(int16_t sx, int16_t sy, uint32_t c, uint16_t a);  // screen coords, no clip

 private:
  uint16_t* buf_;
  int16_t sw_, sh_, h_, y0_ = 0;
  int16_t ox_ = 0, oy_ = 0;
  int16_t cx0_, cy0_, cx1_, cy1_;  // clip in screen coords, exclusive max
  uint8_t opacity_ = 255, master_ = 255;
  uint16_t eff_ = 255;
  bool bbox(float x0, float y0, float x1, float y1, int16_t& ix0, int16_t& iy0, int16_t& ix1, int16_t& iy1) const;
  uint16_t cov(float c, uint8_t a) const;
};

// ---- easing ----
float clamp01(float t);
float easeOutCubic(float t);
float easeInOutCubic(float t);
float easeOutBack(float t);
float easeOutElastic(float t);
