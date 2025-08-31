# alpha_vantage_source.py
from __future__ import annotations
import os, time, json, pathlib, logging, requests
from datetime import datetime
import pandas as pd
from abc import ABC, abstractmethod

class DataSource(ABC):
    @abstractmethod
    def ohlc(self, ticker: str, start: str|None, end: str|None, interval: str) -> pd.Series: ...


from .base import DataSource  # your abstract base: ohlc(...)->pd.Series

log = logging.getLogger(__name__)

_AV_BASE = "https://www.alphavantage.co/query"

_INTRADAY_MAP = {  # pandas-like -> AV string
    "1m": "1min", "5m": "5min", "15m": "15min", "30m": "30min", "60m": "60min"
}

def _is_fx(ticker: str) -> bool:
    # Accept Yahoo-style FX "USDINR=X" or 6 letters like "USDINR"
    return ticker.endswith("=X") or (len(ticker) == 6 and ticker.isalpha())

def _split_fx(ticker: str) -> tuple[str, str]:
    if ticker.endswith("=X"):
        base = ticker[:-2]              # "USDINR=X" -> "USDINR"
    else:
        base = ticker
    if len(base) != 6:
        raise ValueError(f"Cannot parse FX ticker {ticker!r} (expected 'USDINR=X' or 'USDINR')")
    return base[:3], base[3:]           # ("USD","INR")

def _dt(s: str) -> pd.Timestamp:
    # AV returns 'YYYY-MM-DD' or 'YYYY-MM-DD HH:MM:SS'
    return pd.to_datetime(s)

def _pick_outputsize(start: str|None) -> str:
    # If start is far in the past, ask for 'full'
    try:
        if start and (pd.Timestamp("today") - pd.to_datetime(start)).days > 100:
            return "full"
    except Exception:
        pass
    return "compact"

def _ensure_cache_dir(path: str):
    pathlib.Path(path).mkdir(parents=True, exist_ok=True)

