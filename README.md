## Payment & Settlement Simulation System

This project simulates a payment platform and downstream bank settlement system using Python and pandas.

### Features

- Synthetic dataset generation:
  - Instant transaction records
  - Settlement records with 1–2 day delays
- Anomaly injection:
  - Missing settlements
  - Delayed settlements crossing month boundaries
  - Duplicate settlements
  - Rounding mismatches
  - Refunds without original transactions
- Reconciliation logic:
  - Matches transactions to settlements by transaction ID
  - Detects and categorizes mismatches:
    - `missing_transactions`
    - `delayed_settlements`
    - `duplicates`
    - `rounding_issues`
    - `invalid_refunds`
- Basic tests with `pytest`
- Optional simple visualization using Streamlit

### Project Structure

- `generator.py` – synthetic data generation & anomaly injection
- `reconciliation.py` – reconciliation logic and categorization
- `tests/` – basic tests
- `streamlit_app.py` – optional Streamlit UI to explore data

### Getting Started

```bash
pip install -r requirements.txt
```

Run tests:

```bash
pytest
```

Run the Streamlit app:

```bash
streamlit run streamlit_app.py
```

