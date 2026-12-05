#!/usr/bin/env python3
"""Memecoin-Scanner (Solana) auf Basis der FomoScan API.

Bewertet Trending-Coins nach Liquiditaet, Volumen, Preistrend und
Trader-Callouts und gibt pro Coin KAUFEN / BEOBACHTEN / NICHT KAUFEN aus.

KEINE Finanzberatung. Holder-Verteilung, Dev-Wallets, Bundles und
Mint/Freeze-Authority liefert die API nicht -> immer selbst in Axiom pruefen!

Nutzung:
  export FOMOSCAN_API_KEY=fsk_live_...   (lokal noetig)
  python3 scanner.py            # einmal scannen
  python3 scanner.py --loop 60  # alle 60 Sekunden
  python3 scanner.py --top 10   # nur die ersten 10 Trending-Coins
"""
import argparse, json, os, sys, time, urllib.request
from datetime import datetime

API = "https://api.fomoscan.sh"
KEY = os.environ.get("FOMOSCAN_API_KEY", "")


def get(path):
    req = urllib.request.Request(API + path)
    if KEY:
        req.add_header("Authorization", "Bearer " + KEY)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def callout_stats(addr):
    """Auswertung der Trader-Posts der letzten Stunde."""
    try:
        items = get(f"/v2/thesis/token/{addr}").get("items", [])
    except Exception:
        return None
    now = time.time() * 1000
    recent = [i for i in items if now - (i.get("fomoCreatedAt") or 0) < 3600_000]
    authors = {i.get("authorId") for i in recent}
    holding = [i for i in recent if (i.get("holdingsUsd") or 0) > 50]
    winners = [i for i in recent if (i.get("pnl") or 0) > 0]
    devs = [i for i in recent if i.get("authorIsDev")]
    return {
        "posts_1h": len(recent),
        "traders_1h": len(authors),
        "holding_pct": len(holding) / len(recent) * 100 if recent else 0,
        "winners_pct": len(winners) / len(recent) * 100 if recent else 0,
        "dev_posts": len(devs),
    }


def score(e, tok, cs):
    mc = e.get("marketCap") or 0
    liq = e.get("liquidity") or 0
    vol = e.get("volume") or 0
    chg = (tok or {}).get("priceChange24h")
    pts, why, stop = 0, [], []

    liq_pct = liq / mc * 100 if mc else 0
    vm = vol / mc if mc else 0

    # harte Ausschluesse
    if liq < 25_000:
        stop.append(f"Liquiditaet nur {liq/1e3:.0f}k$")
    if liq_pct < 3:
        stop.append(f"Liquiditaet nur {liq_pct:.1f}% vom MC")
    if vm > 6:
        stop.append(f"Volumen {vm:.1f}x MC -> ueberhitzt")
    if chg is not None and chg < -50:
        stop.append(f"24h {chg:.0f}% -> faellt stark")
    if cs and cs["dev_posts"] > 0:
        stop.append("Dev pusht selbst")

    # Punkte
    if liq_pct >= 10: pts += 2; why.append(f"Liq {liq_pct:.0f}% vom MC")
    elif liq_pct >= 5: pts += 1
    if 0.8 <= vm <= 4: pts += 2; why.append(f"gesundes Volumen {vm:.1f}x")
    elif vm < 0.2: pts -= 1; why.append("kaum Handel")
    if mc and mc < 2_000_000: pts += 1; why.append("MC < 2 Mio")
    if chg is not None:
        if 0 < chg <= 150: pts += 1; why.append(f"24h +{chg:.0f}%")
        elif chg > 300: pts -= 1; why.append(f"24h +{chg:.0f}% (schon gepumpt)")
        elif chg < -20: pts -= 1; why.append(f"24h {chg:.0f}%")
    if cs:
        if cs["traders_1h"] >= 5: pts += 1; why.append(f"{cs['traders_1h']} Trader posten (1h)")
        if cs["posts_1h"] >= 5 and cs["holding_pct"] >= 60: pts += 1; why.append(f"{cs['holding_pct']:.0f}% der Poster halten noch")
        elif cs["posts_1h"] >= 5 and cs["holding_pct"] < 30: pts -= 1; why.append("Poster sind schon raus")

    if stop:
        verdict = "NICHT KAUFEN"
    elif pts >= 6:
        verdict = "KAUFEN*"
    elif pts >= 3:
        verdict = "BEOBACHTEN"
    else:
        verdict = "NICHT KAUFEN"
    return verdict, pts, stop or why


def scan(top):
    board = get("/v2/leaderboard/tokens/trending")["entries"][:top]
    rows = []
    for e in board:
        addr = e["id"]
        try:
            tok = get(f"/v2/token/{addr}").get("token")
        except Exception:
            tok = None
        cs = callout_stats(addr)
        v, p, reasons = score(e, tok, cs)
        rows.append((v, p, e, reasons))
    order = {"KAUFEN*": 0, "BEOBACHTEN": 1, "NICHT KAUFEN": 2}
    rows.sort(key=lambda r: (order[r[0]], -r[1]))

    print(f"\n=== Scan {datetime.now():%H:%M:%S} ===")
    for v, p, e, reasons in rows:
        print(f"{v:13} [{p:+d}] {e['handle'][:12]:12} MC {(e.get('marketCap') or 0)/1e3:7.0f}k  {e['id']}")
        print(f"{'':16}- " + "; ".join(reasons))
    print("\n* KAUFEN heisst nur: Zahlen sehen gut aus. Vorher in Axiom pruefen:")
    print("  Top10-Holder < 25%, keine Dev/Bundle-Wallets, Mint+Freeze aus. Kleiner Einsatz, Stop-Loss!")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--loop", type=int, default=0, help="Sekunden zwischen Scans")
    ap.add_argument("--top", type=int, default=25)
    a = ap.parse_args()
    while True:
        try:
            scan(a.top)
        except Exception as ex:
            print("Fehler:", ex, file=sys.stderr)
        if not a.loop:
            break
        time.sleep(a.loop)
