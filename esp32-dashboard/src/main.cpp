// NEXUS - animated crypto / tech dashboard for ESP32 + 320x240 SPI TFT.
//
// Core 1: renders the UI in 48-line strips and streams them to the display via
//         DMA (double buffered: render strip N+1 while strip N is transferred).
// Core 0: WiFi + HTTPS fetches (CoinGecko markets/global, alternative.me F&G).
#include <Arduino.h>
#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <TFT_eSPI.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <esp_freertos_hooks.h>
#include <time.h>

#if __has_include("secrets.h")
#include "secrets.h"
#else
#warning "src/secrets.h missing - using secrets.example.h (copy & edit it!)"
#include "secrets.example.h"
#endif

#include "dashboard.h"

static const int16_t SCR_W = 320, SCR_H = 240, STRIP_H = 48;
static const uint32_t FETCH_INTERVAL_MS = 60000;

TFT_eSPI tft;
static uint16_t* stripBuf[2];
static Canvas* canvas[2];
static Dashboard dash;

static SemaphoreHandle_t dataMutex;
static MarketData shared;           // written by net task
static volatile bool sharedNew = false;
static volatile uint32_t netStatus = 0;  // 0 wifi, 1 syncing, 2 ok, 3 error

// --------------------------------------------------------------- CPU load
static volatile uint32_t idleCount[2] = {0, 0};
static uint32_t idleMax[2] = {1, 1};
static bool idleHook0() { idleCount[0]++; return false; }
static bool idleHook1() { idleCount[1]++; return false; }

// --------------------------------------------------------------- helpers
struct CoinStyle { const char* sym; uint32_t color; };
static const CoinStyle STYLES[] = {
    {"BTC", 0xF7931A}, {"ETH", 0x7C83FD}, {"SOL", 0x14F195}, {"XRP", 0x2FA8F5}, {"ADA", 0x3468D1},
    {"DOGE", 0xC9A633}, {"BNB", 0xF3BA2F}, {"DOT", 0xE6007A}, {"LINK", 0x2A5ADA}, {"AVAX", 0xE84142},
    {"TRX", 0xEF0027}, {"LTC", 0xA6A9AA}, {"TON", 0x0098EA}, {"SHIB", 0xFFA409}, {"SUI", 0x4DA2FF},
};
static uint32_t coinColor(const char* sym) {
  for (auto& s : STYLES)
    if (!strcasecmp(s.sym, sym)) return s.color;
  return 0x22D3EE;
}

static bool httpGetJson(const String& url, JsonDocument& doc, JsonDocument* filter) {
  WiFiClientSecure client;
  client.setInsecure();  // public market data only; no credentials are sent
  HTTPClient http;
  http.useHTTP10(true);  // no chunked encoding -> stream straight into ArduinoJson
  http.setTimeout(12000);
  if (!http.begin(client, url)) return false;
  http.addHeader("Accept", "application/json");
  if (strlen(COINGECKO_API_KEY) && url.indexOf("coingecko") >= 0)
    http.addHeader("x-cg-demo-api-key", COINGECKO_API_KEY);
  int code = http.GET();
  bool ok = false;
  if (code == 200) {
    DeserializationError err = filter
        ? deserializeJson(doc, http.getStream(), DeserializationOption::Filter(*filter))
        : deserializeJson(doc, http.getStream());
    ok = !err;
    if (err) Serial.printf("[net] json error %s\n", err.c_str());
  } else {
    Serial.printf("[net] HTTP %d for %s\n", code, url.c_str());
  }
  http.end();
  return ok;
}

