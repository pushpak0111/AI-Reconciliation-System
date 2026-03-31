from __future__ import annotations

import streamlit as st

from generator import GenerationConfig, generate_datasets
from reconciliation import ReconciliationConfig, reconcile


def main() -> None:
    st.title("Payment & Settlement Simulation")

    st.sidebar.header("Simulation Settings")
    n_transactions = st.sidebar.slider("Number of transactions", min_value=50, max_value=2000, value=500, step=50)
    max_delay = st.sidebar.slider("Max expected delay (days)", min_value=1, max_value=5, value=2)
    rounding_tol = st.sidebar.number_input("Rounding tolerance", min_value=0.0, max_value=0.1, value=0.01, step=0.01)
    seed = st.sidebar.number_input("Random seed", min_value=0, max_value=10_000, value=42, step=1)

    if st.sidebar.button("Generate & Reconcile"):
        cfg = GenerationConfig(n_transactions=n_transactions, seed=int(seed))
        tx_df, stl_df = generate_datasets(cfg)
        rec_cfg = ReconciliationConfig(max_expected_delay_days=max_delay, rounding_tolerance=rounding_tol)
        results = reconcile(tx_df, stl_df, rec_cfg)

        st.subheader("Transactions")
        st.dataframe(tx_df.head(50))

        st.subheader("Settlements")
        st.dataframe(stl_df.head(50))

        st.subheader("Reconciliation Summary")
        for key, df in results.items():
            st.write(f"**{key}**: {len(df)} records")

        st.subheader("Details")
        selected_category = st.selectbox(
            "Select anomaly category", list(results.keys()), index=0
        )
        st.dataframe(results[selected_category])
    else:
        st.info("Use the controls in the sidebar and click 'Generate & Reconcile' to run a simulation.")


if __name__ == "__main__":
    main()

