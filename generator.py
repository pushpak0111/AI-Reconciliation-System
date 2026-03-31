from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Tuple

import numpy as np
import pandas as pd


@dataclass
class GenerationConfig:
    n_transactions: int = 500
    start_date: str = "2026-03-01"
    end_date: str = "2026-03-31"
    base_currency: str = "USD"
    seed: int | None = 42
    min_amount: float = 5.0
    max_amount: float = 500.0
    settlement_delay_days: Tuple[int, int] = (1, 2)


def _set_seed(seed: int | None) -> None:
    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)


def generate_transactions(config: GenerationConfig) -> pd.DataFrame:
    _set_seed(config.seed)

    start = pd.to_datetime(config.start_date)
    end = pd.to_datetime(config.end_date)
    total_seconds = int((end - start).total_seconds())

    tx_times = [start + timedelta(seconds=random.randint(0, total_seconds)) for _ in range(config.n_transactions)]
    tx_times = sorted(tx_times)

    tx_ids = [f"TX{100000 + i}" for i in range(config.n_transactions)]
    amounts = np.round(
        np.random.uniform(config.min_amount, config.max_amount, size=config.n_transactions), 2
    )
    is_refund = np.random.choice([False, True], size=config.n_transactions, p=[0.9, 0.1])

    df = pd.DataFrame(
        {
            "transaction_id": tx_ids,
            "txn_timestamp": tx_times,
            "amount": amounts,
            "currency": config.base_currency,
            "is_refund": is_refund,
        }
    )
    return df


def generate_settlements(
    transactions: pd.DataFrame,
    config: GenerationConfig,
    anomaly_rates: dict | None = None,
) -> pd.DataFrame:
    """
    Generate settlement records from transactions, with injected anomalies.

    anomaly_rates keys:
      - missing_settlement
      - delayed_cross_month
      - duplicate
      - rounding_mismatch
      - orphan_refund
    """
    _set_seed(config.seed)

    if anomaly_rates is None:
        anomaly_rates = {
            "missing_settlement": 0.05,
            "delayed_cross_month": 0.05,
            "duplicate": 0.03,
            "rounding_mismatch": 0.05,
            "orphan_refund": 0.02,
        }

    tx = transactions.copy()

    # Base settlements: one per transaction, delayed 1–2 days
    min_delay, max_delay = config.settlement_delay_days
    delays = np.random.randint(min_delay, max_delay + 1, size=len(tx))
    settlement_dates = tx["txn_timestamp"] + pd.to_timedelta(delays, unit="D")

    settlements = pd.DataFrame(
        {
            "transaction_id": tx["transaction_id"],
            "settlement_date": settlement_dates.dt.normalize(),
            "settlement_amount": tx["amount"],
            "currency": tx["currency"],
            "is_refund": tx["is_refund"],
        }
    )

    # Inject anomalies
    settlements = _inject_missing_settlements(settlements, anomaly_rates.get("missing_settlement", 0.0))
    settlements = _inject_delayed_cross_month(
        settlements, anomaly_rates.get("delayed_cross_month", 0.0), cutoff_month=end_of_month(config.end_date)
    )
    settlements = _inject_duplicates(settlements, anomaly_rates.get("duplicate", 0.0))
    settlements = _inject_rounding_mismatches(settlements, anomaly_rates.get("rounding_mismatch", 0.0))
    settlements = _inject_orphan_refunds(
        settlements,
        anomaly_rates.get("orphan_refund", 0.0),
        config=config,
    )

    settlements.reset_index(drop=True, inplace=True)
    return settlements


def end_of_month(date_str: str) -> datetime:
    dt = pd.to_datetime(date_str)
    first_next = (dt.replace(day=1) + pd.offsets.MonthEnd(1)).to_pydatetime()
    return first_next


def _inject_missing_settlements(df: pd.DataFrame, rate: float) -> pd.DataFrame:
    if rate <= 0:
        return df
    n = max(1, int(len(df) * rate))
    drop_indices = np.random.choice(df.index, size=n, replace=False)
    return df.drop(index=drop_indices)


def _inject_delayed_cross_month(df: pd.DataFrame, rate: float, cutoff_month: datetime) -> pd.DataFrame:
    if rate <= 0:
        return df
    df = df.copy()
    n = max(1, int(len(df) * rate))
    candidates = df.index[df["settlement_date"] <= cutoff_month]
    if len(candidates) == 0:
        return df
    chosen = np.random.choice(candidates, size=min(n, len(candidates)), replace=False)
    df.loc[chosen, "settlement_date"] = cutoff_month + timedelta(days=1 + np.random.randint(1, 5))
    return df


def _inject_duplicates(df: pd.DataFrame, rate: float) -> pd.DataFrame:
    if rate <= 0:
        return df
    n = max(1, int(len(df) * rate))
    dup_indices = np.random.choice(df.index, size=n, replace=False)
    duplicates = df.loc[dup_indices].copy()
    duplicates["duplicate_marker"] = True
    df = df.copy()
    df["duplicate_marker"] = False
    return pd.concat([df, duplicates], ignore_index=True)


def _inject_rounding_mismatches(df: pd.DataFrame, rate: float) -> pd.DataFrame:
    if rate <= 0:
        return df
    df = df.copy()
    n = max(1, int(len(df) * rate))
    indices = np.random.choice(df.index, size=n, replace=False)
    deltas = np.random.choice([-0.02, -0.01, 0.01, 0.02], size=n)
    df.loc[indices, "settlement_amount"] = (df.loc[indices, "settlement_amount"] + deltas).round(2)
    return df


def _inject_orphan_refunds(df: pd.DataFrame, rate: float, config: GenerationConfig) -> pd.DataFrame:
    if rate <= 0:
        return df
    df = df.copy()
    n = max(1, int(len(df) * rate))
    start = pd.to_datetime(config.start_date)
    end = pd.to_datetime(config.end_date)

    orphan_ids = [f"ORF{100000 + i}" for i in range(n)]
    total_days = (end - start).days + 1
    dates = [start + timedelta(days=random.randint(0, total_days - 1)) for _ in range(n)]
    amounts = np.round(np.random.uniform(config.min_amount, config.max_amount, size=n), 2) * -1

    orphan_df = pd.DataFrame(
        {
            "transaction_id": orphan_ids,
            "settlement_date": pd.to_datetime(dates).normalize(),
            "settlement_amount": amounts,
            "currency": config.base_currency,
            "is_refund": True,
            "duplicate_marker": False,
        }
    )

    if "duplicate_marker" not in df.columns:
        df["duplicate_marker"] = False

    return pd.concat([df, orphan_df], ignore_index=True)


def generate_datasets(
    config: GenerationConfig | None = None,
    anomaly_rates: dict | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    if config is None:
        config = GenerationConfig()
    tx = generate_transactions(config)
    stl = generate_settlements(tx, config, anomaly_rates=anomaly_rates)
    return tx, stl


if __name__ == "__main__":
    cfg = GenerationConfig()
    tx_df, stl_df = generate_datasets(cfg)
    print("Transactions head:")
    print(tx_df.head())
    print("\nSettlements head:")
    print(stl_df.head())

