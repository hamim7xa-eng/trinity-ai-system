from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.engines.parts.catalog import load_fabs_with_status, load_parts_with_status
from src.verified_data import DataStatus, DatasetError, demo_enabled, load_dataset, load_demo_datasheets


def test_demo_off_by_default(monkeypatch):
    monkeypatch.delenv("TRINITY_DEMO_DATA", raising=False)
    monkeypatch.delenv("RAZORPAY_KEY_ID", raising=False)
    assert demo_enabled() is False
    assert load_demo_datasheets() == {}
    _, status = load_dataset("g14")
    assert status == DataStatus.UNVERIFIED_PLACEHOLDER


def test_demo_parts_and_fabs(monkeypatch):
    monkeypatch.setenv("TRINITY_DEMO_DATA", "1")
    monkeypatch.delenv("RAZORPAY_KEY_ID", raising=False)

    catalog, status = load_parts_with_status()
    assert status == DataStatus.DEMO
    entries = catalog.entries()
    priced = [e for e in entries if e.get("price_inr") is not None]
    assert len(priced) == 165
    assert all("DEMO" in str(e.get("price_note", "")) for e in priced)
    assert all(e.get("datasheet") for e in entries)

    fabs, fab_status = load_fabs_with_status()
    assert fab_status == DataStatus.DEMO
    assert len(fabs) == 15
    assert all(f.get("data_status") == "DEMO" for f in fabs)
    assert all(isinstance(f.get("layers"), int) and f["layers"] >= 1 for f in fabs)


def test_demo_rejects_non_demo_source_name(monkeypatch, tmp_path):
    monkeypatch.setenv("TRINITY_DEMO_DATA", "1")
    monkeypatch.delenv("RAZORPAY_KEY_ID", raising=False)

    # Use DATA_DIR monkeypatch by pointing loader at a temp data dir via module.
    import src.verified_data as vd

    monkeypatch.setattr(vd, "DATA_DIR", tmp_path)
    bad = {
        "status": "DEMO",
        "records": [
            {
                "id": "p-mcu-001",
                "price_inr": 100.0,
                "currency": "INR",
                "source_name": "Real supplier",
                "source_url": "https://example.com",
                "retrieved_on": "2026-01-01",
                "verified": True,
            }
        ],
    }
    (tmp_path / "g14.demo.json").write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(DatasetError, match="source_name starting with 'DEMO'"):
        load_dataset("g14")


def test_demo_refused_with_live_razorpay_key(monkeypatch):
    monkeypatch.setenv("TRINITY_DEMO_DATA", "1")
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_live_abc123")
    with pytest.raises(DatasetError, match="not allowed"):
        demo_enabled()
    with pytest.raises(DatasetError):
        load_dataset("g14")


def test_explicit_root_ignores_demo_mode(monkeypatch):
    monkeypatch.setenv("TRINITY_DEMO_DATA", "1")
    monkeypatch.delenv("RAZORPAY_KEY_ID", raising=False)
    # Explicit root means demo mode is not used (and real/placeholder validation applies).
    records, status = load_dataset("g14", root=Path("data"))
    assert status == DataStatus.UNVERIFIED_PLACEHOLDER
    assert len(records) > 0
