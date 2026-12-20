"""Paper trading: risk manager, kill switch, local broker, paper-only guarantees."""
import pytest

from quant_engine.paper import engine as pe
from quant_engine.paper.broker import PAPER_URL, AlpacaPaperBroker, LocalPaperBroker
from quant_engine.paper.risk import RiskLimits, RiskManager


def test_drawdown_kill_switch_triggers_once_and_blocks_orders():
    rm = RiskManager(RiskLimits(max_drawdown_kill=0.10, daily_loss_limit=0.5), equity=10_000)
    rm.on_new_day("2025-01-02", 10_000)
    assert rm.update_equity(10_500) == []
    acts = rm.update_equity(9_400)  # -10.5 % from peak 10,500
    assert "kill" in acts and "flatten" in acts
    assert rm.update_equity(9_000) == []  # no repeated kill
    ok, notional, reason = rm.check_order("SPX500", 1_000, 9_000, 0.0)
    assert not ok and notional == 0 and "kill" in reason
    rm.reset_kill()
    assert rm.check_order("SPX500", 1_000, 9_000, 0.0)[0]


def test_daily_loss_limit_halts_until_next_day():
    rm = RiskManager(RiskLimits(daily_loss_limit=0.02, max_drawdown_kill=0.5), equity=10_000)
    rm.on_new_day("2025-01-02", 10_000)
    assert rm.update_equity(9_790) == ["flatten", "halt_day"]
    assert not rm.check_order("SPX500", 500, 9_790, 0.0)[0]
    assert rm.check_order("SPX500", 0, 9_790, 0.0)[0]  # flattening stays allowed
    rm.on_new_day("2025-01-03", 9_790)
    assert rm.check_order("SPX500", 500, 9_790, 0.0)[0]


def test_order_clipped_by_leverage_limits():
    rm = RiskManager(RiskLimits(max_gross_leverage=2.0, max_position_leverage=1.0, max_order_notional=1e9), 10_000)
    ok, n, reason = rm.check_order("NDX100", 50_000, 10_000, gross_other=15_000)
    assert ok and n == 5_000 and reason == "clipped by risk limits"  # min(1x equity, 2x equity - other)


def test_local_broker_handles_strategy_keys_and_costs():
    b = LocalPaperBroker(initial_cash=10_000)
    key = "noise_band:NDX100|NDX100"  # RESEARCH_LOG 007
    f = b.submit(key, 0.5, 20_000.0)
    assert f is not None and f.price > 20_000.0 and f.commission > 0
    b.mark(key, 20_000.0)
    assert b.equity() < 10_000  # paid spread, slippage, commission
    b.submit(key, -0.5, 20_000.0)
    assert b.position(key) == 0
    assert b.acct.realized < 0  # round trip at an unchanged mid loses the costs


def test_kill_switch_file_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(pe, "KILL_FILE", tmp_path / "KILL_SWITCH")
    assert pe.kill_switch_active() is None
    pe.set_kill_switch("test")
    assert "test" in pe.kill_switch_active()
    pe.reset_kill_switch()
    assert pe.kill_switch_active() is None


def test_replay_refuses_to_run_while_kill_switch_active(tmp_path, monkeypatch):
    monkeypatch.setattr(pe, "KILL_FILE", tmp_path / "KILL_SWITCH")
    monkeypatch.setattr(pe, "PAPER_DIR", tmp_path)
    pe.set_kill_switch("test")
    st = pe.run_paper_replay(days=5)
    assert st["mode"] == "halted"


def test_alpaca_adapter_rejects_non_paper_endpoints():
    assert "paper" in PAPER_URL
    with pytest.raises(PermissionError):
        AlpacaPaperBroker(base_url="https://api.alpaca.markets")


def test_forward_registration_is_frozen(tmp_path, monkeypatch):
    from quant_engine.paper import forward as fw

    monkeypatch.setattr(fw, "PAPER_DIR", tmp_path)
    if not (fw.STUDY_DIR / "tsmom__MULTI_ASSET.json").exists():
        pytest.skip("TSMOM study not run")
    a = fw.register()
    b = fw.register(capital_eur=1.0)  # second call must not overwrite the registration
    assert a == b and a["capital_eur"] == 10_000.0
    st = fw.update()
    assert st["registration"]["start_date"] == a["start_date"]
    assert {p["asset"] for p in st["target_positions"]} == set(a["universe"].values())
    # only returns strictly after the registration date may count
    assert all(t >= a["start_date"] for t in st["equity"]["t"])
