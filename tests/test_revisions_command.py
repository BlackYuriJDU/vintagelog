"""Offline tests for point-in-time receipt and revision exports."""

import csv
import io
import json
from pathlib import Path

import pytest

from vintagelog.cli import main
from vintagelog.store import Store

ROOT = Path(__file__).resolve().parents[1]
QUICKSTART = ROOT / "examples" / "quickstart-store"


def test_quickstart_revision_cutoff_and_attribution(capsys):
    args = [
        "revisions",
        "--store",
        str(QUICKSTART),
        "--series",
        "demo.index",
        "--event-time",
        "2026-11-05T09:00:00+09:00",
    ]
    before = (QUICKSTART / "manifest.json").read_bytes()
    assert main([*args, "--at", "2026-11-06T08:00:00.499999Z"]) == 0
    old = json.loads(capsys.readouterr().out)
    assert [r["value"] for r in old] == ["42"]
    assert main([*args, "--at", "2026-11-06T08:00:00.500000Z"]) == 0
    new = json.loads(capsys.readouterr().out)
    assert [r["value"] for r in new] == ["42", "45"]
    assert new[1]["normalized_delta"] == "3"
    assert new[1]["revision_lag_seconds"] == 72000.25
    assert new[1]["value_changed"] is True
    assert "Synthetic quickstart series" in new[1]["attribution"]
    assert (QUICKSTART / "manifest.json").read_bytes() == before


def _receipt(run, received, value, norm, *, source="demo", validation="ok", unit="USD", available=None):
    return {
        "series": "demo.index",
        "source": source,
        "provider": "Synthetic Provider",
        "event_time": "2026-11-05T00:00:00Z",
        "run_id": run,
        "source_order": 0,
        "first_observed_time": received,
        "available_time": available or received,
        "value": value,
        "unit_norm": unit,
        "value_norm": norm,
        "validation": validation,
    }


def test_order_changes_and_ineligible_predecessors(tmp_path, capsys):
    store = Store(tmp_path)
    rows = [
        _receipt("z", "2026-11-05T00:00:03.500000Z", "9", 9, unit="EUR"),
        _receipt("a", "2026-11-05T00:00:00Z", "1", 1),
        _receipt("d", "2026-11-05T00:00:03.000000Z", "2", None, validation="fail"),
        _receipt("c", "2026-11-05T00:00:02.500000Z", "2", 2),
        _receipt("b", "2026-11-05T00:00:02.250000Z", "8", 8, available="2026-11-05T00:01:00.000000Z"),
    ]
    store.append_obs("demo", "2026-11", rows)
    store.append_obs(
        "other", "2026-11", [_receipt("x", "2026-11-05T00:00:01.500000Z", "11", 11, source="other")]
    )
    store.write_manifest("2026-11-05T00:02:00Z", None)
    args = ["revisions", "--store", str(tmp_path), "--series", "demo.index"]
    main([*args, "--at", "2026-11-05T00:00:00.999999Z"])
    assert json.loads(capsys.readouterr().out) == []
    main([*args, "--at", "2026-11-05T00:00:04.000000Z"])
    report = json.loads(capsys.readouterr().out)
    assert [r["run_id"] for r in report] == ["a", "x", "c", "d", "z"]
    assert report[0]["eligible_at"] == "2026-11-05T00:00:01.000000Z"
    assert report[1]["previous_value"] is None
    assert report[2]["previous_value"] == "1"
    assert report[2]["normalized_delta"] == "1"
    assert report[3]["validation_changed"] is True
    assert report[3]["previous_validation"] == "ok"
    assert report[3]["validation"] == "fail"
    assert report[3]["value_changed"] is False
    assert report[3]["normalized_delta"] is None
    assert report[4]["normalized_delta"] is None


def test_stable_csv_header_and_json(tmp_path, capsys):
    args = ["revisions", "--store", str(QUICKSTART), "--series", "demo.index", "--format", "csv"]
    assert main(args) == 0
    data = capsys.readouterr().out
    assert main(args) == 0
    assert capsys.readouterr().out == data
    rows = list(csv.DictReader(io.StringIO(data)))
    assert rows[-1]["normalized_delta"] == "3"
    assert rows[-1]["source"] == "demo_index"
    assert main(["revisions", "--store", str(tmp_path), "--series", "missing", "--format", "csv"]) == 0
    empty = csv.DictReader(io.StringIO(capsys.readouterr().out))
    assert list(empty) == []
    assert empty.fieldnames == list(rows[0])


@pytest.mark.parametrize("flag", ["--at", "--event-time"])
def test_revisions_rejects_naive_time(capsys, flag):
    with pytest.raises(SystemExit) as exc:
        main(["revisions", "--store", str(QUICKSTART), "--series", "demo.index", flag, "2026-11-05T00:00:00"])
    assert exc.value.code == 2
    assert f"{flag} must be a timezone-aware" in capsys.readouterr().err


def test_confirmations_do_not_reset_revision_lag(tmp_path, capsys):
    store = Store(tmp_path)
    a = _receipt("a", "2026-11-05T00:00:01.000000Z", "0.7", 0.7)
    b = _receipt("b", "2026-11-05T00:00:02.000000Z", "0.7", 0.7)
    c = _receipt("c", "2026-11-05T00:00:03.000000Z", "0.9", 0.9)
    store.append_obs("demo", "2026-11", [c, b, a])
    store.write_manifest("2026-11-05T00:02:00Z", None)
    assert main(["revisions", "--store", str(tmp_path), "--series", "demo.index"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert [r["run_id"] for r in rows] == ["a", "b", "c"]
    assert rows[1]["normalized_delta"] is None
    assert rows[1]["revision_lag_seconds"] is None
    assert rows[2]["normalized_delta"] == "0.2"
    assert rows[2]["revision_lag_seconds"] == 2


def test_revisions_rejects_an_uncommitted_store(tmp_path, capsys):
    store = Store(tmp_path)
    row = _receipt("a", "2026-11-05T00:00:01.000000Z", "2", 2)
    store.append_obs("demo", "2026-11", [row])
    with pytest.raises(SystemExit) as exc:
        main(["revisions", "--store", str(tmp_path), "--series", "demo.index"])
    got = capsys.readouterr()
    assert exc.value.code == 2
    assert not got.out
    assert "manifest.json missing" in got.err
