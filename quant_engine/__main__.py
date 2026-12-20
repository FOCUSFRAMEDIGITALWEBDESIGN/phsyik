"""Command line interface.

    python -m quant_engine download              # fetch & normalise all data
    python -m quant_engine studies [--only noise_band] [--instruments SPX500 NDX100]
    python -m quant_engine daily-studies
    python -m quant_engine scan SYMBOL [...]      # conditional-probability scanner
    python -m quant_engine hypotheses SYMBOL [...]
    python -m quant_engine seasonality SYMBOL [...]
    python -m quant_engine analytics SYMBOL [...]
    python -m quant_engine ml SYMBOL [...]
    python -m quant_engine regimes               # strategy performance by market regime
    python -m quant_engine paper [--days N]       # local paper-trading replay
    python -m quant_engine forward [--refresh]    # pre-registered TSMOM forward test (paper)
    python -m quant_engine quality [SYMBOL ...]   # 1m data vs. Yahoo reference (writes results/data_quality.json)
    python -m quant_engine index                 # rebuild results/index.json
    python -m quant_engine serve [--port 8000]    # FastAPI + dashboard
    python -m quant_engine all                   # full research programme
"""
from __future__ import annotations

import argparse
import logging
import sys

from .data.instruments import INSTRUMENTS


def main(argv=None):
    ap = argparse.ArgumentParser(prog="quant_engine")
    ap.add_argument("cmd")
    ap.add_argument("symbols", nargs="*")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--instruments", nargs="*")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--skip-existing", action="store_true")
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    syms = a.symbols or list(INSTRUMENTS)

    if a.cmd == "download":
        from .data.sources import download_all
        print(download_all(force=a.force))
    elif a.cmd == "studies":
        from .research.runner import build_index, run_event_studies
        print(run_event_studies(a.only, a.instruments, skip_existing=a.skip_existing))
        build_index()
    elif a.cmd == "daily-studies":
        from .research.runner import build_index, run_daily_studies
        print(run_daily_studies(a.only))
        build_index()
    elif a.cmd == "scan":
        from .research.scanner import scan
        for s in syms:
            print(scan(s)["summary"])
    elif a.cmd == "hypotheses":
        from .research.hypotheses import generate_and_test
        for s in syms:
            r = generate_and_test(s)
            print(s, [(h["hypothesis"], h["verdict"]) for h in r["hypotheses"]])
    elif a.cmd == "seasonality":
        from .research.seasonality import run_seasonality
        for s in syms:
            run_seasonality(s)
    elif a.cmd == "analytics":
        from .analytics.report import analyse_instrument
        for s in syms:
            analyse_instrument(s)
    elif a.cmd == "ml":
        from .ml.models import walk_forward_ml
        for s in syms:
            r = walk_forward_ml(s)
            print(s, r["best_by_logloss"], r["any_model_adds_value"])
    elif a.cmd == "regimes":
        from .research.regime_study import run_regime_study
        run_regime_study()
    elif a.cmd == "paper":
        from .paper.engine import run_paper_replay
        print(run_paper_replay(days=a.days))
    elif a.cmd == "forward":
        from .paper.forward import update
        r = update(refresh_data=a.refresh)
        print(r["status"], r["registration"]["start_date"], r["performance"], f"gross {r['gross_leverage']:.2f}")
    elif a.cmd == "quality":
        from .data.quality import run_quality_report
        for s, r in run_quality_report(a.symbols or None).items():
            print(s, {k: r.get(k) for k in ("n_days_compared", "median_abs_log_diff", "n_flagged_days", "flagged_runs", "error")})
    elif a.cmd == "index":
        from .research.runner import build_index
        build_index()
    elif a.cmd == "serve":
        import uvicorn
        uvicorn.run("quant_engine.api.app:app", host="0.0.0.0", port=a.port)
    elif a.cmd == "all":
        main(["quality"])
        main(["seasonality"])
        main(["analytics"])
        main(["scan"])
        main(["hypotheses"])
        main(["studies"])
        main(["daily-studies"])
        main(["ml"])
        main(["regimes"])
        main(["index"])
    else:
        ap.print_help()
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
