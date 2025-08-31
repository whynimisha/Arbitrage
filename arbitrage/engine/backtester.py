import pandas as pd, numpy as np
from dataclasses import dataclass, asdict
from typing import Optional, Dict

@dataclass
class BTStats:
    period: str; bars:int; trades:int; total_return:float; ann_return:float
    sharpe: float; max_drawdown: float

def backtest(df: pd.DataFrame, position: pd.Series, cost_bps_rt: float) -> tuple[pd.DataFrame, BTStats, pd.DataFrame]:
    df = df.copy()
    df["ret_A"] = df["A"].pct_change().fillna(0)
    df["ret_B"] = df["B"].pct_change().fillna(0) if "B" in df else 0.0
    df["position"] = position.shift(1).fillna(0)             # no look-ahead
    df["ret_pair_gross"] = df["position"]*(df["ret_A"]-df["ret_B"])
    change = df["position"].diff().abs().fillna(0)
    cost_each = (cost_bps_rt/1e4)/2.0
    df["costs"] = change*cost_each
    df["pnl"] = df["ret_pair_gross"]-df["costs"]
    df["equity"] = (1+df["pnl"]).cumprod()

    roll_max = df["equity"].cummax()
    dd = (df["equity"]/roll_max-1).min()
    years = max((df.index[-1]-df.index[0]).days/365.25, 1e-9)
    tot = df["equity"].iloc[-1]-1
    ann = df["equity"].iloc[-1]**(1/years)-1
    shp = (df["pnl"].mean()/df["pnl"].std())*np.sqrt(252) if df["pnl"].std()>0 else 0.0

    # trades
    trades=[]; pos=df["position"].values; z=df.get("z", pd.Series(index=df.index)).values
    i=0
    while i<len(pos):
        if pos[i]==0: i+=1; continue
        side=pos[i]; entry=i; pnl=-cost_each
        i+=1
        while i<len(pos) and pos[i]==side:
            pnl += df["ret_pair_gross"].iloc[i]
            i+=1
        exit_i=min(i,len(pos)-1); pnl -= cost_each
        trades.append(dict(entry_time=df.index[entry], exit_time=df.index[exit_i],
                           side="LONG A/SHORT B" if side==1 else "SHORT A/LONG B",
                           entry_z=float(z[entry]) if len(z)>entry else None,
                           exit_z=float(z[exit_i]) if len(z)>exit_i else None,
                           net_return_pct=round(pnl*100,4),
                           bars_held=int(exit_i-entry)))
    stats = BTStats(
        period=f"{df.index[0].date()} → {df.index[-1].date()}",
        bars=len(df), trades=len(trades), total_return=float(tot),
        ann_return=float(ann), sharpe=float(shp), max_drawdown=float(dd)
    )
    return df, stats, pd.DataFrame(trades)