static bool fetchMarkets(MarketData& m) {
  JsonDocument filter;
  JsonObject f = filter[0].to<JsonObject>();
  for (const char* k : {"id", "symbol", "name", "current_price", "price_change_percentage_24h", "high_24h",
                        "low_24h", "total_volume"})
    f[k] = true;
  f["sparkline_in_7d"]["price"] = true;

  JsonDocument doc;
  String url = String("https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&sparkline=true&ids=") +
               COIN_IDS;
  if (!httpGetJson(url, doc, &filter)) return false;

  // keep the order given in COIN_IDS
  String ids = String(COIN_IDS) + ",";
  int n = 0, start = 0;
  while (n < NX_MAX_COINS && start < (int)ids.length()) {
    int comma = ids.indexOf(',', start);
    String id = ids.substring(start, comma);
    start = comma + 1;
    for (JsonObject o : doc.as<JsonArray>()) {
      if (id != o["id"].as<const char*>()) continue;
      Coin& k = m.coins[n++];
      String sym = o["symbol"].as<String>();
      sym.toUpperCase();
      strlcpy(k.sym, sym.c_str(), sizeof k.sym);
      strlcpy(k.name, o["name"] | "", sizeof k.name);
      k.color = coinColor(k.sym);
      k.price = o["current_price"] | 0.0f;
      k.change24 = o["price_change_percentage_24h"] | 0.0f;
      k.high24 = o["high_24h"] | k.price;
      k.low24 = o["low_24h"] | k.price;
      k.volume = o["total_volume"] | 0.0f;
      JsonArray sp = o["sparkline_in_7d"]["price"];
      int cnt = sp.size(), j = 0;
      for (int i = (cnt > NX_SPARK ? cnt - NX_SPARK : 0); i < cnt; i++) k.spark[j++] = sp[i] | k.price;
      k.nspark = j;
      if (k.nspark < 2) { k.spark[0] = k.spark[1] = k.price; k.nspark = 2; }
      break;
    }
  }
  m.ncoins = n;
  return n > 0;
}

static bool fetchGlobal(MarketData& m) {
  JsonDocument filter;
  filter["data"]["total_market_cap"]["usd"] = true;
  filter["data"]["total_volume"]["usd"] = true;
  filter["data"]["market_cap_percentage"]["btc"] = true;
  filter["data"]["market_cap_percentage"]["eth"] = true;
  filter["data"]["market_cap_change_percentage_24h_usd"] = true;
  JsonDocument doc;
  if (!httpGetJson("https://api.coingecko.com/api/v3/global", doc, &filter)) return false;
  JsonObject d = doc["data"];
  m.totalCap = d["total_market_cap"]["usd"] | 0.0f;
  m.totalVol = d["total_volume"]["usd"] | 0.0f;
  m.btcDom = d["market_cap_percentage"]["btc"] | 0.0f;
  m.ethDom = d["market_cap_percentage"]["eth"] | 0.0f;
  m.capChange = d["market_cap_change_percentage_24h_usd"] | 0.0f;
  return true;
}

static bool fetchFearGreed(MarketData& m) {
  JsonDocument doc;
  if (!httpGetJson("https://api.alternative.me/fng/?limit=1", doc, nullptr)) return false;
  m.fng = atoi(doc["data"][0]["value"] | "50");
  String lbl = doc["data"][0]["value_classification"] | "Neutral";
  lbl.toUpperCase();
  strlcpy(m.fngLabel, lbl.c_str(), sizeof m.fngLabel);
  return true;
}

// --------------------------------------------------------------- network task (core 0)
static void netTask(void*) {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) vTaskDelay(pdMS_TO_TICKS(200));
  configTzTime(TZ_INFO, "pool.ntp.org", "time.google.com");

  MarketData m;  // keeps previous values if a single request fails
  for (;;) {
    if (WiFi.status() != WL_CONNECTED) {
      netStatus = 0;
      WiFi.reconnect();
      vTaskDelay(pdMS_TO_TICKS(2000));
      continue;
    }
    if (netStatus != 2) netStatus = 1;
    bool ok = fetchMarkets(m);
    fetchGlobal(m);
    fetchFearGreed(m);
    if (ok) {
      m.valid = true;
      xSemaphoreTake(dataMutex, portMAX_DELAY);
      shared = m;
      sharedNew = true;
      xSemaphoreGive(dataMutex);
      netStatus = 2;
    } else if (netStatus != 2) {
      netStatus = 3;
    }
    vTaskDelay(pdMS_TO_TICKS(ok ? FETCH_INTERVAL_MS : 10000));
  }
}

