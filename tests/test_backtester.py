# arbitrage/tests/test_backtester.py
import numpy as np
import pandas as pd

from arbitrage.engine.backtester import backtest, BTStats


def _df_ab():
    # 5 daily bars
    idx = pd.date_range("2024-01-01", periods=5, freq="D")
    # A moves; B is flat
    A = pd.Series([100, 102, 104, 103, 105], index=idx, name="A")
    B = pd.Series([100, 100, 100, 100, 100], index=idx, name="B")
    df = pd.concat([A, B], axis=1)
    # include z so trades table has entry_z / exit_z
    df["z"] = pd.Series([0.0, 2.0, 2.0, 0.0, -2.0], index=idx)
    return df


def test_backtest_no_lookahead_and_costs():
    df = _df_ab()

    # Signal at time t: [0, +1, +1, 0, -1]
    # Backtester must trade on next bar (shift(1) inside backtest)
    sig = pd.Series([0, +1, +1, 0, -1], index=df.index, name="position")

    # Cost = 0 for first check (exact arithmetic)
    bt, stats, trades = backtest(df, sig, cost_bps_rt=0)

    # Position the engine trades after shift(1): [0, 0, 1, 1, 0]
    exp_pos = pd.Series([0, 0, 1, 1, 0], index=df.index)
    pd.testing.assert_series_equal(bt["position"], exp_pos, check_names=False)

    # Returns for A, B
    ret_A = df["A"].pct_change().fillna(0.0)
    ret_B = df["B"].pct_change().fillna(0.0)

    # Expected pnl = position * (ret_A - ret_B)
    exp_pnl = exp_pos * (ret_A - ret_B)

    # Sum of pnl should match total equity - 1 (since equity = (1+pnl).cumprod())
    np.testing.assert_allclose(exp_pnl.values, bt["pnl"].values, rtol=1e-12, atol=1e-12)
    total = (1.0 + exp_pnl).prod() - 1.0
    np.testing.assert_allclose(float(total), float(bt["equity"].iloc[-1] - 1.0), rtol=1e-12, atol=1e-12)

    # Now add costs: 40 bps round-trip => 20 bps on entry, 20 bps on exit
    # Two changes (0->1, 1->0) => total cost = 0.004
    bt2, stats2, trades2 = backtest(df, sig, cost_bps_rt=40)
    cost_total = 0.004
    np.testing.assert_allclose(
        float(bt["pnl"].sum() - bt2["pnl"].sum()), cost_total, rtol=1e-12, atol=1e-12
    )

    # Stats type + basic fields present
    assert isinstance(stats2, BTStats)
    assert stats2.bars == 5
    assert stats2.trades == 1  # one round-trip


def test_trades_table_contents():
    df = _df_ab()
    sig = pd.Series([0, +1, +1, 0, -1], index=df.index, name="position")

    bt, stats, trades = backtest(df, sig, cost_bps_rt=0)

    # One trade from index 2 to index 4 (exclusive exit index logic yields exit at last bar)
    assert len(trades) == 1
    row = trades.iloc[0]
    assert row["side"] in ("LONG A/SHORT B", "LONG A / SHORT B")
    assert row["bars_held"] == 2  # positions at t=2 and t=3
    # z columns present in trade (taken from df["z"])
    assert "entry_z" in row and "exit_z" in row
    assert pd.notna(row["entry_z"])
    assert pd.notna(row["exit_z"])


def test_backtest_single_leg_etf_nav():
    # Only A provided (ETF vs NAV where NAV is reference only)
    idx = pd.date_range("2024-01-01", periods=4, freq="D")
    A = pd.Series([100, 101, 99, 100], index=idx, name="A")
    df = pd.DataFrame({"A": A})
    # Simple long-only signal for two bars in the middle
    sig = pd.Series([0, 1, 1, 0], index=idx, name="position")

    bt, stats, trades = backtest(df, sig, cost_bps_rt=0)

    # ret_B should be treated as 0.0 internally -> pnl equals position * ret_A
    exp = sig.shift(1).fillna(0) * A.pct_change().fillna(0.0)
    np.testing.assert_allclose(bt["pnl"].values, exp.values, rtol=1e-12, atol=1e-12)

    # Equity monotone with pnl cumprod definition
    assert np.isclose(bt["equity"].iloc[0], 1.0)
    assert bt["equity"].min() > 0.0
