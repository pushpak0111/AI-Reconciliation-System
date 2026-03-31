import pandas as pd
import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from generator import GenerationConfig, generate_datasets
from reconciliation import ReconciliationConfig, reconcile


def test_generate_datasets_basic_shapes():
    cfg = GenerationConfig(n_transactions=100, seed=1)
    tx, stl = generate_datasets(cfg)

    assert len(tx) == 100
    assert "transaction_id" in tx.columns
    assert "amount" in tx.columns

    assert "transaction_id" in stl.columns
    assert "settlement_amount" in stl.columns


def test_reconciliation_outputs_all_categories():
    cfg = GenerationConfig(n_transactions=200, seed=2)
    tx, stl = generate_datasets(cfg)
    rec_cfg = ReconciliationConfig()

    results = reconcile(tx, stl, rec_cfg)

    expected_keys = {
        "missing_transactions",
        "delayed_settlements",
        "duplicates",
        "rounding_issues",
        "invalid_refunds",
    }
    assert expected_keys.issubset(results.keys())

    for key in expected_keys:
        assert isinstance(results[key], pd.DataFrame)


def test_rounding_issues_detected():
    # Construct a minimal example where rounding issue must be detected
    tx = pd.DataFrame(
        {
            "transaction_id": ["TX1"],
            "txn_timestamp": pd.to_datetime(["2026-03-10"]),
            "amount": [100.00],
            "currency": ["USD"],
            "is_refund": [False],
        }
    )
    stl = pd.DataFrame(
        {
            "transaction_id": ["TX1"],
            "settlement_date": pd.to_datetime(["2026-03-11"]).normalize(),
            "settlement_amount": [100.05],
            "currency": ["USD"],
            "is_refund": [False],
            "duplicate_marker": [False],
        }
    )

    results = reconcile(tx, stl)
    assert len(results["rounding_issues"]) == 1

