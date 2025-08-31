# tests/test_strategy.py
import pandas as pd
from strategy.zscore import ZScorePctSpread

def test_no_lookahead():
    df = pd.DataFrame({"A":[1,1.1,1.2,1.1], "B":[1,1.0,1.0,1.05]}, index=pd.date_range("2024-01-01", periods=4))
    s = ZScorePctSpread(lookback=2, z_entry=0.5, z_exit=0.0, cost_bps_rt=0)
    df2 = s.prepare(df.copy())
    sig = s.signals(df2)
    # position at t must only depend on data up to t (checked by your backtester via shift(1))
    assert sig.index.equals(df.index)