// --------------------------------------------------------------- setup / loop
void setup() {
  Serial.begin(115200);
  tft.init();
  tft.setRotation(1);  // landscape 320x240
  tft.fillScreen(TFT_BLACK);
  tft.initDMA();
  tft.setSwapBytes(false);  // the canvas already stores big-endian RGB565

  for (int i = 0; i < 2; i++) {
    stripBuf[i] = (uint16_t*)heap_caps_malloc(SCR_W * STRIP_H * 2, MALLOC_CAP_DMA | MALLOC_CAP_8BIT);
    canvas[i] = new Canvas(stripBuf[i], SCR_W, SCR_H, STRIP_H);
  }
  dataMutex = xSemaphoreCreateMutex();
  esp_register_freertos_idle_hook_for_cpu(idleHook0, 0);
  esp_register_freertos_idle_hook_for_cpu(idleHook1, 1);
  xTaskCreatePinnedToCore(netTask, "net", 12288, nullptr, 1, nullptr, 0);
  dash.setSceneDuration(9000);
}

static void updateSys(SysInfo& s, float fps) {
  static uint32_t lastIdle = 0;
  uint32_t now = millis();
  if (now - lastIdle >= 1000) {
    lastIdle = now;
    for (int c = 0; c < 2; c++) {
      uint32_t n = idleCount[c];
      idleCount[c] = 0;
      if (n > idleMax[c]) idleMax[c] = n;
      s.cpu[c] = 1.0f - (float)n / idleMax[c];
    }
    s.heapFree = ESP.getFreeHeap();
    s.heapTotal = ESP.getHeapSize();
    s.tempC = temperatureRead();
    s.rssi = WiFi.RSSI();
    s.wifi = WiFi.status() == WL_CONNECTED;
    strlcpy(s.ip, WiFi.localIP().toString().c_str(), sizeof s.ip);
    strlcpy(s.ssid, WiFi.SSID().c_str(), sizeof s.ssid);
  }
  s.uptimeS = now / 1000;
  s.fps = fps;
  struct tm ti;
  if (getLocalTime(&ti, 0)) strftime(s.clock, sizeof s.clock, "%H:%M", &ti);
}

void loop() {
  static SysInfo sys;
  static float fps = 0;
  static uint32_t lastFrame = micros();
  uint32_t nowMs = millis();

  if (sharedNew && xSemaphoreTake(dataMutex, 0) == pdTRUE) {
    static MarketData local;
    local = shared;
    sharedNew = false;
    xSemaphoreGive(dataMutex);
    dash.setMarket(local, nowMs);
  }
  static const char* const STATUS[] = {"CONNECTING TO WIFI...", "SYNCING MARKETS...", "ONLINE",
                                       "API ERROR - RETRYING..."};
  dash.setStatus(STATUS[netStatus]);
  updateSys(sys, fps);
  dash.setSys(sys);
  dash.update(nowMs);

  tft.startWrite();
  int b = 0;
  for (int16_t y = 0; y < SCR_H; y += STRIP_H, b ^= 1) {
    canvas[b]->beginStrip(y);
    dash.render(*canvas[b]);
    tft.dmaWait();  // previous strip (other buffer) finished?
    tft.pushImageDMA(0, y, SCR_W, STRIP_H, stripBuf[b]);
  }
  tft.dmaWait();
  tft.endWrite();

  uint32_t t = micros();
  float inst = 1e6f / (float)(t - lastFrame);
  lastFrame = t;
  fps = fps == 0 ? inst : fps * 0.9f + inst * 0.1f;
}
