"""API smoke tests (FastAPI TestClient) and documentation/literature integrity."""
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from quant_engine.api import app as appmod
from quant_engine.paper import engine as pe

ROOT = Path(__file__).resolve().parents[1]
client = TestClient(appmod.app)


def test_health_and_instruments():
    assert client.get("/api/health").status_code == 200
    inst = client.get("/api/instruments").json()
    symbols = {i["symbol"] for i in (inst if isinstance(inst, list) else inst.get("instruments", []))}
    assert {"SPX500", "NDX100", "DAX40", "XAUUSD", "EURUSD", "GBPUSD", "BTCUSD", "ETHUSD"} <= symbols


def test_unknown_instrument_404():
    assert client.get("/api/seasonality/NOPE").status_code == 404


@pytest.mark.parametrize("name", ["methodology", "cost_model", "roadmap", "research_log", "readme"])
def test_docs_served(name):
    r = client.get(f"/api/docs/{name}")
    assert r.status_code == 200 and r.json()["markdown"].startswith("#")


def test_docs_whitelist():
    assert client.get("/api/docs/..%2Fpyproject").status_code == 404
    assert client.get("/api/docs/secrets").status_code == 404


def test_kill_switch_endpoints_use_files(tmp_path, monkeypatch):
    monkeypatch.setattr(pe, "KILL_FILE", tmp_path / "KILL_SWITCH")
    monkeypatch.setattr(appmod, "RESULTS_DIR", tmp_path)
    (tmp_path / "paper").mkdir()
    assert client.get("/api/paper/kill").json()["active"] is False
    assert client.post("/api/paper/kill", params={"reason": "test"}).json()["active"] is True
    st = json.loads((tmp_path / "paper" / "status.json").read_text())
    assert st["mode"] == "halted" and st["positions"] == {}
    assert client.get("/api/paper/kill").json()["active"] is True
    client.delete("/api/paper/kill")
    assert client.get("/api/paper/kill").json()["active"] is False


def test_json_responses_are_strict_json():
    # NaN/inf must be sanitised (no "NaN" tokens in the payload)
    r = client.get("/api/studies")
    if r.status_code == 200:
        assert "NaN" not in r.text and "Infinity" not in r.text


def test_literature_schema_and_honesty():
    lit = json.loads((ROOT / "docs" / "literature.json").read_text())
    studies = lit["studies"]
    assert len(studies) >= 30
    keys = set()
    for s in studies:
        for f in ("key", "authors", "year", "title", "venue", "math", "results", "weaknesses", "verified_flag"):
            assert s.get(f), (s.get("key"), f)
        assert s["key"] not in keys
        keys.add(s["key"])
        assert s["verified_flag"] in ("yes", "partial")
        assert s.get("doi") or s.get("url"), s["key"]
        if s.get("doi"):
            assert re.match(r"^10\.\d{4,9}/\S+$", s["doi"]), s["doi"]
        assert 1900 < int(s["year"]) <= 2026


def test_results_md_matches_study_files():
    """docs/RESULTS.md must be regenerated after studies change (numbers are not typed by hand)."""
    md = (ROOT / "docs" / "RESULTS.md").read_text()
    n_files = len(list((ROOT / "results" / "studies").glob("*.json")))
    m = re.search(r"Anzahl Studien: \*\*(\d+)\*\*", md)
    assert m and int(m.group(1)) == n_files
