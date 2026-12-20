import numpy as np
import pandas as pd
import pytest

from quant_engine.data.instruments import CostSpec, Instrument


def make_bars(closes, start="2024-01-02 14:30", freq="1min", tz="UTC", session_tz="America/New_York",
              spread=0.0, opens=None, highs=None, lows=None, days=None):
    closes = np.asarray(closes, float)
    n = len(closes)
    idx = pd.date_range(start, periods=n, freq=freq, tz=tz)
    o = np.r_[closes[0], closes[:-1]] if opens is None else np.asarray(opens, float)
    h = np.maximum(o, closes) if highs is None else np.asarray(highs, float)
    l = np.minimum(o, closes) if lows is None else np.asarray(lows, float)
    df = pd.DataFrame({"open": o, "high": h, "low": l, "close": closes, "volume": np.nan}, index=idx)
    loc = idx.tz_convert(session_tz)
    df["local"] = loc
    df["minute_of_day"] = loc.hour * 60 + loc.minute
    df["tday"] = loc.normalize().tz_localize(None) if days is None else pd.DatetimeIndex(days)
    df["in_rth"] = True
    return df


@pytest.fixture
def zero_cost_inst():
    return Instrument(symbol="TEST", name="test", asset_class="index", source="none",
                      session_tz="America/New_York", rth=None, day_roll="00:00", cost=CostSpec(financing_markup=0.0))


@pytest.fixture
def cost_inst():
    return Instrument(symbol="TEST", name="test", asset_class="index", source="none",
                      session_tz="America/New_York", rth=None, day_roll="00:00",
                      cost=CostSpec(spread_abs=0.2, slippage_abs=0.1, commission_bps=10.0, financing_markup=0.0))
