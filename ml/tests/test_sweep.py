"""All-India sweep regression tests.

The full sweep (every district x season, irrigated and rain-fed: ~3,400 plans) runs in the slow suite; a fixed,
diverse sample of 60 district-seasons runs in the fast suite. Thresholds come from the Oct 2026 sweep after the
fixes listed in docs/TEST_REPORT.md (bugs 13-18)."""
import random

import pytest

from agrisetu_ml import sweep_audit
from agrisetu_ml.predictors import yield_predictor
from agrisetu_ml.reference import CROPS


@pytest.fixture(scope="module")
def sample():
    jobs = sweep_audit._jobs()
    random.Random(7).shuffle(jobs)
    rows, errors = [], []
    for job in jobs[:60]:
        r, e = sweep_audit._run(job)
        rows += r
        errors += [e] if e else []
    return rows, errors


def test_sample_runs_without_errors(sample):
    rows, errors = sample
    assert not errors, errors[:3]
    assert len(rows) > 150


def test_sample_yields_inside_plausible_range(sample):
    bounds = yield_predictor().yield_bounds
    for r in sample[0]:
        lo, hi = bounds[r["crop"]]
        assert r["area_yield_q_ha"] <= hi * 1.001, r          # area yield never above the cap
        assert r["plot_yield_q_ha"] <= hi * 1.10 * 1.001, r    # plot adjustment adds at most 10 %


def test_normal_year_ml_change_is_limited(sample):
    for r in sample[0]:
        if r["ml_change_pct"] is not None:
            assert -30.5 <= r["ml_change_pct"] <= 30.5, r


def test_sample_profits_are_plausible(sample):
    for r in sample[0]:
        if r["crop"] not in sweep_audit.HIGH_VALUE:
            assert r["profit_per_acre"] < 120000, r


def test_dominant_crops_mostly_profitable(sample):
    dom = [r for r in sample[0] if r["local_share"] >= 0.5 and r["irrigation"] == "canal"]
    losing = [r for r in dom if r["profit_per_acre"] < 0]
    assert len(losing) <= 0.2 * len(dom), [(r["district"], r["crop"]) for r in losing]


@pytest.mark.slow
def test_full_sweep():
    df, errors, n = sweep_audit.run_sweep()
    fl, st, summary = sweep_audit.flag(df, errors, n)
    assert n > 3000 and not errors
    counts = summary["flags_by_check"]
    assert counts.get("Y2", 0) == 0                       # normal-year ML change limited to +/-30 %
    assert counts.get("Y3", 0) <= 30                      # implausible plot yields: a handful of known districts
    assert counts.get("P1", 0) <= 60
    dom = df[(df.irrigation == "canal") & (df.local_share >= 0.5)]
    assert (dom.profit_per_acre < 0).mean() <= 0.10      # Oct 2026: 7 %
    assert summary["state_level_within_25pct"] >= 95
