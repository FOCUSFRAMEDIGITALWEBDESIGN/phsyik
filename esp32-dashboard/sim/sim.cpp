// Desktop simulator: runs the exact NEXUS UI code with demo data and writes raw
// RGB24 frames (320x240) to stdout. tools/make_screenshots.py turns them into
// PNG screenshots, a GIF and an MP4.
//
//   g++ -O2 -std=c++17 -Ilib/nexus_ui sim/sim.cpp lib/nexus_ui/*.cpp -o build/sim
//   build/sim <fps> <durationMs> <sceneMs> > frames.rgb
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "dashboard.h"

static uint32_t seed = 1337;
static float rnd() { seed = seed * 1664525u + 1013904223u; return (seed >> 8) / 16777216.0f; }
static float gauss() { return (rnd() + rnd() + rnd() + rnd() - 2.0f) * 1.2f; }

struct Def { const char* sym; const char* name; uint32_t col; float price, chg, vol; };
static const Def DEFS[6] = {
    {"BTC", "Bitcoin", 0xF7931A, 104250.12f, 2.31f, 38.2e9f},
    {"ETH", "Ethereum", 0x7C83FD, 3871.40f, 3.84f, 19.6e9f},
    {"SOL", "Solana", 0x14F195, 212.37f, -1.92f, 4.1e9f},
    {"XRP", "XRP", 0x2FA8F5, 2.4127f, 5.12f, 6.3e9f},
    {"ADA", "Cardano", 0x3468D1, 0.9812f, -0.84f, 1.2e9f},
    {"DOGE", "Dogecoin", 0xC9A633, 0.3794f, 1.27f, 2.7e9f},
};

static void makeCoin(Coin& k, const Def& d) {
  memset(&k, 0, sizeof k);
  strcpy(k.sym, d.sym);
  strcpy(k.name, d.name);
  k.color = d.col;
  k.price = d.price;
  k.change24 = d.chg;
  k.volume = d.vol;
  k.nspark = NX_SPARK;
  // random walk backwards from the current price with a trend
  float v = d.price, vol = d.price * 0.0065f;
  float drift = d.price * d.chg / 100.0f / 24.0f * 0.6f;
  for (int i = NX_SPARK - 1; i >= 0; i--) {
    k.spark[i] = v;
    float wave = sinf(i * 0.11f) * vol * 0.6f;
    v -= drift + gauss() * vol + wave * 0.15f;
  }
  float hi = 0, lo = 1e30f;
  for (int i = NX_SPARK - 24; i < NX_SPARK; i++) {
    if (k.spark[i] > hi) hi = k.spark[i];
    if (k.spark[i] < lo) lo = k.spark[i];
  }
  k.high24 = hi * 1.002f;
  k.low24 = lo * 0.998f;
}

int main(int argc, char** argv) {
  float fps = argc > 1 ? atof(argv[1]) : 30;
  uint32_t dur = argc > 2 ? atoi(argv[2]) : 30000;
  uint32_t sceneMs = argc > 3 ? atoi(argv[3]) : 7000;
  const uint32_t BOOT_MS = 2600;

  static uint16_t fb[320 * 240];
  static uint8_t rgb[320 * 240 * 3];
  Canvas canvas(fb, 320, 240, 240);
  Dashboard dash;
  dash.setSceneDuration(sceneMs);

  MarketData m;
  m.ncoins = 6;
  for (int i = 0; i < 6; i++) makeCoin(m.coins[i], DEFS[i]);
  m.totalCap = 3.62e12f;
  m.capChange = 2.14f;
  m.totalVol = 142.6e9f;
  m.btcDom = 57.3f;
  m.ethDom = 12.8f;
  m.fng = 72;
  strcpy(m.fngLabel, "GREED");
  m.valid = true;

  SysInfo s;
  s.wifi = true;
  strcpy(s.ip, "192.168.1.42");
  strcpy(s.ssid, "NEXUS-LAB");
  s.heapTotal = 327680;

  bool sent = false;
  uint32_t nextTick = BOOT_MS + 1800;
  int frames = (int)(dur / 1000.0f * fps);
  for (int f = 0; f < frames; f++) {
    uint32_t now = (uint32_t)(f * 1000.0f / fps) + 1;
    float ts = now / 1000.0f;

    if (now < 1200) dash.setStatus("CONNECTING TO WIFI...");
    else if (now < BOOT_MS) dash.setStatus("SYNCING MARKETS...");
    if (!sent && now >= BOOT_MS) { dash.setMarket(m, now); sent = true; }
    if (sent && now >= nextTick) {  // simulated live price ticks
      nextTick += 2300;
      for (int i = 0; i < 6; i++) {
        if (rnd() < 0.45f) continue;
        Coin& k = m.coins[i];
        float d = k.price * gauss() * 0.0012f + k.price * 0.0003f;
        k.price += d;
        memmove(k.spark, k.spark + 1, sizeof(float) * (NX_SPARK - 1));
        k.spark[NX_SPARK - 1] = k.price;
      }
      dash.setMarket(m, now);
    }

    s.cpu[0] = 0.22f + 0.12f * sinf(ts * 0.9f) + 0.05f * sinf(ts * 3.1f);
    s.cpu[1] = 0.61f + 0.09f * sinf(ts * 1.3f);
    s.heapFree = 148000 + (uint32_t)(9000 * sinf(ts * 0.5f));
    s.rssi = (int)(-58 + 6 * sinf(ts * 0.7f) + 3 * sinf(ts * 2.3f));
    s.tempC = 46.8f + 0.6f * sinf(ts * 0.2f);
    s.uptimeS = 2 * 3600 + 14 * 60 + 7 + (uint32_t)ts;
    s.fps = 31 + 1.5f * sinf(ts);
    int mins = 21 * 60 + 37 + (int)(ts / 60);
    snprintf(s.clock, sizeof s.clock, "%02d:%02d", (mins / 60) % 24, mins % 60);
    dash.setSys(s);

    dash.update(now);
    canvas.beginStrip(0);
    dash.render(canvas);

    for (int i = 0; i < 320 * 240; i++) {
      uint16_t p = fb[i];
      uint8_t r = (p >> 11) & 31, g = (p >> 5) & 63, b = p & 31;
      rgb[i * 3] = (r << 3) | (r >> 2);
      rgb[i * 3 + 1] = (g << 2) | (g >> 4);
      rgb[i * 3 + 2] = (b << 3) | (b >> 2);
    }
    fwrite(rgb, 1, sizeof rgb, stdout);
  }
  return 0;
}
