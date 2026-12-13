// NEXUS - animated crypto / tech dashboard for 320x240 displays.
// Platform independent: feed it data + time, it renders into a Canvas strip.
#pragma once
#include <stdint.h>
#include "gfx.h"

#define NX_MAX_COINS 6
#define NX_SPARK 168   // CoinGecko 7d sparkline = 168 hourly points
#define NX_HIST 96

struct Coin {
  char sym[8];
  char name[16];
  uint32_t color;
  float price, change24, high24, low24, volume;
  float spark[NX_SPARK];
  int nspark;
};

struct MarketData {
  Coin coins[NX_MAX_COINS];
  int ncoins = 0;
  float totalCap = 0, capChange = 0, totalVol = 0;
  float btcDom = 0, ethDom = 0;
  int fng = 50;
  char fngLabel[20] = "Neutral";
  bool valid = false;
};

struct SysInfo {
  float cpu[2] = {0, 0};      // 0..1
  uint32_t heapFree = 0, heapTotal = 1;
  int rssi = -60;
  float tempC = 0;
  uint32_t uptimeS = 0;
  float fps = 0;
  char ip[16] = "-";
  char ssid[24] = "-";
  char clock[8] = "--:--";
  char date[12] = "";
  bool wifi = false;
};

class Dashboard {
 public:
  Dashboard();
  void setMarket(const MarketData& m, uint32_t nowMs);
  void setSys(const SysInfo& s);
  void setStatus(const char* s);           // boot screen status line
  void setSceneDuration(uint32_t ms) { sceneDur_ = ms; }
  void gotoScene(int idx, uint32_t nowMs);
  void update(uint32_t nowMs);              // once per frame
  void render(Canvas& c);                   // once per strip
  int sceneCount() const { return 5; }

 private:
  MarketData m_;
  SysInfo s_;
  char status_[40];
  uint32_t now_ = 0, sceneStart_ = 0, sceneDur_ = 9000, lastMarketMs_ = 0;
  int scene_ = -1, prevScene_ = -1;         // -1 = boot
  uint32_t transStart_ = 0;
  float trans_ = 1;                         // 0..1 transition progress
  float shownPrice_[NX_MAX_COINS];
  float flash_[NX_MAX_COINS];               // +1 up / -1 down, decays
  uint32_t flashAt_[NX_MAX_COINS];
  float needle_ = 0, needleVel_ = 0;
  float rssiHist_[NX_HIST];
  float cpuHist_[NX_HIST];
  int histN_ = 0;
  uint32_t lastHist_ = 0, lastUpdate_ = 0;
  uint16_t bgRows_[240];

  void drawBackground(Canvas& c);
  void drawTopBar(Canvas& c);
  void drawTicker(Canvas& c);
  void drawScene(Canvas& c, int idx, uint32_t t, int16_t dx);
  void sceneBoot(Canvas& c, uint32_t t);
  void sceneFocus(Canvas& c, uint32_t t);
  void sceneMarkets(Canvas& c, uint32_t t);
  void sceneSentiment(Canvas& c, uint32_t t);
  void sceneSystem(Canvas& c, uint32_t t);
  void sceneBloom(Canvas& c, uint32_t t);
  uint32_t sceneT() const;
};

// formatting helpers
void fmtPrice(char* out, float v, bool withCents = true);
void fmtCompact(char* out, float v);   // 3.62T / 38.2B / 512M
