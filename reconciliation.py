from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Dict

import pandas as pd


@dataclass
class ReconciliationConfig:
    max_expected_delay_days: int = 2
    rounding_tolerance: float = 0.01


def reconcile(
    transactions: pd.DataFrame,
    settlements: pd.DataFrame,
    config: ReconciliationConfig | None = None,
) -> Dict[str, pd.DataFrame]:
    """
    Perform reconciliation and return categorized anomalies.

    Output keys:
      - missing_transactions
      - delayed_settlements
      - duplicates
      - rounding_issues
      - invalid_refunds
    """
    if config is None:
        config = ReconciliationConfig()

    tx = transactions.copy()
    stl = settlements.copy()

    if "duplicate_marker" not in stl.columns:
        stl["duplicate_marker"] = False

    # Basic duplicates: same transaction_id appearing more than once
    dup_mask = stl.duplicated(subset=["transaction_id"], keep=False) | stl["duplicate_marker"]
    duplicates = stl[dup_mask].sort_values(["transaction_id", "settlement_date"])

    # Merge transactions and settlements
    merged = pd.merge(
        tx,
        stl,
        how="left",
        on=["transaction_id", "currency"],
        suffixes=("_txn", "_stl"),
    )

    # Missing settlements: no settlement record for a transaction
    missing_mask = merged["settlement_date"].isna()
    missing_transactions = merged[missing_mask][
        ["transaction_id", "txn_timestamp", "amount", "currency", "is_refund_txn"]
    ].rename(columns={"is_refund_txn": "is_refund"})

    # Delayed settlements: settlement occurs after max_expected_delay_days from txn_timestamp
    merged_non_null = merged[~merged["settlement_date"].isna()].copy()
    merged_non_null["delay_days"] = (
        merged_non_null["settlement_date"] - merged_non_null["txn_timestamp"].dt.normalize()
    ).dt.days
    delayed_settlements = merged_non_null[
        merged_non_null["delay_days"] > config.max_expected_delay_days
    ][
        [
            "transaction_id",
            "txn_timestamp",
            "settlement_date",
            "delay_days",
            "amount",
            "settlement_amount",
            "currency",
        ]
    ]

    # Rounding issues: small difference beyond rounding tolerance
    merged_non_null["amount_diff"] = merged_non_null["settlement_amount"] - merged_non_null["amount"]
    rounding_issues = merged_non_null[
        merged_non_null["amount_diff"].abs() > config.rounding_tolerance
    ][
        [
            "transaction_id",
            "amount",
            "settlement_amount",
            "amount_diff",
            "currency",
        ]
    ]

    # Invalid refunds: settlement flagged as refund but no original non-refund transaction
    stl_only = stl.merge(
        tx[["transaction_id", "is_refund"]],
        on="transaction_id",
        how="left",
        suffixes=("_stl", "_txn"),
    )
    invalid_refunds = stl_only[
        (stl_only["is_refund_stl"] == True)  # noqa: E712
        & ((stl_only["is_refund_txn"].isna()) | (stl_only["is_refund_txn"] == False))  # noqa: E712
    ][
        [
            "transaction_id",
            "settlement_date",
            "settlement_amount",
            "currency",
            "is_refund_stl",
            "is_refund_txn",
        ]
    ]

    return {
        "missing_transactions": missing_transactions.reset_index(drop=True),
        "delayed_settlements": delayed_settlements.reset_index(drop=True),
        "duplicates": duplicates.reset_index(drop=True),
        "rounding_issues": rounding_issues.reset_index(drop=True),
        "invalid_refunds": invalid_refunds.reset_index(drop=True),
    }


if __name__ == "__main__":
    from generator import GenerationConfig, generate_datasets

    cfg = GenerationConfig()
    tx_df, stl_df = generate_datasets(cfg)
    results = reconcile(tx_df, stl_df)
    for k, v in results.items():
        print(f"\n=== {k} ({len(v)}) ===")
        print(v.head())

