import pandas as pd, yfinance as yf, time, logging, functools, os
from .base import DataSource

log = logging.getLogger(__name__)

def _cache_path(ticker, start, end, interval):
    fn = f"{ticker}_{start}_{end or 'none'}_{interval}.parquet".replace(":", "-")
    return os.path.join(".cache", fn)

class YFSource(DataSource):
    def __init__(self, retry_max=3, backoff=2.0, auto_adjust=True):
        self.retry_max = retry_max; self.backoff = backoff; self.auto_adjust=auto_adjust
        os.makedirs(".cache", exist_ok=True)

    def ohlc(self, ticker, start, end, interval) -> pd.Series:
        path = _cache_path(ticker, start, end, interval)
        if os.path.exists(path):
            return pd.read_parquet(path)["Close"].rename(ticker)

        tries=0
        while True:
            try:
                df = yf.download(ticker, start=start, end=end, interval=interval,
                                 progress=False, auto_adjust=self.auto_adjust)
                if df.empty: raise ValueError(f"No data for {ticker}")
                s = (df["Close"] if "Close" in df.columns else df["Adj Close"]).rename(ticker)
                s.to_frame().to_parquet(path)
                return s
            except (ValueError, KeyError) as e:
                raise
            except Exception as e:
                tries += 1
                if tries>=self.retry_max: raise
                log.warning("yfinance error (%s). retry %d/%d", e, tries, self.retry_max)
                time.sleep(self.backoff*tries)

from concurrent.futures import ThreadPoolExecutor

def fetch_pair(ds: DataSource, a, b, fx, start, end, interval):
    with ThreadPoolExecutor(max_workers=3) as ex:
        fa = ex.submit(ds.ohlc, a, start, end, interval)
        fb = ex.submit(ds.ohlc, b, start, end, interval) if b else None
        ffx= ex.submit(ds.ohlc, fx, start, end, interval) if fx else None
        sA = fa.result()
        sB = fb.result() if fb else None
        sFX= ffx.result() if ffx else None
    return sA, sB, sFX