class AlphaVantageSource(DataSource):
    """
    Drop-in DataSource using Alpha Vantage.

    - Daily equities/ETFs: TIME_SERIES_DAILY_ADJUSTED (Adjusted Close)
    - Intraday equities/ETFs: TIME_SERIES_INTRADAY (1/5/15/30/60min; free = last ~30 days)
    - FX daily: FX_DAILY (close)
    - FX intraday: FX_INTRADAY (1/5/15/30/60min)
    Rate limits (free): ~5 requests/min, ~500/day. We auto-backoff on "Note".
    """

    def __init__(self, api_key: str|None = None,
                 retry_max: int = 3, backoff: float = 2.0,
                 cache_dir: str = ".cache/av", use_cache: bool = True,
                 session: requests.Session | None = None):
        self.api_key = api_key or os.getenv("ALPHAVANTAGE_API_KEY")
        if not self.api_key:
            raise ValueError("Alpha Vantage API key missing. Set ALPHAVANTAGE_API_KEY or pass api_key=...")
        self.retry_max = retry_max
        self.backoff = backoff
        self.cache_dir = cache_dir
        self.use_cache = use_cache
        self.session = session or requests.Session()
        if use_cache:
            _ensure_cache_dir(cache_dir)

    # --------------- public ---------------

    def ohlc(self, ticker: str, start: str|None, end: str|None, interval: str) -> pd.Series:
        """Return a Close/Adj Close series indexed by timestamp (ascending)."""
        if _is_fx(ticker):
            base, quote = _split_fx(ticker)
            if interval.lower() in _INTRADAY_MAP:
                js = self._call_fx_intraday(base, quote, _INTRADAY_MAP[interval.lower()])
                key = f"Time Series FX ({_INTRADAY_MAP[interval.lower()]})"
                s = self._json_to_series(js, key, close_field="4. close")
            else:
                js = self._call_fx_daily(base, quote, outputsize=_pick_outputsize(start))
                s = self._json_to_series(js, "Time Series FX (Daily)", close_field="4. close")
        else:
            if interval.lower() in _INTRADAY_MAP:
                js = self._call_equity_intraday(ticker, _INTRADAY_MAP[interval.lower()], outputsize="full")
                key = f"Time Series ({_INTRADAY_MAP[interval.lower()]})"
                s = self._json_to_series(js, key, close_field="4. close")
            elif interval.lower() in ("1d", "d", "day", "daily"):
                js = self._call_equity_daily_adj(ticker, outputsize=_pick_outputsize(start))
                s = self._json_to_series(js, "Time Series (Daily)", close_field="5. adjusted close")
            else:
                raise ValueError(f"Interval {interval!r} not supported by Alpha Vantage")

        # filter dates, sort asc, set name
        s.index = pd.to_datetime(s.index)
        if start: s = s[s.index >= pd.to_datetime(start)]
        if end:   s = s[s.index <= pd.to_datetime(end)]
        s = s.sort_index()
        s.name = ticker
        if s.empty:
            raise ValueError(f"No data returned for {ticker} ({interval})")
        return s

    # --------------- low-level calls ---------------

    def _get(self, params: dict) -> dict:
        params = {**params, "apikey": self.api_key}
        tries = 0
        while True:
            tries += 1
            r = self.session.get(_AV_BASE, params=params, timeout=30)
            try:
                r.raise_for_status()
                js = r.json()
            except Exception as e:
                if tries >= self.retry_max: raise
                time.sleep(self.backoff * tries); continue

            # AV returns these keys on errors / throttling
            if "Error Message" in js:
                raise ValueError(js["Error Message"])
            if "Note" in js:
                # rate limit — backoff and retry
                wait = max(self.backoff * tries, 12)
                log.warning("Alpha Vantage rate limit: %s — sleeping %.1fs", js["Note"], wait)
                time.sleep(wait)
                if tries >= self.retry_max: raise RuntimeError("Alpha Vantage rate limit exceeded after retries")
                continue
            if "Information" in js and "Thank you" in js["Information"]:
                time.sleep(self.backoff * tries); continue

            return js

    def _call_equity_daily_adj(self, symbol: str, outputsize: str) -> dict:
        return self._get({"function": "TIME_SERIES_DAILY_ADJUSTED", "symbol": symbol,
                          "datatype": "json", "outputsize": outputsize})

    def _call_equity_intraday(self, symbol: str, av_interval: str, outputsize: str) -> dict:
        return self._get({"function": "TIME_SERIES_INTRADAY", "symbol": symbol,
                          "interval": av_interval, "datatype": "json", "outputsize": outputsize})

    def _call_fx_daily(self, from_sym: str, to_sym: str, outputsize: str) -> dict:
        return self._get({"function": "FX_DAILY", "from_symbol": from_sym, "to_symbol": to_sym,
                          "datatype": "json", "outputsize": outputsize})

    def _call_fx_intraday(self, from_sym: str, to_sym: str, av_interval: str) -> dict:
        return self._get({"function": "FX_INTRADAY", "from_symbol": from_sym, "to_symbol": to_sym,
                          "interval": av_interval, "datatype": "json", "outputsize": "full"})

    # --------------- parsing ---------------

    def _json_to_series(self, js: dict, table_key: str, close_field: str) -> pd.Series:
        if table_key not in js:
            raise ValueError(f"Unexpected Alpha Vantage payload; missing key: {table_key!r}")
        tbl = js[table_key]  # dict of { timestamp: {field:value,...} }
        # Convert to DataFrame, then pick close field
        df = (pd.DataFrame(tbl).T)
        if close_field not in df.columns:
            # sometimes keys are like '4. close ' with trailing space
            match = [c for c in df.columns if c.strip().lower() == close_field.strip().lower()]
            if match:
                close_field = match[0]
            else:
                raise ValueError(f"Missing close field {close_field!r} in AV payload (got {df.columns.tolist()})")
        s = pd.to_numeric(df[close_field], errors="coerce")
        s.index = pd.to_datetime(s.index)
        s = s.sort_index()
        return s
