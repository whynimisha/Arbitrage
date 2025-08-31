from dataclasses import dataclass
from typing import Optional

@dataclass
class AppCfg:
    cost_bps_roundtrip: float = 10
    tz: str = "Asia/Kolkata"

@dataclass
class PairCfg:
    name: str
    a: str
    b: str
    fx: Optional[str] = None
    start: str = "2023-01-01"
    lookback: int = 60
    z_entry: float = 2.0
    z_exit: float = 0.5
